"""Shared paths and helpers."""
import json, os, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("FPL_SRC", os.path.join(ROOT, ".cache", "core")) + "/data/"
SEASONS = [("2025-2026", 0), ("2026-2027", 1)]   # last season, this season
MAX_H = 8                                        # furthest gameweek ahead that is prepared
FPL = "https://fantasy.premierleague.com/api/"

def fpl(path):
    r = urllib.request.Request(FPL + path, headers={"User-Agent": "Mozilla/5.0 (ustaz-fpl-planner)"})
    return json.load(urllib.request.urlopen(r, timeout=30))

def save(name, obj):
    with open(os.path.join(ROOT, "data", name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
