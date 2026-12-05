# -*- coding: utf-8 -*-
"""JARVIS NEO 2 - Journal des actions : chaque action importante est tracee, lisible, exportable."""
import json, os, time

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
JOURNAL_PATH = os.path.join(DATA_DIR, "journal.jsonl")
MAX_LINES = 400

def _ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")

def log(action, detail="", source="manuel", ok=True):
    """Enregistre une action dans le journal. source : manuel | routine | auto."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        entry = {"ts": _ts(), "action": action, "detail": str(detail)[:300],
                 "source": source, "ok": bool(ok)}
        with open(JOURNAL_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        _rotate()
        return True
    except Exception:
        return False

def _rotate():
    try:
        with open(JOURNAL_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()
        if len(lines) > MAX_LINES:
            with open(JOURNAL_PATH, "w", encoding="utf-8") as f:
                f.writelines(lines[-MAX_LINES:])
    except Exception:
        pass

def read(last=50):
    """Lit les dernieres entrees, les plus recentes d'abord."""
    try:
        with open(JOURNAL_PATH, "r", encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines() if l.strip()]
    except Exception:
        return []
    out = []
    for l in lines[-last:]:
        try: out.append(json.loads(l))
        except Exception: pass
    return list(reversed(out))

def clear():
    try:
        os.remove(JOURNAL_PATH)
        return True
    except Exception:
        return False
