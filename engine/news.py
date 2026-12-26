"""Injuries, doubts, suspensions and players close to a ban, from the public FPL API."""
import datetime as dt
from common import fpl, save

LIMITS = [(5, 19, 1), (10, 32, 2)]      # this many yellows by the club's match number N means a ban of M matches

def build(b, fixtures):
    short = {t["id"]: t["short_name"] for t in b["teams"]}; played = dict.fromkeys(short, 0)
    for f in fixtures:
        if f["finished_provisional"]: played[f["team_h"]] += 1; played[f["team_a"]] += 1
    out, risk = [], []
    for e in b["elements"]:
        if e["status"] in "ids" and e["news"]:
            out.append(dict(id=e["id"], st=e["status"], ch=e["chance_of_playing_next_round"] or 0, nw=e["news"], at=e["news_added"]))
        y, n = e["yellow_cards"], played[e["team"]]
        for cards, by, ban in LIMITS:
            if y == cards - 1 and n < by and e["status"] != "u": risk.append(dict(id=e["id"], y=y, left=by - n, ban=ban))
    return dict(updated=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), out=out, risk=risk)

def main():
    n = build(fpl("bootstrap-static/"), fpl("fixtures/")); save("news.json", n); print("news:", len(n["out"]), "flagged,", len(n["risk"]), "one booking from a ban")
if __name__ == "__main__": main()
