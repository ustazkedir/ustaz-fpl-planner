"""Decides if a scheduled run should do the work: data over 10 hours old, a deadline within 3 hours, or a deadline just passed."""
import datetime as dt, json, os
from common import ROOT
now = dt.datetime.now(dt.timezone.utc); go = os.environ.get("GITHUB_EVENT_NAME") != "schedule"
try:
    d = json.load(open(os.path.join(ROOT, "data", "model.json"))); p = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    go = go or (now - p(d["updated"])).total_seconds() > 36000 or any(0 < (p(e["deadline"]) - now).total_seconds() < 10800 for e in d["events"]) \
        or any(e["id"] == d["next"] and p(e["deadline"]) < now for e in d["events"])          # deadline passed: move on to the next gameweek
except Exception: go = True
print("run =", go); open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(f"go={'true' if go else 'false'}\n")
