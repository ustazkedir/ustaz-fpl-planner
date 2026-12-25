"""Fetches each team in teams.txt from the public FPL API: squad, bank, selling prices, free transfers, chips."""
import json, os, sys
from common import ROOT, fpl, save
from squad import best_squad

def build(tid, entry, hist, trans, get_picks, start_cost, now_cost, done):
    ev = hist["current"]
    if not ev: raise ValueError("no gameweeks played yet")
    chips = {c["event"]: c["name"] for c in hist["chips"]}; last = ev[-1]["event"]
    base = last                                      # a Free Hit squad reverts, so use the one before it
    while chips.get(base) == "freehit" and base > 1: base -= 1
    picks = get_picks(base)["picks"]; bank = next(e for e in ev if e["event"] == base)["bank"]
    paid = {}
    for t in sorted(trans, key=lambda t: (t["event"], t.get("time", ""))):
        if chips.get(t["event"]) != "freehit" and t["event"] <= base: paid[t["element_in"]] = t["element_in_cost"]
    squad = []
    for p in picks:
        i = p["element"]; n = now_cost.get(i); b = paid.get(i, start_cost.get(i, n))
        squad.append(dict(id=i, sell=(b + (n - b) // 2 if n > b else n)))   # FPL keeps half of any rise
    weeks = {}                                       # who actually counted, after automatic subs, last two finished weeks
    for e in [e for e in ev if e["event"] in done][-2:]:
        weeks[e["event"]] = dict(points=e["points"], hit=e.get("event_transfers_cost", 0), chip=chips.get(e["event"]),
            picks=[[p["element"], p["multiplier"]] for p in get_picks(e["event"])["picks"]])
    ft = 1
    for e in ev[1:]:
        if chips.get(e["event"]) not in ("wildcard", "freehit"): ft = min(5, max(0, ft - e["event_transfers"]) + 1)
    return dict(id=tid, name=entry.get("name", ""),
        gw=last, points=ev[-1]["points"], total=ev[-1]["total_points"], rank=ev[-1]["overall_rank"], bank=bank, value=ev[-1]["value"], ft=ft, weeks=weeks,
        chips=[[c["name"], c["event"]] for c in hist["chips"]], squad=squad,
        captain=next((p["element"] for p in picks if p["is_captain"]), None), history=[[e["event"], e["points"], e["overall_rank"]] for e in ev])

def chip_squads(t, model):
    """For each prepared gameweek, the best squad this team can afford: for that week alone (Free Hit)
    and from that week to the end of the prepared weeks (Wildcard)."""
    money = t["bank"] + sum(q["sell"] for q in t["squad"]); pl, n, H = model["players"], model["next"], model["H"]
    return dict(money=money, next=n, freehit={n + w: best_squad(pl, 1, money, w) for w in range(H)},
        wildcard={n + w: best_squad(pl, H - w, money, w) for w in range(H - 1)})

def main():
    model = json.load(open(os.path.join(ROOT, "data", "model.json"), encoding="utf-8"))
    ids = [x.split("#")[0].strip() for x in open(os.path.join(ROOT, "teams.txt"))]; ids = [int(x) for x in ids if x]
    b = fpl("bootstrap-static/"); done = {e["id"] for e in b["events"] if e["finished"]}; b = b["elements"]
    now = {e["id"]: e["now_cost"] for e in b}; st = {e["id"]: e["now_cost"] - e["cost_change_start"] for e in b}; bad = 0
    for i in ids:
        try:
            t = build(i, fpl(f"entry/{i}/"), fpl(f"entry/{i}/history/"), fpl(f"entry/{i}/transfers/"), lambda g: fpl(f"entry/{i}/event/{g}/picks/"), st, now, done)
            try: t["chipSquads"] = chip_squads(t, model)
            except Exception as e: bad += 1; print("team", i, "chip squads FAILED:", repr(e)[:200])
            save(f"teams/{i}.json", t); print("team", i, "synced")
        except Exception as e: bad += 1; print("team", i, "FAILED, keeping the last copy:", repr(e)[:200])
    if bad: sys.exit(1)
if __name__ == "__main__": main()
