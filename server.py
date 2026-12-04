# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Serveur : API + app mobile (PWA) + WebSocket temps réel."""
import asyncio, json, os, shutil, subprocess, threading, time
import requests
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from agent import Agent, _config, actions

BASE = os.path.dirname(os.path.abspath(__file__))

from contextlib import asynccontextmanager
@asynccontextmanager
async def lifespan(app):
    if os.environ.get("JARVIS_NO_BROWSER") != "1":
        threading.Timer(1.5, lambda: _open_ui()).start()
    yield

def _open_ui():
    try:
        import webbrowser
        webbrowser.open("http://localhost:8000")
    except Exception:
        pass

app = FastAPI(lifespan=lifespan)
clients = set()          # websockets connectés
lock = threading.Lock()  # un agent à la fois

def push(event):
    data = json.dumps(event, ensure_ascii=False)
    for ws in list(clients):
        try: asyncio.get_event_loop().create_task(ws.send_text(data))
        except Exception: pass

def ask_user(question):
    """Confirmation d'action sensible : attend la réponse du téléphone/PC (max 120 s)."""
    if not clients:
        push({"type": "answer", "text": "Action sensible bloquée : je ne peux pas te demander la confirmation (interface non connectée). Relance-moi quand l'interface est ouverte."})
        return False
    push({"type": "confirm", "question": question})
    box = {"answer": None}
    app.state.pending_confirm = box
    for _ in range(240):
        if box["answer"] is not None: return box["answer"]
        time.sleep(0.5)
    return False

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept(); clients.add(ws)
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            t = msg.get("type")
            if t == "confirm_answer":
                if getattr(app.state, "pending_confirm", None):
                    app.state.pending_confirm["answer"] = bool(msg.get("answer"))
            elif t == "chat":
                text = msg.get("text", "").strip()
                if not text: continue
                asyncio.get_event_loop().create_task(handle_chat(text))
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)

async def handle_chat(text):
    await asyncio.get_event_loop().run_in_executor(None, run_agent, text)

last_chat = 0.0            # dernier moment où Carl a parlé
chat_pending = threading.Event()

def run_agent(text):
    global last_chat
    last_chat = time.time()
    chat_pending.set()
    try:
        if not lock.acquire(timeout=3):
            msg = "Je termine une action en cours. Redemande-moi dans un instant."
            push({"type": "answer", "text": msg})
            return msg
        try:
            a = Agent(on_status=lambda s: push({"type": "status", "text": s}),
                      on_confirm=lambda q: ask_user(q))
            out = a.run(text)
            shot = getattr(a, "last_screenshot", None)
            payload = {"type": "answer", "text": out}
            if shot and os.path.exists(shot):
                payload["image"] = "/file/" + os.path.basename(shot)
            push(payload)
            return out
        finally:
            lock.release()
    finally:
        chat_pending.clear()
        last_chat = time.time()

async def handle_chat(text):
    await asyncio.get_event_loop().run_in_executor(None, run_agent, text)

@app.post("/api/chat")
async def api_chat(body: dict = None):
    """Fallback sans WebSocket : le téléphone ou un navigateur sans ws peut parler a JARVIS."""
    body = body or {}
    text = (body.get("text") or "").strip()
    if not text:
        return JSONResponse({"text": "Message vide."}, status_code=400)
    out = await asyncio.get_event_loop().run_in_executor(None, run_agent, text)
    return {"text": out}

@app.get("/")
async def index():
    return FileResponse(os.path.join(BASE, "mobile", "index.html"))

@app.get("/manifest.json")
async def manifest():
    return FileResponse(os.path.join(BASE, "mobile", "manifest.json"), media_type="application/json")

@app.get("/favicon.ico")
async def favicon():
    return FileResponse(os.path.join(BASE, "mobile", "index.html"), media_type="image/svg+xml") if False else JSONResponse({}, status_code=204)

@app.get("/file/{name}")
async def get_file(name: str):
    p = os.path.join(actions.DATA_DIR, os.path.basename(name))
    if os.path.exists(p): return FileResponse(p)
    return JSONResponse({"error": "introuvable"}, status_code=404)

