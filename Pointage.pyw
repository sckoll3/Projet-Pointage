"""Lance l'application sans fenêtre noire (Windows) : double-cliquer sur ce fichier."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
