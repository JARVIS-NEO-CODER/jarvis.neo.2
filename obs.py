# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Controle reel d'OBS Studio via obs-websocket v5.

Necessite OBS + le module obs-websocket (integre depuis OBS 28) :
Outils > obs-websocket, port 4455, mot de passe eventuel a mettre dans config.json (obs_password).
Si OBS n'est pas lance, Jarvis le dit honnetement.
"""
import base64, hashlib, json, os, threading

BASE = os.path.dirname(os.path.abspath(__file__))
_lock = threading.Lock()

def _cfg():
    p = os.path.join(BASE, "config.json")
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f: return json.load(f)
        except Exception: pass
    return {}

def _connect():
    from websockets.sync.client import connect
    ws = connect("ws://127.0.0.1:4455", close_timeout=2, open_timeout=3)
    hello = json.loads(ws.recv(timeout=3))
    if hello.get("op") != 0:
        raise RuntimeError("reponse OBS inattendue")
    rpc = hello.get("d", {}).get("rpcVersion", 1)
    ident = {"op": 1, "d": {"rpcVersion": rpc}}
    if hello.get("d", {}).get("authentication"):
        pw = _cfg().get("obs_password", "")
        if not pw:
            ws.close()
            raise RuntimeError("OBS demande un mot de passe : mets obs_password dans config.json")
        secret = base64.b64encode(hashlib.sha256((pw + hello["d"]["salt"]).encode()).digest()).decode()
        auth = base64.b64encode(hashlib.sha256((secret + hello["d"]["challenge"]).encode()).digest()).decode()
        ident["d"]["authentication"] = auth
    ws.send(json.dumps(ident))
    rep = json.loads(ws.recv(timeout=3))
    if rep.get("op") != 2:
        ws.close()
        raise RuntimeError("authentification OBS refusee (mauvais mot de passe ?)")
    return ws

def _request(request_type, data=None):
    with _lock:
        ws = _connect()
        try:
            ws.send(json.dumps({"op": 6, "d": {"requestType": request_type,
                                               "requestId": "jarvis-" + request_type,
                                               "requestData": data or {}}}))
            deadline = 8
            while deadline > 0:
                rep = json.loads(ws.recv(timeout=3))
                if rep.get("op") == 7 and rep.get("d", {}).get("requestId", "").startswith("jarvis-"):
                    return rep.get("d", {}).get("responseData") or {}
                deadline -= 1
            return {}
        finally:
            try: ws.close()
            except Exception: pass

def _scene_list():
    d = _request("GetSceneList")
    return [s["sceneName"] for s in d.get("scenes", [])]

def statut():
    try:
        d = _request("GetRecordState")
        scenes = _scene_list()
        return {"connected": True, "enregistrement": d.get("outputActive", False),
                "scene": d.get("currentScene") or "", "scenes": scenes}
    except Exception as e:
        return {"connected": False, "erreur": str(e)[:200]}

def action(**kw):
    """Commandes : statut | scenes | scene | record_start | record_stop | record_toggle | mute | unmute."""
    c = (kw.get("commande") or "").strip().lower()
    try:
        if c in ("", "statut"): return statut()
        if c == "scenes": return {"scenes": _scene_list()}
        if c == "scene":
            s = kw.get("scene") or kw.get("valeur")
            if not s: return {"erreur": "donne le nom de la scene"}
            _request("SetCurrentProgramScene", {"sceneName": s})
            return {"ok": True, "scene": s}
        if c in ("record_start", "record_stop", "record_toggle"):
            _request({"record_start": "StartRecord", "record_stop": "StopRecord",
                      "record_toggle": "ToggleRecord"}[c])
            return {"ok": True, "commande": c}
        if c in ("mute", "unmute"):
            src = kw.get("source")
            if not src: return {"erreur": "donne le nom de la source (micro, bureau...)"}
            _request("SetInputMute", {"inputName": src, "inputMuted": c == "mute"})
            return {"ok": True, "source": src, "muted": c == "mute"}
        return {"erreur": f"commande OBS inconnue : {c}"}
    except Exception as e:
        msg = str(e)
        if "ConnectionRefused" in msg or "refused" in msg.lower() or "timed out" in msg.lower():
            return {"connected": False,
                    "erreur": "OBS ne repond pas sur le port 4455 : lance OBS et active obs-websocket (port 4455)."}
        return {"erreur": msg[:200]}
