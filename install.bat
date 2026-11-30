@echo off
echo === Installation de JARVIS NEO 2 ===
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if not exist config.json copy config.example.json config.json
findstr /C:"groq_api_key" config.json >nul || echo ATTENTION : ta cle Groq n'est pas dans config.json
echo.
echo Maintenant : ouvre config.json et colle ta cle Groq dans groq_api_key
echo Cle gratuite : https://console.groq.com/keys
pause
