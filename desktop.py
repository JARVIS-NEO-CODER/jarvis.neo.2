# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Lance le serveur ET ouvre une VRAIE fenêtre d'application (pas un navigateur)."""
import os, subprocess, sys, threading, time
os.environ["JARVIS_NO_BROWSER"] = "1"   # pas d'ouverture navigateur, la fenêtre suffit
import requests, uvicorn
import server

def run_server():
    uvicorn.run(server.app, host="127.0.0.1", port=8000, log_level="warning")

threading.Thread(target=run_server, daemon=True).start()
for _ in range(60):                      # on attend que le serveur réponde (max ~12 s)
    try:
        requests.get("http://127.0.0.1:8000/api/stats", timeout=1); break
    except Exception:
        time.sleep(0.2)

def fallback_edge():
    """Pas de fenêtre native possible : fenêtre Edge sans barre d'adresse (rendu identique)."""
    import shutil
    edge = shutil.which("msedge") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if os.path.exists(edge):
        subprocess.Popen([edge, "--app=http://127.0.0.1:8000"])
    else:
        import webbrowser; webbrowser.open("http://127.0.0.1:8000")

try:
    import webview
    webview.create_window("J.A.R.V.I.S NEO 2", "http://127.0.0.1:8000",
                          width=1360, height=840, background_color="#02060c")
    webview.start()
except Exception:
    fallback_edge()
