"""Accès aux données (SQLite) et calculs, sans interface."""
import csv, hashlib, hmac, os, sqlite3, sys
from datetime import date, datetime, timedelta
from pathlib import Path

# Dossier du .exe (PyInstaller) ou du script
DOSSIER = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent

# Sonneries du lycée (appliquées à la création de pointage.db)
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

class Base:
    def __init__(self, chemin=DOSSIER / "pointage.db"):
        self.cx = sqlite3.connect(chemin)
        self.cx.execute("PRAGMA foreign_keys = ON")
        self.cx.executescript(SCHEMA)
        with self.cx:
            if not self.creneaux():
                self.cx.executemany("INSERT INTO creneau(libelle,debut,fin) VALUES(?,?,?)", CRENEAUX)
            self.cx.executemany("INSERT OR IGNORE INTO motif(libelle) VALUES(?)", [(m,) for m in MOTIFS])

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
        with self.cx:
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
            with self.cx:
                self.cx.execute("INSERT INTO pointage(jour,eleve_id,creneau_id,motif_id) VALUES(?,?,?,?)",
                                (date.today().isoformat(), eleve_id, creneau_id, motif_id))
        except sqlite3.IntegrityError:
            raise ValueError("Présence déjà enregistrée sur ce créneau.")

    def pointer_classe(self, classe, jour, creneau_id, motif_id):
        """Retourne le nombre d'élèves ajoutés (les doublons sont ignorés)."""
        with self.cx:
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
        with self.cx:
            self.cx.executemany(
                "INSERT INTO eleve(identifiant,nom,classe) VALUES(?,?,?) "
                "ON CONFLICT(identifiant) DO UPDATE SET nom=excluded.nom, classe=excluded.classe",
                eleves)
        return len(eleves)

    def stats(self, debut, fin, axe):
        """Liste (libellé, nombre). axe : creneau, motif, jour ou mois."""
        p = (debut.isoformat(), fin.isoformat())
        if axe in ("creneau", "motif"):  # axe contrôlé : pas d'injection possible
            ordre = "t.debut" if axe == "creneau" else "t.id"
            return self.q(f"SELECT t.libelle, COUNT(p.id) FROM {axe} t LEFT JOIN pointage p "
                          f"ON p.{axe}_id=t.id AND p.jour BETWEEN ? AND ? "
                          f"GROUP BY t.id ORDER BY {ordre}", *p)
        n = 10 if axe == "jour" else 7  # AAAA-MM-JJ ou AAAA-MM
        return self.q(f"SELECT substr(jour,1,{n}) x, COUNT(*) FROM pointage "
                      "WHERE jour BETWEEN ? AND ? GROUP BY x ORDER BY x", *p)

def periode(genre, d):
    """Bornes (début, fin) de la période contenant la date d."""
    un = timedelta(days=1)
    if genre == "Jour":
        return d, d
    if genre == "Mois":
        return d.replace(day=1), (d.replace(day=28) + 4*un).replace(day=1) - un
    a = d.year if d.month >= 9 else d.year - 1  # début d'année scolaire
    if genre == "Année scolaire":
        return date(a,9,1), date(a+1,8,31)
    if d.month in (9,10,11):
        return date(a,9,1), date(a,11,30)
    if d.month in (12,1,2):
        return date(a,12,1), date(a+1,3,1) - un
    return date(a+1,3,1), date(a+1,8,31)
