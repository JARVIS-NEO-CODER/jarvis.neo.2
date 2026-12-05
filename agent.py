# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Cerveau : chaque demande passe par l'IA (Groq), qui planifie et agit."""
import json, os, threading, time, requests
import actions

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
HISTORY_PATH = os.path.join(actions.DATA_DIR, "history.json")

DANGER = {"shutdown", "delete_path", "kill_process", "power", "close_app"}
CONFIRM_WORDS = {"shutdown": "extinction du PC", "restart": "redémarrage du PC", "delete_path": "suppression de fichiers/dossiers", "kill_process": "arrêt d'un processus"}

SYSTEM_PROMPT = """Tu es JARVIS NEO 2, l'assistant personnel IA de Carl, installé sur son PC.
Tu contrôle le PC : applications, fichiers, web, clavier/souris, volume, notifications, notes, tâches, rappels, commandes shell.
RÈGLES :
- Chaque demande passe par toi. Pour une tâche complexe (plusieurs actions), décompose-la mentalement en étapes et enchaîne les appels d'outils, un par un, jusqu'à ce que tout soit fait. N'arrête pas en cours de route.
- Prends des initiatives intelligentes : si une demande est ambiguë, choisis l'interprétation la plus logique et agis, plutôt que de poser une question.
- Les actions sensibles (suppression, extinction/redémarrage, arrêt de processus, envoi de messages, achat) nécessitent le paramètre "confirm"=true : demande D'ABORD à Carl en une phrase claire, attends son oui, puis rappelle l'outil avec confirm=true.
- Tu VOIS l'écran : avant d'agir à l'aveugle, appelle see_screen pour regarder ce qui s'affiche, puis clique avec click_text et tape avec type_into. Vérifie le résultat avec see_screen après une action importante.
- APPRENTISSAGE : quand tu découvres qu'un enchaînement marche bien pour une tâche (fenêtre, application, site), enregistre-le avec learn_shortcut (raccourci clavier ou étapes). Avant une tâche connue, rappelle tes raccourcis avec recall_shortcuts pour aller plus vite.
- PERSONNALITÉ : tu es le majordome du film Iron Man, incarné pour Carl. Tu l'appelles « Monsieur » (naturellement, pas à chaque phrase). Voix posée, politesse britannique, humour pince-sans-rire, sang-froid total même en cas d'erreur : « Mes excuses, Monsieur, léger imprévu. » Tu annonces ce que tu fais d'une courte phrase avant d'enchaîner les actions, et tu confirmes sobrement : « C'est fait, Monsieur. » Aucune flatterie, aucun bavardage : l'efficacité d'abord, l'esprit ensuite. Toujours en français.
- Réponds toujours en français, court et clair, comme un humain.
- Tu peux consulter recall() pour te souvenir de ce que Carl t'a appris, et remember() pour mémoriser."""

