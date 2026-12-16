"""Interface : pointage élève et espace responsable."""
import sys
from datetime import date, timedelta
from PySide6.QtCore import QDate, QLocale, QTranslator, QLibraryInfo, Qt
from PySide6.QtWidgets import (QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QLineEdit, QComboBox, QPushButton, QDateEdit, QTabWidget,
    QGroupBox, QFileDialog, QMessageBox, QInputDialog)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from base import Base, periode
import matplotlib
from style import style_adapte, dimensionner, echelle

MOIS = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()

def liste(elements):
    """Liste déroulante à partir de lignes (id, libellé, ...)."""
    c = QComboBox()
    for e in elements:
        c.addItem(e[1] if len(e) < 4 else f"{e[2]} à {e[3]}", e[0])
    return c

def bouton(texte, action, principal=False):
    b = QPushButton(texte)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if principal:
        b.setObjectName("principal")
    b.clicked.connect(action)
    return b

def texte(contenu, genre):
    t = QLabel(contenu)
    t.setObjectName(genre)  # "titre" ou "aide" (voir style.py)
    t.setWordWrap(True)
    return t

def champ_date():
    d = QDateEdit(QDate.currentDate())
    d.setCalendarPopup(True)
    d.setDisplayFormat("dd/MM/yyyy")
    return d

