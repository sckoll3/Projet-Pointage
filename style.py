"""Apparence : couleurs, tailles de police, boutons."""
import re
from PySide6.QtGui import QGuiApplication
STYLE = """
QWidget { background:#f5f7fa; color:#1f2937; font-family:"Segoe UI"; font-size:12pt; }
QLabel#titre { font-size:20pt; font-weight:bold; color:#1e3a8a; }
QLabel#aide { color:#4b5563; font-size:11pt; }
QComboBox, QDateEdit, QLineEdit { background:white; border:1px solid #9ca3af;
  border-radius:6px; padding:6px 10px; min-height:26px; }
QComboBox:focus, QDateEdit:focus, QLineEdit:focus { border:2px solid #1d4ed8; }
QComboBox QAbstractItemView { background:white; selection-background-color:#1d4ed8;
  selection-color:white; }
QPushButton { background:white; border:1px solid #1d4ed8; color:#1d4ed8;
  border-radius:6px; padding:8px 18px; }
QPushButton:hover { background:#dbeafe; }
QPushButton#principal { background:#1d4ed8; color:white; font-weight:bold; }
QPushButton#principal:hover { background:#1e40af; }
QTabBar::tab { background:#e5e7eb; padding:10px 24px; margin-right:3px;
  border-top-left-radius:6px; border-top-right-radius:6px; }
QTabBar::tab:selected { background:#1d4ed8; color:white; }
QGroupBox { border:1px solid #d1d5db; border-radius:8px; margin-top:16px;
  padding:20px 12px 12px 12px; font-weight:bold; }
QGroupBox::title { subcontrol-origin:margin; left:12px; padding:0 4px; }
"""

def ecran():
    return QGuiApplication.primaryScreen().availableGeometry()

def echelle():
    """1 sur un écran 1920x1080, entre 0,8 (petit écran) et 1,8 (très grand)."""
    e = ecran()
    return max(0.8, min(1.8, e.width() / 1920, e.height() / 1040))

def style_adapte():
    """Multiplie toutes les tailles (pt et px) de la feuille de style."""
    k = echelle()
    return re.sub(r"(\d+)(pt|px)", lambda m: f"{max(1, round(int(m[1]) * k))}{m[2]}", STYLE)

def dimensionner(fenetre, largeur, hauteur):
    """Taille proportionnelle à l'écran, sans jamais dépasser, puis centrage."""
    k, e = echelle(), ecran()
    l, h = min(round(largeur * k), int(e.width() * 0.95)), min(round(hauteur * k), int(e.height() * 0.9))
    fenetre.resize(l, h)
    fenetre.move(e.x() + (e.width() - l) // 2, e.y() + (e.height() - h) // 2)
