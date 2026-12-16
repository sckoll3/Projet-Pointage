"""Accès aux données (SQLite) et calculs, sans interface."""
import csv, ctypes, hashlib, hmac, os, sqlite3, sys
from contextlib import contextmanager
from datetime import date, datetime
from ctypes import wintypes
from pathlib import Path

# Dossier du .exe (PyInstaller) ou du script : c'est là que se trouve pointage.db
DOSSIER = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent

# Sonneries du lycée (insérées à la création de pointage.db)
CRENEAUX = [("M1","08:00","09:00"),
            ("M2","09:00","10:10"),
            ("M3","10:10","11:10"),
            ("M4","11:10","12:05"),
            ("M5","12:05","13:00"),
            ("S1","13:00","14:00"),
            ("S2","14:00","15:00"),
            ("S3","15:00","16:05"),
            ("S4","16:05","17:05"),
            ("S5","17:05","18:00")]
MOTIFS = ["Travail personnel","Projet","Cours","Soutien","Autre"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS eleve(id INTEGER PRIMARY KEY, identifiant TEXT UNIQUE NOT NULL,
  nom TEXT NOT NULL, classe TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS creneau(id INTEGER PRIMARY KEY, libelle TEXT, debut TEXT, fin TEXT);
CREATE TABLE IF NOT EXISTS motif(id INTEGER PRIMARY KEY, libelle TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS pointage(id INTEGER PRIMARY KEY, jour TEXT NOT NULL,
  eleve_id INTEGER NOT NULL REFERENCES eleve(id),
  creneau_id INTEGER NOT NULL REFERENCES creneau(id),
  motif_id INTEGER NOT NULL REFERENCES motif(id),
  UNIQUE(jour, eleve_id, creneau_id));
CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY CHECK(id=1), sel BLOB, empreinte BLOB);
"""

ENTETE = b"POINTAGE2"  # début de tout fichier chiffré par ce logiciel

class _Blob(ctypes.Structure):
    _fields_ = [("taille", wintypes.DWORD), ("donnees", ctypes.POINTER(ctypes.c_char))]

def _dpapi(chiffrer, octets):
    """Chiffre ou déchiffre avec la clé du compte Windows (DPAPI : AES-256 + contrôle d'intégrité).
    Aucune clé à stocker ni à installer : seul ce compte Windows peut relire le fichier."""
    entree = _Blob(len(octets), ctypes.cast(ctypes.c_char_p(octets), ctypes.POINTER(ctypes.c_char)))
    sortie = _Blob()
    crypt32 = ctypes.windll.crypt32
    fonction = crypt32.CryptProtectData if chiffrer else crypt32.CryptUnprotectData
    if not fonction(ctypes.byref(entree), None, None, None, None, 0, ctypes.byref(sortie)):
        raise ValueError("Base illisible : fichier modifié ou créé depuis un autre compte Windows.")
    try:
        return ctypes.string_at(sortie.donnees, sortie.taille)
    finally:
        ctypes.windll.kernel32.LocalFree(sortie.donnees)

def lire_fichier(chemin):
    """Déchiffre pointage.db (une ancienne base en clair est lue telle quelle)."""
    brut = chemin.read_bytes()
    if brut.startswith(b"SQLite format 3"):
        return brut
    if not brut.startswith(ENTETE):
        raise ValueError("Base illisible : format inconnu (supprimer pointage.db et recommencer).")
    return _dpapi(False, brut[len(ENTETE):])

class Base:
    def __init__(self, chemin=DOSSIER / "pointage.db"):
        self.chemin = chemin
        self.cx = sqlite3.connect(":memory:")  # la base vit en mémoire, le fichier est chiffré
        if chemin.exists():
            self.cx.deserialize(lire_fichier(chemin))
        self.cx.execute("PRAGMA foreign_keys = ON")  # refuse les liens vers des lignes inexistantes
        self.cx.executescript(SCHEMA)
        with self.transaction():  # transaction : tout est enregistré, ou rien
            if not self.creneaux():
                self.cx.executemany("INSERT INTO creneau(libelle,debut,fin) VALUES(?,?,?)", CRENEAUX)
            self.cx.executemany("INSERT OR IGNORE INTO motif(libelle) VALUES(?)", [(m,) for m in MOTIFS])

    @contextmanager
    def transaction(self):
        """Tout est enregistré, ou rien ; puis le fichier est réécrit chiffré."""
        with self.cx:
            yield
        self.enregistrer()

    def enregistrer(self):
        donnees = ENTETE + _dpapi(True, self.cx.serialize())
        temporaire = self.chemin.with_suffix(".tmp")
        temporaire.write_bytes(donnees)
        os.replace(temporaire, self.chemin)  # remplacement d'un bloc : pas de fichier à moitié écrit

    def q(self, sql, *p):
        return self.cx.execute(sql, p).fetchall()

    def creneaux(self):
        return self.q("SELECT id,libelle,debut,fin FROM creneau ORDER BY debut")

    def motifs(self):
        return self.q("SELECT id,libelle FROM motif ORDER BY id")

    def classes(self):
        return [r[0] for r in self.q("SELECT DISTINCT classe FROM eleve ORDER BY classe")]

    def creneau_actuel(self):
        h = datetime.now().strftime("%H:%M")
        return next((c[0] for c in self.creneaux() if h < c[3]), None)  # en cours, sinon le suivant

    # Mot de passe : jamais stocké en clair (PBKDF2 + sel)
    @staticmethod
    def _hacher(mdp, sel):
        return hashlib.pbkdf2_hmac("sha256", mdp.encode(), sel, 600_000)

    def admin_existe(self):
        return bool(self.q("SELECT 1 FROM admin"))

    def creer_admin(self, mdp):
        sel = os.urandom(16)
        with self.transaction():
            self.cx.execute("INSERT INTO admin VALUES(1,?,?)", (sel, self._hacher(mdp, sel)))

    def verifier_admin(self, mdp):
        sel, emp = self.q("SELECT sel,empreinte FROM admin")[0]
        return hmac.compare_digest(emp, self._hacher(mdp, sel))

    def eleves(self, classe):
        return self.q("SELECT id,nom FROM eleve WHERE classe=? ORDER BY nom", classe)

    def pointer(self, eleve_id, creneau_id, motif_id):
        if eleve_id is None:
            raise ValueError("Choisissez votre classe puis votre nom.")
        try:
            with self.transaction():
                self.cx.execute("INSERT INTO pointage(jour,eleve_id,creneau_id,motif_id) VALUES(?,?,?,?)",
                                (date.today().isoformat(), eleve_id, creneau_id, motif_id))
        except sqlite3.IntegrityError:
            raise ValueError("Présence déjà enregistrée sur ce créneau.")

    def pointer_classe(self, classe, jour, creneau_id, motif_id):
        """Retourne le nombre d'élèves ajoutés (les doublons sont ignorés)."""
        with self.transaction():
            return self.cx.execute(
                "INSERT OR IGNORE INTO pointage(jour,eleve_id,creneau_id,motif_id) "
                "SELECT ?,id,?,? FROM eleve WHERE classe=?",
                (jour.isoformat(), creneau_id, motif_id, classe)).rowcount

    def importer(self, chemin):
        """Ne garde que le nom et la classe. Tout est importé, ou rien."""
        try:
            texte = Path(chemin).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:  # CSV enregistré par Excel
            texte = Path(chemin).read_text(encoding="cp1252")
        lignes = texte.splitlines()
        sep = ";" if lignes and ";" in lignes[0] else ","
        lecteur = csv.DictReader(lignes, delimiter=sep)
        champs = ["NOM Prenom", "MEL M", "CLASSE M"]
        if not set(champs) <= set(lecteur.fieldnames or []):
            raise ValueError("Colonnes attendues : " + ", ".join(champs))
        eleves = []
        for n, ligne in enumerate(lecteur, 2):
            nom, mel, classe = [(ligne[c] or "").strip() for c in champs]
            if not (nom and mel and classe):
                raise ValueError(f"Ligne {n} incomplète.")
            # Le mail sert de clé unique, mais seule son empreinte est stockée
            cle = hashlib.sha256(mel.lower().encode()).hexdigest()
            eleves.append((cle, nom, classe))
        with self.transaction():
            self.cx.executemany(
                "INSERT INTO eleve(identifiant,nom,classe) VALUES(?,?,?) "
                "ON CONFLICT(identifiant) DO UPDATE SET nom=excluded.nom, classe=excluded.classe",
                eleves)
        return len(eleves)

    def stats(self, debut, fin, axe):
        """Liste (libellé, nombre). axe : creneau, motif ou jour."""
        p = (debut.isoformat(), fin.isoformat())
        if axe in ("creneau", "motif"):  # axe contrôlé : pas d'injection possible
            ordre = "t.debut" if axe == "creneau" else "t.id"
            return self.q(f"SELECT t.libelle, COUNT(p.id) FROM {axe} t LEFT JOIN pointage p "
                          f"ON p.{axe}_id=t.id AND p.jour BETWEEN ? AND ? "
                          f"GROUP BY t.id ORDER BY {ordre}", *p)
        return self.q("SELECT jour, COUNT(*) FROM pointage "
                      "WHERE jour BETWEEN ? AND ? GROUP BY jour", *p)

def periode(genre, d):
    """Jour : la date choisie. Sinon : l'année scolaire qui la contient."""
    if genre == "Jour":
        return d, d
    a = d.year if d.month >= 9 else d.year - 1
    return date(a,9,1), date(a+1,7,2)  # fin des cours : 2 juillet