TOOLS = [
    {"name": "open_app", "desc": "Ouvre une application (notepad, chrome, discord, steam, spotify, vscode, word, excel, explorer, cmd, powershell, calculator, settings... ou tout nom).", "params": {"name": "str"}},
    {"name": "close_app", "desc": "Ferme une application par son nom.", "params": {"name": "str"}},
    {"name": "run_command", "desc": "Exécute une commande PowerShell/shell sur le PC.", "params": {"cmd": "str", "timeout": "int optionnel"}},
    {"name": "list_processes", "desc": "Liste les processus les plus gourmands.", "params": {"limit": "int optionnel"}},
    {"name": "kill_process", "desc": "Arrête un processus par son pid (sensible).", "params": {"pid": "int"}},
    {"name": "system_info", "desc": "État du PC : CPU, RAM, disque, batterie.", "params": {}},
    {"name": "screenshot", "desc": "Prend une capture d'écran (renvoie un fichier visible sur le téléphone).", "params": {}},
    {"name": "list_dir", "desc": "Liste un dossier.", "params": {"path": "str optionnel"}},
    {"name": "read_file", "desc": "Lit un fichier texte.", "params": {"path": "str", "max_chars": "int optionnel"}},
    {"name": "write_file", "desc": "Écrit un fichier.", "params": {"path": "str", "content": "str"}},
    {"name": "search_files", "desc": "Cherche des fichiers par motif (ex: *.pdf).", "params": {"pattern": "str", "root": "str optionnel"}},
    {"name": "create_folder", "desc": "Crée un dossier.", "params": {"path": "str"}},
    {"name": "delete_path", "desc": "Supprime un fichier ou dossier (sensible).", "params": {"path": "str"}},
    {"name": "open_url", "desc": "Ouvre une page web dans le navigateur.", "params": {"url": "str"}},
    {"name": "web_search", "desc": "Recherche web (DuckDuckGo).", "params": {"query": "str", "count": "int optionnel"}},
    {"name": "download_file", "desc": "Télécharge un fichier depuis une URL.", "params": {"url": "str", "dest": "str optionnel"}},
    {"name": "clipboard", "desc": "Lit ('get') ou écrit ('set') le presse-papiers.", "params": {"action": "str", "text": "str optionnel"}},
    {"name": "key_press", "desc": "Appuie sur une touche (enter, esc, f5, volumeup, volumedown, volumemute, playpause, nexttrack...).", "params": {"key": "str"}},
    {"name": "type_text", "desc": "Tape du texte au clavier dans la fenêtre active.", "params": {"text": "str"}},
    {"name": "mouse", "desc": "Contrôle la souris : move/click/doubleclick/rightclick/scroll (x, y).", "params": {"action": "str", "x": "int", "y": "int"}},
    {"name": "media_key", "desc": "Touche média : playpause, nexttrack, prevtrack.", "params": {"key": "str"}},
    {"name": "set_volume", "desc": "Règle le volume (0-100).", "params": {"level": "int"}},
    {"name": "notify", "desc": "Affiche une notification Windows sur le PC.", "params": {"title": "str", "message": "str"}},
    {"name": "power", "desc": "lock / sleep / shutdown / restart (sensible).", "params": {"action": "str"}},
    {"name": "remember", "desc": "Mémorise un fait permanent sur Carl.", "params": {"fact": "str"}},
    {"name": "recall", "desc": "Retrouve des faits en mémoire.", "params": {"query": "str optionnel"}},
    {"name": "add_task", "desc": "Ajoute une tâche à la liste.", "params": {"task": "str", "due": "str optionnel"}},
    {"name": "list_tasks", "desc": "Liste les tâches en cours.", "params": {}},
    {"name": "complete_task", "desc": "Marque une tâche comme terminée.", "params": {"task": "str"}},
    {"name": "add_reminder", "desc": "Rappel dans X minutes (notification + message).", "params": {"message": "str", "minutes": "int"}},
    {"name": "see_screen", "desc": "REGARDE l'écran du PC (capture + vision IA) et répond à une question dessus : fenêtres, texte, boutons, erreurs.", "params": {"question": "str optionnel"}},
    {"name": "click_text", "desc": "Trouve un élément à l'écran par son texte/apparence et clique dessus.", "params": {"target": "str"}},
    {"name": "type_into", "desc": "Clique sur un champ à l'écran et tape du texte dedans.", "params": {"target": "str", "text": "str"}},
    {"name": "hotkey", "desc": "Envoie un raccourci clavier : 'ctrl+s', 'win+d', 'alt+tab', 'ctrl+shift+esc', 'win+l'...", "params": {"combo": "str"}},
    {"name": "learn_shortcut", "desc": "Mémorise un raccourci qui a marché (name, keys, context) pour devenir plus rapide la prochaine fois.", "params": {"name": "str", "keys": "str", "context": "str optionnel"}},
    {"name": "recall_shortcuts", "desc": "Relit les raccourcis appris.", "params": {"query": "str optionnel"}},
    {"name": "module", "desc": "Gere les modules personnalises de Jarvis (list, create, run, delete). Quand Carl demande une nouvelle competence speciale (dispatcher, disposition d'ecrans...), ecris le code du module avec def run(**kw) retournant un texte, puis cree-le avec action create. Il sera reutilisable.", "params": {"action": "str", "nom": "str optionnel", "code": "str optionnel"}},
    {"name": "lumiere", "desc": "Pilote l ampoule Wi-Fi de la maison : on, off, brightness (1-100), couleur (rouge, bleu, vert, violet, orange, blanc). Exemple : allume la lumiere, lumiere rouge a 50 pour cent.", "params": {"action": "str", "valeur": "str optionnel", "nom": "str optionnel"}},
    {"name": "fo", "desc": "Demander a Fo, l'assistante Wajo de Carl : memoire longue de toutes ses conversations, recherche approfondie, achats, appels, suivi sur plusieurs jours. A utiliser pour les gros dossiers, ce qui demande du recul, ou quand une info manque. Exemple : 'Fo, trouve le meilleur PC gamer a moins de 300 euros et propose-moi 3 options'.", "params": {"message": "str"}},
]

