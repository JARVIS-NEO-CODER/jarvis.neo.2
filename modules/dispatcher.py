# Module dispatcher (brouillon ETS2) : Jarvis conseille les jobs selon la paye au km.
# A ameliorer ensemble : il lit la telemetrie si le serveur ETS2 tourne, sinon il te dit quoi activer.
import json, urllib.request

def run(**kw):
    try:
        t = json.load(urllib.request.urlopen("http://localhost:25555/api/ets2/telemetry", timeout=2))
    except Exception:
        return "Pas de telemetrie detectee sur le port 25555. Lance ETS2 et active le serveur telemetrie (option du jeu ou du mod telemetry), puis reessaie."
    n = t.get("navigation", {}) or {}
    j = t.get("job", {}) or {}
    dst = (n.get("estimatedDistance") or 0) / 1000.0
    profit = j.get("income") or 0
    if not profit:
        return "Pas de job en cours. Prends une offre dans le jeu, puis je te calcule la paye au km et l'heure d'arrivee prevue."
    r = profit / max(dst, 1.0)
    return "Job en cours : " + str(round(profit)) + " euros pour " + str(round(dst)) + " km, soit " + str(round(r, 1)) + " euros/km. Limite 80 km/h de moyenne pour etre dans les temps."
