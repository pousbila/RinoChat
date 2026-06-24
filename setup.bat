@echo off
echo === RinoChat - Setup environnement Windows ===

echo.
echo [1/4] Creation du venv...
python -m venv venv
if errorlevel 1 (
    echo ERREUR : Python introuvable. Installe Python 3.12 depuis python.org
    pause
    exit /b 1
)

echo.
echo [2/4] Activation du venv...
call venv\Scripts\activate.bat

echo.
echo [3/4] Installation des dependances...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERREUR : Installation des dependances echouee.
    pause
    exit /b 1
)

echo.
echo [4/4] Verification de l'installation...
python -c "import django; print('Django', django.__version__, 'installe avec succes')"
python -c "import channels; print('Channels installe avec succes')"
python -c "import celery; print('Celery installe avec succes')"
python -c "import rest_framework; print('DRF installe avec succes')"

echo.
echo === Setup termine ! ===
echo.
echo Prochaines etapes :
echo 1. Selectionne le venv dans ton editeur (venv\Scripts\python.exe)
echo 2. Lance Docker Desktop
echo 3. Lance : docker compose up
echo.
pause
