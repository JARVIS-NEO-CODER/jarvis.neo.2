# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Veille et conseils.
JARVIS observe ce que Carl fait (apps lancées, actions demandées, état du PC)
et propose, au bon moment, une action concrète. Chaque conseil est une VRAIE
action qu'il exécute si Carl accepte (un clic, ou « vas-y »). Rien de décoratif."""
import json, os, threading, time
import psutil
import journal

STORE = os.path.join("data", "conseils.json")
COOLDOWN = 2 * 3600   # un même conseil pas plus d'une fois toutes les 2 h
WATCH_EVERY = 5       # secondes entre deux observations des processus
SLOW_EVERY = 300      # RAM / batterie : toutes les 5 min
MAX_PEND = 5

_lock = threading.Lock()

def _load():
    try:
        return json.load(open(STORE, encoding="utf-8"))
    except Exception:
        return {"pend": [], "hist": [], "cool": {}}

def _save(d):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    json.dump(d, open(STORE, "w", encoding="utf-8"))

def list_pend():
    return _load()["pend"]

def propose(titre, texte, tool, args=None, motif="", source="veille"):
    """Enregistre un conseil : une action réelle (tool + args) que Carl peut accepter."""
    if not tool:
        return
    d = _load()
    key = tool + ":" + json.dumps(args or {}, sort_keys=True)[:80]
    now = time.time()
    if now - d["cool"].get(key, 0) < COOLDOWN:
        return
    d["cool"][key] = now
    d["cool"] = {k: v for k, v in d["cool"].items() if now - v < 24 * 3600}
    cid = "c" + str(int(now * 1000))[-9:]
    item = {"id": cid, "titre": titre, "texte": texte, "motif": motif,
            "tool": tool, "args": args or {}, "ts": time.strftime("%d/%m %H:%M")}
    d["pend"] = (d["pend"] + [item])[-MAX_PEND:]
    d["hist"] = (d["hist"] + [dict(item, etat="proposé")])[-40:]
    _save(d)
    try:
        import actions
        actions.notify("JARVIS : une suggestion", f"{titre} — {texte}")
    except Exception:
        pass
    try:
        import server
        server.push({"type": "conseil", "conseil": item})
    except Exception:
        pass
    try:
        journal.log(source, "conseil:" + tool)
    except Exception:
        pass

def apply(cid):
    d = _load()
    it = next((x for x in d["pend"] if x["id"] == cid), None)
    if not it:
        return "Conseil introuvable ou déjà traité."
    d["pend"] = [x for x in d["pend"] if x["id"] != cid]
    _save(d)
    import actions
    fn = getattr(actions, it["tool"], None)
    if not fn:
        out = f"Action inconnue : {it['tool']}"
    else:
        try:
            out = fn(**it["args"])
        except Exception as e:
            out = f"Erreur : {e}"
    d = _load()
    d["hist"] = (d["hist"] + [dict(it, etat="accepté")])[-40:]
    _save(d)
    ok = not str(out).startswith("Erreur")
    try:
        journal.log("conseil", it["tool"], ok=ok)
    except Exception:
        pass
    return str(out)

def dismiss(cid):
    d = _load()
    it = next((x for x in d["pend"] if x["id"] == cid), None)
    d["pend"] = [x for x in d["pend"] if x["id"] != cid]
    if it:
        d["hist"] = (d["hist"] + [dict(it, etat="refusé")])[-40:]
    _save(d)
    return "refusé"

# ---------------------------------------------------------------- règles
def _ram_conseil():
    v = psutil.virtual_memory()
    if v.percent >= 88:
        # l'app la plus gourmande, hors JARVIS et hors système Windows
        best, best_mem = None, 0
        protect = ("server", "python", "jarvis", "system", "registry", "winlogon",
                   "csrss", "explorer", "dwm", "svchost", "lsass", "services")
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                n = (p.info["name"] or "").lower()
                if any(k in n for k in protect):
                    continue
                m = (p.info["memory_info"].rss or 0) / 1e6
                if m > best_mem:
                    best, best_mem = (p.info["pid"], p.info["name"]), m
            except Exception:
                pass
        if best and best_mem > 500:
            propose("PC en manque de mémoire",
                    f"La RAM est à {v.percent} %. Fermer {best[1]} ({int(best_mem)} Mo) ?",
                    "kill_process", {"pid": best[0]},
                    motif=f"RAM {v.percent} %")

def _battery_conseil():
    try:
        b = psutil.sensors_battery()
    except Exception:
        return
    if b and not b.power_plugged and b.percent <= 20:
        propose("Batterie faible",
                f"Batterie à {b.percent} % : branche le PC, je te préviens à 10 %.",
                "notify", {"title": "JARVIS", "message": "Pense à brancher le PC."},
                motif=f"batterie {b.percent} %")

def _mode_travail_fuite(nom_proc):
    try:
        import modes
        if modes.current() == "travail":
            propose("Fuite en mode travail",
                    f"{nom_proc} tourne alors qu'on est en mode TRAVAIL. Je le ferme ?",
                    "close_app", {"name": nom_proc}, motif="mode travail")
    except Exception:
        pass

def _appel_detecte():
    try:
        import modes
        if modes.current() == "normal":
            propose("Appel en cours ?",
                    "Discord tourne : je passe en mode APPEL (volume 80 %, environnement rangé) ?",
                    "mode", {"nom": "appel"}, motif="discord lancé")
    except Exception:
        pass

def on_process_diff(ajoutes):
    """appelé quand des processus apparaissent"""
    for n in ajoutes:
        low = n.lower()
        if "discord" in low:
            _appel_detecte()
        if "steam" in low or "chrome" in low or "spotify" in low or "firefox" in low:
            _mode_travail_fuite(low.split(".")[0])

def on_action(tool, args=None, resultat=""):
    """appelé après CHAQUE action demandée par Carl : JARVIS réfléchit à ce qui peut aider"""
    args = args or {}
    r = str(resultat)
    if tool == "open_app":
        nom = str(args.get("name", "")).lower()
        if any(k in nom for k in ("steam", "chrome", "spotify")):
            _mode_travail_fuite(nom)
        if "discord" in nom:
            _appel_detecte()
    if tool == "screenshot" and "Erreur" not in r:
        propose("Décrire l'écran",
                "Tu viens de prendre une capture : je te la décris ?",
                "see_screen", {}, motif="capture")
    if tool == "see_screen":
        pass
    if tool == "ets2" and "absent" in r.lower():
        pass  # le message du module explique déjà le plugin

def start_watch():
    def loop():
        prev = set()
        t_slow = 0.0
        while True:
            try:
                now = set()
                for p in psutil.process_iter(["name"]):
                    n = (p.info["name"] or "").lower()
                    if n:
                        now.add(n)
                ajoutes = {n.split(".")[0] for n in now - prev if n.endswith((".exe",))}
                if prev and ajoutes:
                    on_process_diff(sorted(ajoutes))
                prev = now
                if time.time() - t_slow > SLOW_EVERY:
                    t_slow = time.time()
                    _ram_conseil()
                    _battery_conseil()
            except Exception:
                pass
            time.sleep(WATCH_EVERY)
    threading.Thread(target=loop, daemon=True).start()
