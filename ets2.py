# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Telemetrie ETS2/ATS reelle.

Lit le serveur de telemetrie installe avec le jeu (plugin SCS / ETS2 Telemetry Server,
http://localhost:25555/api/ets2/telemetry). Si le jeu n'est pas lance, Jarvis dit
honnêtement qu'il n'a aucune donnee : il n'invente jamais une vitesse ou un camion.
"""
import json, time, threading, urllib.request

URLS = ["http://localhost:25555/api/ets2/telemetry",
        "http://127.0.0.1:25555/api/ets2/telemetry"]
_cache = {"t": 0.0, "data": None}
_lock = threading.Lock()

def _fetch(url, timeout=1.5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def _read():
    for u in URLS:
        try:
            return _fetch(u)
        except Exception:
            continue
    return None

def _num(x):
    try: return round(float(x), 1)
    except Exception: return None

def get():
    """Donnees reelles ou {'connected': False}. Cache 0.5 s."""
    with _lock:
        if _cache["data"] is not None and time.time() - _cache["t"] < 0.5:
            return _cache["data"]
    raw = _read()
    if not raw or not isinstance(raw, dict) or not raw.get("game", {}).get("connected", raw.get("paused") is not None):
        out = {"connected": False,
               "note": "Jeu non lance ou serveur de telemetrie absent (plugin SCS/telemetry server)."}
    else:
        g, t = raw.get("game", {}) or {}, raw.get("truck", {}) or {}
        out = {
            "connected": True,
            "jeu": ("ATS" if g.get("gameName", "").lower().startswith("ats") else "ETS2"),
            "pause": bool(g.get("paused")),
            "vitesse_kmh": _num(t.get("speedKmh") if t.get("speedKmh") is not None else
                                (float(t.get("speed", 0)) * 3.6 if t.get("speed") is not None else None)),
            "rpm": _num(t.get("engineRpm")),
            "rapport": t.get("gearDashboardDisplay") or t.get("gear"),
            "carburant_pct": _num(t.get("fuelRelativeValue") if t.get("fuelRelativeValue") is not None else
                                  (float(t.get("fuel", 0) / max(float(t.get("fuelCapacity", 1)), 0.1)) * 100 if t.get("fuel") is not None else None)),
            "usure_moteur_pct": _num(t.get("wearEngine")),
            "limite_kmh": _num(g.get("speedLimitKmh")) or _num((raw.get("navigation", {}) or {}).get("speedLimitKmh")),
        }
        # on ne garde que les valeurs vraiment recues
        out = {k: v for k, v in out.items() if v is not None}
        if "connected" not in out: out["connected"] = True
    with _lock:
        _cache["t"], _cache["data"] = time.time(), out
    return out

def texte():
    d = get()
    if not d.get("connected"):
        return "Pas de telemetrie : le jeu ne tourne pas ou le plugin de telemetrie n'est pas installe."
    bits = [f"{d.get('jeu','ETS2')}", f"{d.get('vitesse_kmh',0)} km/h"]
    if d.get("rpm"): bits.append(f"{int(d['rpm'])} tr/min")
    if d.get("rapport") is not None: bits.append(f"rapport {d['rapport']}")
    if d.get("carburant_pct") is not None: bits.append(f"carburant {int(d['carburant_pct'])} %")
    if d.get("pause"): bits.append("en pause")
    return " | ".join(bits)