@app.get("/api/stats")
async def stats():
    import psutil
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent
    d = shutil.disk_usage(os.path.expanduser("~"))
    bat = None
    try:
        s = psutil.sensors_battery()
        if s: bat = {"percent": round(s.percent), "plugged": bool(s.power_plugged)}
    except Exception: pass
    gpu = None
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,name", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            u, name = [x.strip() for x in r.stdout.strip().split(",")]
            gpu = {"util": int(u.replace("%", "")), "name": name[:28]}
    except Exception: pass
    procs = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            procs.append((p.info["name"] or "?", round((p.info["memory_info"].rss or 0) / 1e6)))
        except Exception: pass
    procs.sort(key=lambda x: -x[1])
    return {"cpu": round(cpu), "ram": round(ram),
            "disk_free": round(d.free / 1e9), "disk_total": round(d.total / 1e9),
            "bat": bat, "gpu": gpu, "procs": procs[:6]}

@app.get("/api/shortcuts")
async def shortcuts():
    return {"text": actions.recall_shortcuts()}

@app.get("/api/state")
async def state():
    return {"pc": actions.system_info(), "tasks": actions.list_tasks(),
            "memory": actions.recall(), "mode": _config().get("initiative_mode", "suggest")}

@app.get("/api/config")
async def get_config():
    cfg = _config()
    k = cfg.get("groq_api_key", "")
    masked = (k[:6] + "..." + k[-4:]) if len(k) > 12 else ""
    t = cfg.get("telegram_token", "")
    tm = (t[:6] + "..." + t[-4:]) if len(t) > 12 else ""
    return {"groq_key_set": bool(k), "groq_masked": masked,
            "initiative_mode": cfg.get("initiative_mode", "suggest"),
            "model": cfg.get("model", "llama-3.3-70b-versatile"),
            "wake_word": cfg.get("wake_word", True),
            "tg_set": bool(t), "tg_masked": tm}

