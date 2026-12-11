# Pointage de présence en salle

## Installation (Python 3.10 ou plus)
    pip install -r requirements.txt
    python app.py
Créer un .exe : `pip install pyinstaller` puis `pyinstaller --onefile --windowed app.py`

## Première utilisation
1. Vérifier les motifs (`MOTIFS`) et les horaires (`CRENEAUX`) dans `base.py` avant le premier lancement.
   Pour les changer ensuite, supprimer `pointage.db` (efface toutes les données).
2. Cliquer sur « Espace responsable » et créer le mot de passe.
3. Importer le CSV des élèves (colonnes `NOM Prenom`, `MEL M`, `CLASSE M` ; `eleves_exemple.csv` pour essayer).

## Élève
Choisir sa classe puis son nom, vérifier le créneau, choisir le motif, valider.

## Responsable
Statistiques par jour, mois, trimestre ou année scolaire, export PNG ou PDF,
inscription d'une classe entière. Fermer la fenêtre pour revenir au pointage.

## Choix et limites
- Un seul poste (base locale SQLite).
- Un élève, une présence par jour et par créneau.
- Trimestres : sept.-nov., déc.-févr., mars au 2 juillet (fin de l'année scolaire).
- Un élève peut pointer à la place d'un autre (évolution : badge ou code PIN).
- La base n'est pas chiffrée : protéger le compte Windows du poste.

## Tests à faire
Aucun élève choisi, double pointage, CSV incomplet, mauvais mot de passe,
chaque période de statistiques, les deux exports.
