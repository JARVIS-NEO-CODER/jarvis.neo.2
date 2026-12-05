# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Modes contextuels : NORMAL, TRAVAIL, JEU, APPEL.
Chaque mode applique de vraies actions (apps, volume, minuteur). Quand ETS2 se lance,
JARVIS passe en mode JEU tout seul, et repasse en NORMAL quand il se ferme."""
import json, os, threading, time
import psutil
import actions
import journal

STORE = os.path.join("data", "mode.json")

ETSA_PROCS = ("ets2", "eurotrucks2")
DISTRACTIONS = ("chrome", "msedge", "firefox", "spotify")

DEFS = {
    "normal":  {"titre": "NORMAL",
                "desc": "Tout revient à la normale : minuteur coupé, distractions autorisées.",
                "vol": None, "ouvrir": [], "fermer": []},
    "travail": {"titre": "TRAVAIL",
                "desc": "Ferme les distractions (navigateur, Steam, Spotify), volume à 40 %, "
                        "et un cycle de concentration : 25 min de travail, 5 min de pause, annoncé à voix haute.",
                "vol": 40, "ouvrir": [], "fermer": DISTRACTIONS + ("steam",)},
    "jeu":     {"titre": "JEU",
                "desc": "Ferme le navigateur et Spotify, ouvre Discord, volume à 60 %. "
                        "L'onglet AUTO affiche la télémétrie ETS2 en direct.",
                "vol": 60, "ouvrir": ["discord"], "fermer": DISTRACTIONS},
    "appel":   {"titre": "APPEL",
                "desc": "Ouvre Discord, volume à 80 %, environnement rangé pour parler.",
                "vol": 80, "ouvrir": ["discord"], "fermer": []},
}

_lock = threading.Lock()
_pomo_stop = threading.Event()
_pomo_thread = None

def _load():
    try:
        return json.load(open(STORE, encoding="utf-8"))
    except Exception:
        return {}

def _save(d):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    json.dump(d, open(STORE, "w", encoding="utf-8"))

def current():
    return _load().get("mode", "normal")

def status():
    m = _load()
    d = DEFS.get(m.get("mode", "normal"), DEFS["normal"])
    auto = m.get("auto", False)
    return {"mode": m.get("mode", "normal"), "desc": d["desc"], "auto": auto,
            "auto_mode": m.get("auto_mode", True), "pause_fin": m.get("pause_fin")}

def _cfg():
    try:
        import server
        return server._config()
    except Exception:
        return {}

def set(nom, auto=False):
    nom = (nom or "normal").lower().strip()
    if nom not in DEFS:
        return f"Mode inconnu : {nom}. Modes : normal, travail, jeu, appel."
    with _lock:
        d = DEFS[nom]
        res = []
        # arrête le cycle de concentration en cours, quel que soit le nouveau mode
        _pomo_stop.set()
        for app in d["fermer"]:
            try:
                r = actions.close_app(app)
                if "aucun processus" not in r:
                    res.append(f"{app} fermé")
            except Exception:
                pass
        for app in d["ouvrir"]:
            try:
                actions.open_app(app); res.append(f"{app} ouvert")
            except Exception:
                pass
        if d["vol"] is not None:
            try:
                actions.set_volume(d["vol"]); res.append(f"volume {d['vol']} %")
            except Exception:
                pass
        msg = f"Mode {d['titre']} activé"
        if nom == "travail":
            _start_pomodoro(); res.append("concentration 25/5 en route")
        elif nom == "normal":
            res.append("minuteur coupé")
        try:
            actions.notify("JARVIS NEO 2", msg + (" (auto)" if auto else ""))
        except Exception:
            pass
        try:
            actions.speak_line(f"Mode {d['titre'].lower()} activé" + (". Je te laisse jouer." if nom == "jeu" else ""))
        except Exception:
            pass
        st = _load(); st["mode"] = nom; st["auto"] = bool(auto)
        if nom != "travail": st.pop("pause_fin", None)
        _save(st)
        try:
            journal.log("mode:auto" if auto else "manuel", "mode_" + nom)
        except Exception:
            pass
    return msg + (f" ({'; '.join(res)})" if res else "")

# ---------- cycle de concentration 25/5 ----------
def _start_pomodoro():
    global _pomo_thread
    _pomo_stop.clear()
    def run():
        n = 0
        while not _pomo_stop.is_set():
            n += 1
            st = _load(); st["pause_fin"] = None; _save(st)
            try:
                actions.notify("JARVIS", f"Concentration {n} : 25 minutes. Je te préviens à la pause.")
                actions.speak_line(f"Cycle {n} : 25 minutes de concentration.")
            except Exception:
                pass
            if _pomo_stop.wait(25 * 60): break
            st = _load()
            fin = time.strftime("%H:%M", time.localtime(time.time() + 5 * 60))
            st["pause_fin"] = fin; _save(st)
            try:
                actions.notify("JARVIS", f"Pause 5 minutes (jusqu'à {fin}). Lève-toi, bois un coup.")
                actions.speak_line("Pause de cinq minutes.")
            except Exception:
                pass
            if _pomo_stop.wait(5 * 60): break
    _pomo_thread = threading.Thread(target=run, daemon=True)
    _pomo_thread.start()

# ---------- bascule automatique ETS2 ----------
def start_auto():
    def loop():
        while True:
            try:
                if _cfg().get("auto_mode", True):
                    jeu = False
                    for p in psutil.process_iter(["name"]):
                        n = (p.info["name"] or "").lower()
                        if any(k in n for k in ETSA_PROCS):
                            jeu = True; break
                    cur = current()
                    if jeu and cur != "jeu":
                        set("jeu", auto=True)
                    elif not jeu and cur == "jeu":
                        set("normal", auto=True)
            except Exception:
                pass
            time.sleep(5)
    threading.Thread(target=loop, daemon=True).start()
