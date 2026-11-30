@echo off
echo === Installation de JARVIS NEO 2 ===
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
copy config.example.json config.json
echo.
echo Maintenant : ouvre config.json et colle ta cle Groq dans groq_api_key
echo Cle gratuite : https://console.groq.com/keys
pause
