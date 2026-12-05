# Module ecrans : Jarvis retient ta disposition preferee et la remet a l'identique.
# Utilisation : Jarvis, retiens ma disposition / Jarvis, remets ma disposition.
import os
try:
    import json
    CONFIG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")
except Exception:
    CONFIG = "config.json"

def run(action="place", **kw):
    try:
        import pywinctl
    except Exception:
        return "Il manque pywinctl : relance install.bat."
    cfg = {}
    try:
        cfg = json.load(open(CONFIG, encoding="utf-8"))
    except Exception:
        pass
    if action == "save":
        wins = [w for w in pywinctl.getAllWindows() if w.title.strip()]
        cfg["disposition"] = [{"titre": w.title, "x": w.left, "y": w.top, "l": w.width, "h": w.height} for w in wins]
        json.dump(cfg, open(CONFIG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return "Disposition retenue : " + str(len(wins)) + " fenetres."
    if action == "forget":
        cfg.pop("disposition", None)
        json.dump(cfg, open(CONFIG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        return "Disposition oubliee."
    disp = cfg.get("disposition") or []
    if not disp:
        return "Pas encore de disposition enregistree. Ouvre tes fenetres comme tu aimes, puis : Jarvis, retiens ma disposition."
    ok = 0
    for w in pywinctl.getAllWindows():
        for d in disp:
            if w.title.strip() and (w.title == d["titre"] or d["titre"] in w.title):
                try:
                    w.moveTo(d["x"], d["y"]); w.resize(d["l"], d["h"]); ok += 1
                except Exception:
                    pass
    return "Disposition remise pour " + str(ok) + " fenetre(s)."
