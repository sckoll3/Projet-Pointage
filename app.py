"""Interface : pointage élève et espace responsable."""
import sys
from datetime import date, timedelta
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QLineEdit, QComboBox, QPushButton, QDateEdit, QTabWidget,
    QFileDialog, QMessageBox, QInputDialog)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from base import Base, periode

def liste(elements):
    """Liste déroulante à partir de lignes (id, libellé, ...)."""
    c = QComboBox()
    for e in elements:
        c.addItem(e[1] if len(e) < 4 else f"{e[1]} ({e[2]}-{e[3]})", e[0])
    return c

def bouton(texte, action):
    b = QPushButton(texte)
    b.setAutoDefault(False)
    b.clicked.connect(action)
    return b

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
        self.resize(950, 600)
        onglets = QTabWidget()
        onglets.addTab(self.onglet_stats(), "Statistiques")
        onglets.addTab(self.onglet_eleves(), "Élèves et classes")
        QVBoxLayout(self).addWidget(onglets)
        self.tracer()

    def onglet_stats(self):
        page = QWidget()
        v, h = QVBoxLayout(page), QHBoxLayout()
        self.genre = QComboBox()
        self.genre.addItems(["Jour","Mois","Trimestre","Année scolaire"])
        self.date_stats = champ_date()
        self.genre.currentTextChanged.connect(self.tracer)
        self.date_stats.dateChanged.connect(self.tracer)
        for w in (self.genre, self.date_stats, bouton("Exporter les graphiques", self.exporter)):
            h.addWidget(w)
        self.figure = Figure(layout="constrained")
        self.toile = FigureCanvasQTAgg(self.figure)
        v.addLayout(h)
        v.addWidget(self.toile)
        return page

    def tracer(self):
        genre = self.genre.currentText()
        debut, fin = periode(genre, self.date_stats.date().toPython())
        if genre == "Année scolaire":  # toutes les années enregistrées
            extremes = self.base.q("SELECT MIN(jour), MAX(jour) FROM pointage")[0]
            dates = [debut, debut.replace(year=debut.year - 2)]  # au moins 3 années
            dates += [date.fromisoformat(x) for x in extremes if x]
            debut, fin = periode(genre, min(dates))[0], periode(genre, max(dates + [fin]))[1]
        presences = self.base.stats(debut, fin, "creneau" if genre == "Jour" else "jour")
        unite = {"Jour":"créneau", "Mois":"mois", "Trimestre":"trimestre"}.get(genre, "année")
        if genre != "Jour":  # toute l'année scolaire, périodes vides comprises
            comptes, totaux = dict(presences), {}
            for i in range((fin - debut).days + 1):
                j = debut + timedelta(days=i)
                if genre == "Mois":
                    cle = f"{j:%m/%Y}"
                elif genre == "Trimestre":
                    cle = "T1" if j.month in (9,10,11) else "T2" if j.month in (12,1,2) else "T3"
                else:
                    a = j.year if j.month >= 9 else j.year - 1
                    cle = f"{a}-{a+1}"
                totaux[cle] = totaux.get(cle, 0) + comptes.get(j.isoformat(), 0)
            presences = list(totaux.items())
        motifs = self.base.stats(debut, fin, "motif")
        self.figure.clear()
        self.figure.suptitle(f"Du {debut:%d/%m/%Y} au {fin:%d/%m/%Y} : "
                             f"{sum(n for _, n in motifs)} présence(s)")
        graphes = self.figure.subplots(2, 1)
        series = [(presences, f"Par {unite}"), (motifs, "Par motif")]
        for g, (donnees, titre) in zip(graphes, series):
            g.bar([x for x, _ in donnees], [n for _, n in donnees])
            g.set_title(titre)
            g.yaxis.set_major_locator(MaxNLocator(integer=True))
            if len(donnees) > 10:
                g.tick_params(axis="x", rotation=90, labelsize=7)
        self.toile.draw()

    def exporter(self):
        chemin, _ = QFileDialog.getSaveFileName(self, "Exporter", "statistiques.png",
                                                "Image (*.png);;PDF (*.pdf)")
        if chemin:
            try:
                self.figure.savefig(chemin, dpi=150)
            except (OSError, ValueError) as e:
                QMessageBox.warning(self, "Export impossible", str(e))

    def onglet_eleves(self):
        page = QWidget()
        f = QFormLayout(page)
        f.addRow(bouton("Importer la base élèves (CSV)", self.importer))
        f.addRow(QLabel("<b>Inscrire une classe entière</b>"))
        self.classe = QComboBox()
        self.classe.addItems(self.base.classes())
        self.jour, self.creneau, self.motif = champ_date(), liste(self.base.creneaux()), liste(self.base.motifs())
        for nom, w in (("Classe",self.classe),("Date",self.jour),("Créneau",self.creneau),("Motif",self.motif)):
            f.addRow(nom, w)
        f.addRow(bouton("Inscrire la classe", self.inscrire))
        return page

    def importer(self):
        chemin, _ = QFileDialog.getOpenFileName(self, "Base élèves", "", "CSV (*.csv)")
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
            QMessageBox.warning(self, "Classe", "Importez d'abord la base élèves.")
            return
        n = self.base.pointer_classe(self.classe.currentText(), self.jour.date().toPython(),
                                     self.creneau.currentData(), self.motif.currentData())
        self.tracer()
        QMessageBox.information(self, "Classe", f"{n} élève(s) inscrit(s).")

class Pointage(QWidget):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.setWindowTitle("Pointage de présence en salle")
        self.resize(480, 300)
        f = QFormLayout(self)
        self.classe, self.eleve = QComboBox(), QComboBox()
        self.classe.currentTextChanged.connect(self.afficher_eleves)
        self.creneau, self.motif = liste(base.creneaux()), liste(base.motifs())
        self.message = QLabel()
        self.message.setWordWrap(True)
        f.addRow("Classe", self.classe)
        f.addRow("Nom", self.eleve)
        f.addRow("Créneau", self.creneau)
        f.addRow("Motif", self.motif)
        f.addRow(bouton("Pointer ma présence", self.pointer))
        f.addRow(self.message)
        f.addRow(bouton("Espace responsable", self.responsable))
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

    def pointer(self):
        try:
            self.base.pointer(self.eleve.currentData(), self.creneau.currentData(),
                              self.motif.currentData())
            self.message.setText(f"✔ Présence enregistrée : {self.eleve.currentText()}")
            self.classe.setCurrentIndex(-1)
        except ValueError as e:
            self.message.setText(f"✖ {e}")
        self.choisir_creneau()

    def demander(self, titre):
        return QInputDialog.getText(self, "Responsable", titre, QLineEdit.Password)

    def responsable(self):
        self.message.clear()
        if not self.base.admin_existe():
            mdp, ok = self.demander("Créez un mot de passe (8 caractères minimum)")
            if not ok:
                return
            confirmation, ok = self.demander("Confirmez le mot de passe")
            if not ok or len(mdp) < 8 or mdp != confirmation:
                self.message.setText("✖ Mot de passe trop court ou différent.")
                return
            self.base.creer_admin(mdp)
        else:
            mdp, ok = self.demander("Mot de passe")
            if not ok:
                return
            if not self.base.verifier_admin(mdp):
                self.message.setText("✖ Mot de passe incorrect.")
                return
        Responsable(self.base, self).exec()
        self.charger_classes()
        self.choisir_creneau()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    fenetre = Pointage(Base())
    fenetre.show()
    sys.exit(app.exec())