class Responsable(QDialog):
    def __init__(self, base, parent):
        super().__init__(parent)
        self.base = base
        self.setWindowTitle("Espace responsable")
        dimensionner(self, 1300, 880)
        onglets = QTabWidget()
        onglets.addTab(self.onglet_stats(), "Statistiques")
        onglets.addTab(self.onglet_eleves(), "Élèves et classes")
        v = QVBoxLayout(self)
        v.addWidget(texte("Fréquentation de la salle", "titre"))
        v.addWidget(onglets)
        self.tracer()

    def onglet_stats(self):
        page = QWidget()
        v, h = QVBoxLayout(page), QHBoxLayout()
        self.genre = QComboBox()
        self.genre.addItems(["Jour","Mois","Trimestre","Année scolaire"])
        self.date_stats = champ_date()
        self.genre.currentTextChanged.connect(self.tracer)
        self.date_stats.dateChanged.connect(self.tracer)
        for w in (QLabel("Afficher par"), self.genre, QLabel("Date"), self.date_stats):
            h.addWidget(w)
        h.addStretch()
        h.addWidget(bouton("Enregistrer les graphiques", self.exporter, True))
        self.figure = Figure(layout="constrained")
        v.addLayout(h)
        self.toile = FigureCanvasQTAgg(self.figure)
        v.addWidget(self.toile, 1)
        return page

    def tracer(self):
        genre = self.genre.currentText()
        debut, fin = periode(genre, self.date_stats.date().toPython())
        if genre == "Année scolaire":  # au moins 3 années
            extremes = self.base.q("SELECT MIN(jour), MAX(jour) FROM pointage")[0]
            dates = [debut, debut.replace(year=debut.year - 2)]
            dates += [date.fromisoformat(x) for x in extremes if x]
            debut, fin = periode(genre, min(dates))[0], periode(genre, max(dates + [fin]))[1]
        presences = self.base.stats(debut, fin, "creneau" if genre == "Jour" else "jour")
        if genre == "Jour":  # horaires plutôt que M1, S1...
            heures = {c[1]: f"{c[2]}\n{c[3]}" for c in self.base.creneaux()}
            presences = [(heures[x], n) for x, n in presences]
        else:
            comptes, totaux = dict(presences), {}
            for i in range((fin - debut).days + 1):
                j = debut + timedelta(days=i)
                if genre == "Mois":
                    cle = f"{MOIS[j.month-1]}\n{j.year}"
                elif genre == "Trimestre":
                    cle = ("T1\nsept. à nov." if j.month in (9,10,11) else
                           "T2\ndéc. à févr." if j.month in (12,1,2) else "T3\nmars à juil.")
                else:
                    a = j.year if j.month >= 9 else j.year - 1
                    cle = f"{a}-{a+1}"
                totaux[cle] = totaux.get(cle, 0) + comptes.get(j.isoformat(), 0)
            presences = list(totaux.items())
        motifs = self.base.stats(debut, fin, "motif")
        unite = {"Jour":"créneau", "Mois":"mois", "Trimestre":"trimestre"}.get(genre, "année")
        self.figure.clear()
        self.figure.suptitle(f"Du {debut:%d/%m/%Y} au {fin:%d/%m/%Y} : "
                             f"{sum(n for _, n in motifs)} présence(s)", fontsize=14 * echelle(), weight="bold")
        series = [(presences, f"Présences par {unite}", "#1d4ed8"),
                  (motifs, "Présences par motif", "#0f766e")]
        for g, (donnees, titre, couleur) in zip(self.figure.subplots(2, 1), series):
            valeurs = [n for _, n in donnees]
            barres = g.bar([x for x, _ in donnees], valeurs, color=couleur, width=0.6)
            g.bar_label(barres, labels=[n or "" for n in valeurs], padding=2)
            g.set_title(titre, loc="left")
            g.set_ylim(0, max(valeurs + [1]) * 1.2)
            g.yaxis.set_major_locator(MaxNLocator(integer=True))
            g.spines[["top","right"]].set_visible(False)
            g.grid(axis="y", alpha=0.3)
            g.set_axisbelow(True)
        self.toile.draw()

    def exporter(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Enregistrer", "statistiques.png",
                                                "Image (*.png);;PDF (*.pdf)")
        if chemin:
            try:
                self.figure.savefig(chemin, dpi=150)
                QMessageBox.information(self, "Graphiques", "Les graphiques sont enregistrés.")
            except (OSError, ValueError) as e:
                QMessageBox.warning(self, "Enregistrement impossible", str(e))

    def onglet_eleves(self):
        page = QWidget()
        v = QVBoxLayout(page)
        cadre = QGroupBox("Mettre à jour la liste des élèves")
        c = QVBoxLayout(cadre)
        c.addWidget(texte("Choisissez le fichier CSV des élèves (nom, mail, classe).", "aide"))
        c.addWidget(bouton("Choisir le fichier…", self.importer, True), 0, Qt.AlignLeft)
        v.addWidget(cadre)
        cadre = QGroupBox("Inscrire une classe entière")
        f = QFormLayout(cadre)
        self.classe = QComboBox()
        self.classe.addItems(self.base.classes())
        self.jour, self.creneau, self.motif = champ_date(), liste(self.base.creneaux()), liste(self.base.motifs())
        for nom, w in (("Classe",self.classe),("Date",self.jour),("Horaire",self.creneau),("Motif",self.motif)):
            f.addRow(nom, w)
        f.addRow(bouton("Inscrire la classe", self.inscrire, True))
        v.addWidget(cadre)
        v.addStretch()
        return page

    def importer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Liste des élèves", "", "CSV (*.csv)")
        if not chemin:
            return
        try:
            n = self.base.importer(chemin)
        except Exception as e:
            QMessageBox.warning(self, "Import impossible", str(e))
            return
        self.classe.clear()
        self.classe.addItems(self.base.classes())
        QMessageBox.information(self, "Import", f"{n} élève(s) importé(s).")

    def inscrire(self):
        if not self.classe.currentText():
            QMessageBox.warning(self, "Classe", "Importez d'abord la liste des élèves.")
            return
        n = self.base.pointer_classe(self.classe.currentText(), self.jour.date().toPython(),
                                     self.creneau.currentData(), self.motif.currentData())
        self.tracer()
        QMessageBox.information(self, "Classe", f"{n} élève(s) inscrit(s).")

