@echo off
rem Fabrique la version finale : Pointage-v1.0.zip (a lancer sous Windows, dans ce dossier)
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --windowed --name Pointage app.py
if errorlevel 1 goto erreur
powershell -Command "Compress-Archive -Path dist\Pointage -DestinationPath Pointage-v1.0.zip -Force"
echo.
echo Termine : Pointage-v1.0.zip est pret.
pause
exit /b
:erreur
echo.
echo La fabrication a echoue : copier le message d'erreur ci-dessus.
pause