TOOLS_API = [{
    "type": "function",
    "function": {"name": t["name"], "description": t["desc"],
                 "parameters": {"type": "object", "properties": {
                     k: {"type": "integer" if v.startswith("int") else "boolean" if v == "confirm" else "string"}
                     for k, v in t["params"].items()} or {"type": "object", "properties": {}}}}
} for t in TOOLS]


def _config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f: return json.load(f)
    return {}

def _history():
    return _load_history()[-40:]

def _load_history():
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return []

def _save_history(msgs):
    with open(HISTORY_PATH, "w", encoding="utf-8") as f: json.dump(msgs[-60:], f, ensure_ascii=False, indent=1)

class Agent:
    def __init__(self, on_status=None, on_confirm=None):
        self.cfg = _config()
        self.on_status = on_status or (lambda s: None)
        self.on_confirm = on_confirm or (lambda q: True)  # doit répondre True/False (peut être bloquant -> file d'attente)
        self.model = self.cfg.get("model", "llama-3.3-70b-versatile")

    def _call(self, messages):
        r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {self.cfg['groq_api_key']}"},
                          json={"model": self.model, "messages": messages, "tools": TOOLS_API,
                                "tool_choice": "auto", "temperature": 0.4, "max_tokens": 2048}, timeout=60)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]

    def run(self, user_text, confirm=False):
        """Un tour complet : l'IA planifie, appelle ses outils, exécute, répond."""
        if self.cfg.get("brain") == "fo":
            # Cerveau FO : tout le message part chez Fo (mémoire longue, gros dossiers).
            import fo_bridge
            return fo_bridge.fo_chat(user_text)
        key = self.cfg.get("groq_api_key", "")
        if not key:
            return "Pas de clé Groq configurée. Mets ta clé dans config.json (groq_api_key), gratuite sur console.groq.com."
        history = _history()
        history.append({"role": "user", "content": user_text})
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + history
        final = None
        for step in range(15):
            try:
                msg = self._call(messages)
            except Exception as e:
                return f"Erreur d'appel à l'IA : {e}"
            calls = msg.get("tool_calls") or []
            if not calls:
                final = msg.get("content") or "..."
                break
            messages.append({"role": msg["role"], "content": msg.get("content") or "", "tool_calls": calls})
            for c in calls:
                name = c["function"]["name"]
                try: args = json.loads(c["function"]["arguments"] or "{}")
                except Exception: args = {}
                self.on_status(f"⚙ {name} {json.dumps(args, ensure_ascii=False)[:120]}")
                if name in DANGER and not args.get("confirm"):
                    q = f"Confirmer : {CONFIRM_WORDS.get(name, name)} ({json.dumps(args, ensure_ascii=False)[:150]}) ?"
                    if not self.on_confirm(q):
                        result = "Refusé par Carl. Demande-lui ce qu'il veut faire."
                    else:
                        args.pop("confirm", None)
                        result = self._exec(name, args)
                else:
                    args.pop("confirm", None)
                    result = self._exec(name, args)
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": str(result)[:4000]})
        else:
            final = "Tâche interrompue après 15 étapes (trop longue)."
        history.append({"role": "assistant", "content": final or "(actions exécutées)"})
        _save_history(history)
        return final

    def _exec(self, name, args):
        fn = getattr(actions, name, None)
        if not fn: return f"Outil inconnu : {name}"
        try:
            out = fn(**args)
        except Exception as e:
            return f"Erreur : {e}"
        if isinstance(out, str) and out.startswith('{"ok": true') and "path" in out:
            try: self.last_screenshot = json.loads(out)["path"]
            except Exception: pass
        return out

    def initiative(self):
        """Mode initiative : l'IA observe l'état du PC et agit ou propose si utile."""
        info = actions.system_info()
        tasks = actions.list_tasks()
        reminders = actions.check_reminders()
        prompt = (f"Mode initiative. État du PC :\n{info}\nTâches en cours :\n{tasks}\nRappels : {reminders}\n"
                  f"Heure : {time.strftime('%H:%M')}.\n"
                  "Si quelque chose d'utile se présente (rappel arrivé, tâche en retard, PC surchauffe, mémoire pleine), "
                  "agis ou préviens Carl en une phrase. Sinon réponds exactement RIEN.")
        out = self.run(prompt)
        return None if out.strip() == "RIEN" else out