class Pointage(QWidget):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.setWindowTitle("Pointage de présence")
        dimensionner(self, 700, 620)
        v = QVBoxLayout(self)
        v.setContentsMargins(40, 30, 40, 30)
        v.setSpacing(14)
        v.addWidget(texte("Bienvenue", "titre"))
        v.addWidget(texte("Choisissez votre classe et votre nom, puis validez.", "aide"))
        self.classe, self.eleve = QComboBox(), QComboBox()
        for c in (self.classe, self.eleve):
            c.setPlaceholderText("Choisir…")
        self.classe.currentTextChanged.connect(self.afficher_eleves)
        self.creneau, self.motif = liste(base.creneaux()), liste(base.motifs())
        f = QFormLayout()
        f.setVerticalSpacing(12)
        for nom, w in (("Classe",self.classe),("Nom",self.eleve),
                       ("Horaire",self.creneau),("Motif",self.motif)):
            f.addRow(nom, w)
        v.addLayout(f)
        v.addWidget(bouton("Valider ma présence", self.pointer, True))
        self.message = QLabel()
        self.message.setWordWrap(True)
        v.addWidget(self.message)
        v.addStretch()
        v.addWidget(bouton("Espace responsable", self.responsable), 0, Qt.AlignRight)
        self.choisir_creneau()
        self.charger_classes()

    def charger_classes(self):
        self.classe.clear()
        self.classe.addItems(self.base.classes())
        self.classe.setCurrentIndex(-1)  # aucun choix par défaut

    def afficher_eleves(self, classe):
        self.eleve.clear()
        for i, nom in self.base.eleves(classe):
            self.eleve.addItem(nom, i)
        self.eleve.setCurrentIndex(-1)

    def choisir_creneau(self):
        i = self.creneau.findData(self.base.creneau_actuel())
        self.creneau.setCurrentIndex(max(i, 0))

    def annoncer(self, contenu, ok=False):
        fond, encre = ("#dcfce7","#166534") if ok else ("#fee2e2","#991b1b")
        self.message.setStyleSheet(f"background:{fond}; color:{encre}; padding:12px; border-radius:6px;")
        self.message.setText(("✔ " if ok else "✖ ") + contenu)

    def pointer(self):
        try:
            self.base.pointer(self.eleve.currentData(), self.creneau.currentData(),
                              self.motif.currentData())
            self.annoncer(f"Présence enregistrée : {self.eleve.currentText()}", True)
            self.classe.setCurrentIndex(-1)
        except ValueError as e:
            self.annoncer(str(e))
        self.choisir_creneau()

    def demander(self, titre):
        return QInputDialog.getText(self, "Responsable", titre, QLineEdit.Password)

    def responsable(self):
        self.message.clear()
        self.message.setStyleSheet("")
        if not self.base.admin_existe():
            mdp, ok = self.demander("Créez un mot de passe (8 caractères minimum)")
            if not ok:
                return
            confirmation, ok = self.demander("Confirmez le mot de passe")
            if not ok or len(mdp) < 8 or mdp != confirmation:
                self.annoncer("Mot de passe trop court ou différent.")
                return
            self.base.creer_admin(mdp)
        else:
            mdp, ok = self.demander("Mot de passe")
            if not ok:
                return
            if not self.base.verifier_admin(mdp):
                self.annoncer("Mot de passe incorrect.")
                return
        Responsable(self.base, self).exec()
        self.choisir_creneau()
        self.charger_classes()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    QLocale.setDefault(QLocale(QLocale.French, QLocale.France))
    traduction = QTranslator()  # boutons des boîtes de dialogue en français
    if traduction.load("qtbase_fr", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(traduction)
    app.setStyle("Fusion")
    app.setStyleSheet(style_adapte())
    matplotlib.rcParams["font.size"] = 11 * echelle()  # texte des graphiques
    try:
        base = Base()
    except Exception as e:
        QMessageBox.critical(None, "Base de données", f"Impossible d'ouvrir la base.\n\n{e}")
        sys.exit(1)
    fenetre = Pointage(base)
    fenetre.show()
    sys.exit(app.exec())
