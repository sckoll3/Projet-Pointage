# Pointage de présence en salle

Logiciel de bureau pour enregistrer et analyser la fréquentation d'une salle du lycée.
Python, PySide6, SQLite chiffré (DPAPI Windows) et Matplotlib. Projet du challenge « IA Autorisée ».

- **Élève** : choisit sa classe, son nom et le motif ; le créneau (sonneries du lycée) est présélectionné.
- **Responsable** (mot de passe) : statistiques par jour, mois, trimestre et année scolaire,
  import CSV des élèves, inscription d'une classe entière, export des graphiques en PNG ou PDF.

## Installation (Windows 10 ou 11, sans Python)
1. Télécharger `Pointage-v1.0.zip` dans les **Releases** du dépôt GitHub.
2. L'extraire dans un dossier modifiable (ex. `C:\Pointage`, pas *Program Files*).
3. Lancer `Pointage.exe` (si Windows bloque : **Informations complémentaires**, **Exécuter quand même**).
4. Au premier lancement : **Espace responsable**, créer le mot de passe, puis importer le CSV
   (colonnes `NOM Prenom`, `MEL M`, `CLASSE M`).

Les données sont dans `pointage.db`, à côté de l'exécutable, chiffrées avec la clé de ton compte
Windows (DPAPI, AES-256) : copiée sur une clé USB ou lue depuis un autre compte, la base est illisible.
Conserver `pointage.db` lors d'une mise à jour. Pour changer de poste, ne pas copier la base :
importer de nouveau le CSV des élèves.

## Depuis les sources
    pip install -r requirements.txt
    python app.py

## Créer la version finale (Windows)
Double-cliquer sur `build.bat` : il crée `Pointage-v1.0.zip`, à publier dans **Releases** sur GitHub.
Ne jamais publier `pointage.db` ni le CSV des élèves.

## Limites
Un seul poste, protection liée à la session Windows, et un élève peut pointer à la place d'un autre.