@app.post("/api/config")
async def set_config(body: dict):
    cfg = _config()
    k = (body.get("groq_api_key") or "").strip()
    if k:
        cfg["groq_api_key"] = k
    if body.get("initiative_mode") in ("off", "suggest", "auto"):
        cfg["initiative_mode"] = body["initiative_mode"]
    if body.get("model"):
        cfg["model"] = body["model"].strip()
    tg = (body.get("telegram_token") or "").strip()
    if tg:
        cfg["telegram_token"] = tg   # le bot se l'apercoit en quelques secondes, sans redemarrage
    if "wake_word" in body:
        cfg["wake_word"] = bool(body["wake_word"])
    with open(os.path.join(BASE, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return {"ok": True, "groq_key_set": bool(cfg.get("groq_api_key"))}

@app.post("/api/mode/{mode}")
async def set_mode(mode: str):
    cfg = _config(); cfg["initiative_mode"] = mode
    with open(os.path.join(BASE, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return {"mode": mode}

async def startup():
    def loop():
        last_init = 0.0
        while True:
            try:
                mode = _config().get("initiative_mode", "suggest")
                quiet = not chat_pending.is_set() and time.time() - last_chat > 180
                if mode != "off" and quiet and time.time() - last_init >= 900 and lock.acquire(blocking=False):
                    last_init = time.time()
                    try:
                        a = Agent(on_status=lambda s: push({"type": "status", "text": s}),
                                  on_confirm=lambda q: (push({"type": "confirm", "question": q}),
                                                        False)[1] if mode == "suggest" else ask_user(q))
                        out = a.initiative()
                        if out and mode == "suggest":
                            push({"type": "idea", "text": out})
                        elif out:
                            push({"type": "answer", "text": "(initiative) " + out})
                    finally:
                        lock.release()
            except Exception:
                pass
            time.sleep(30)  # vérification légère toutes les 30 s, initiative max toutes les 15 min
    threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__":
    cfg = _config()
    port = cfg.get("port", 8000)
    print(f"\n  JARVIS NEO 2 en ligne : http://localhost:{port}")
    print(f"  Depuis ton téléphone (même Wi-Fi) : http://<IP-du-PC>:{port}\n")
    uvicorn.run(app, host="0.0.0.0", port=port)


# ============================================================
#  JARVIS PARTOUT : mot d'activation local + Telegram
# ============================================================

def _chunk(text, n=3800):
    return [text[i:i + n] for i in range(0, len(text), n)]

def transcribe_bytes(data, filename):
    """Voix -> texte via Groq Whisper (gratuit avec la cle existante)."""
    key = _config().get("groq_api_key", "")
    if not key:
        return ""
    try:
        r = requests.post("https://api.groq.com/openai/v1/audio/transcriptions",
                          headers={"Authorization": "Bearer " + key},
                          files={"file": (filename, data)},
                          data={"model": "whisper-large-v3", "language": "fr"}, timeout=90)
        return r.json().get("text", "")
    except Exception:
        return ""

def speak(text):
    """Reponse a voix haute (voix Windows, locale, aucune donnee envoyee)."""
    try:
        if os.name != "nt" or not text:
            return
        t = (text or "").replace('"', "'").replace("`", "'").replace("\n", " ")[:600]
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command",
             'Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;'
             '$s.Rate=2;$s.Speak("' + t + '")'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    except Exception:
        pass

def telegram_loop():
    """Bot Telegram : ordres envoyes depuis n'importe ou dans le monde -> executes sur ce PC."""
    api = None
    off = 0
    while True:
        tok = _config().get("telegram_token", "")
        if not tok:
            time.sleep(10); continue
        if api != "https://api.telegram.org/bot" + tok:
            api = "https://api.telegram.org/bot" + tok
            off = 0
            print("Telegram : bot actif, JARVIS joignable de partout")
        try:
            r = requests.get(api + "/getUpdates", params={"timeout": 50, "offset": off}, timeout=70)
            for u in r.json().get("result", []):
                off = u["update_id"] + 1
                m = u.get("message") or {}
                cid = m.get("chat", {}).get("id")
                if not cid:
                    continue
                text = (m.get("text") or "").strip()
                if not text and m.get("voice"):
                    try:
                        fid = m["voice"]["file_id"]
                        fp = requests.get(api + "/getFile", params={"file_id": fid}, timeout=20).json()["result"]["file_path"]
                        data = requests.get(api + "/file/" + fp, timeout=40).content
                        text = transcribe_bytes(data, "voice.ogg")
                    except Exception:
                        text = ""
                    if not text:
                        requests.post(api + "/sendMessage", timeout=20,
                                      json={"chat_id": cid, "text": "Je n'ai pas compris la voix, renvoie en texte."})
                        continue
                if not text:
                    continue
                push({"type": "status", "text": "Ordre recu de Telegram : " + text[:80]})
                out = run_agent(text) or "..."
                for part in _chunk(out):
                    requests.post(api + "/sendMessage", timeout=20, json={"chat_id": cid, "text": part})
        except Exception:
            time.sleep(5)

def wake_loop():
    """Mot d'activation 'Jarvis' : ecoute LOCALE (rien ne sort du PC avant le mot),
    puis capte l'ordre, l'execute sur le PC et repond a voix haute."""
    cfg = _config()
    if not cfg.get("wake_word", True):
        return
    if not cfg.get("groq_api_key"):
        print("Wake word desactive : pas de cle Groq (transcription requise)")
        return
    try:
        import numpy as np, sounddevice as sd, openwakeword
    except Exception as e:
        print("Wake word indisponible (pip install openwakeword sounddevice) :", e)
        return
    try:
        openwakeword.utils.download_models()
    except Exception:
        pass
    try:
        model = openwakeword.Model()
    except Exception as e:
        print("Wake word indisponible :", e)
        return
    print("Wake word 'Jarvis' actif (ecoute locale, casque ou micro par defaut)")
    while True:
        if not _config().get("wake_word", True):
            time.sleep(10); continue
        try:
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16", blocksize=1280) as st:
                armed = True
                while armed:
                    data, _ = st.read(1280)
                    p = model.predict(np.frombuffer(bytes(data), dtype=np.int16))
                    if p.get("hey_jarvis", 0) > 0.5:
                        armed = False
            push({"type": "status", "text": "J'ECOUTE..."})
            buf = b""
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16", blocksize=3200) as rec:
                for _ in range(40):          # ~8 s de capture
                    d, _ = rec.read(3200)
                    buf += bytes(d)
            txt = transcribe_bytes(buf, "ordre.wav").strip()
            if not txt:
                out = "Je n'ai pas entendu d'ordre."
            else:
                push({"type": "status", "text": "ORDRE : " + txt[:80]})
                out = run_agent(txt)
            speak(out)
            push({"type": "answer", "text": out})
            time.sleep(2)
        except Exception as e:
            time.sleep(3)

threading.Thread(target=telegram_loop, daemon=True).start()
threading.Thread(target=wake_loop, daemon=True).start()
