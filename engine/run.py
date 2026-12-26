"""Builds data/model.json (predictions) and data/accuracy.json (backtest)."""
import json, os, sys, datetime as dt
import numpy as np, pandas as pd
from common import ROOT, MAX_H, save
from load import load
import model as M
from squad import best_squad
r1 = lambda x, n=2: round(float(x), n)

def backtest(p, m, end, dl):
    """Replays this season: before each gameweek, train on the past only and predict up to 8 weeks ahead."""
    wk, hz, rows, cum = [], [], {}, []
    for t in range(M.OFF + 2, end + 1):
        mod = M.Model().fit(M.training(p, m, t)); te = p[(p.t == t)].reset_index(drop=True); H = min(MAX_H, end - t + 1)
        pts, _, _ = M.horizon(mod, te, m, M.ratings(m, t), t, H, dl)
        te["pred"] = pts[:, 0]
        for c, v in zip(te.player_code, te.pred): rows.setdefault(int(c), {})[t - M.OFF] = r1(v, 1)
        e = te[(te.m3 > 0) & te.fpl.notna() & te.event_points.notna()]; y = e.event_points
        wk.append(dict(gw=t - M.OFF, n=len(e), model=r1((y - e.pred).abs().mean(), 3), form=r1((y - e.form5).abs().mean(), 3), fpl=r1((y - e.fpl).abs().mean(), 3)))
        for k, n in enumerate((2, 5, 5, 3)):
            g = e[e.pos == k]; hz.append(dict(pos=k, n=n, **{a: g.nlargest(n, b).event_points.mean() for a, b in (("model","pred"),("form","form5"),("fpl","fpl"))}))
        act = p.pivot_table(index="player_code", columns="t", values="event_points")
        for h in range(1, H + 1):
            a = act.reindex(e.player_code)[[t + i for i in range(h)]].sum(axis=1).values
            cum.append(dict(h=h, model=np.abs(a - pts[e.index, :h].sum(1)).mean(), form=np.abs(a - e.form5.values * h).mean(), rho=pd.Series(a).corr(pd.Series(pts[e.index, :h].sum(1)), method="spearman"), rho_form=pd.Series(a).corr(pd.Series(e.form5.values), method="spearman")))
        print("backtest GW", t - M.OFF, wk[-1], flush=True)
    top = pd.DataFrame(hz).groupby("pos").mean().round(2).reset_index().to_dict("records"); c = pd.DataFrame(cum).groupby("h").mean().round(3).reset_index().to_dict("records")
    return dict(through=end - M.OFF, weeks=wk, top=top, horizon=c, pred=rows)

def earned(a):
    """How a player's points in a finished gameweek were made, in plain words."""
    if not a.minutes: return "Did not play"
    n = lambda v, s: f"{int(v)} {s}" + ("" if v == 1 else "s"); o = []
    if a.goals_scored: o.append(n(a.goals_scored, "goal"))
    if a.assists: o.append(n(a.assists, "assist"))
    if a.clean_sheets and a.pos <= 2: o.append("clean sheet")
    if a.dcf: o.append("defensive contributions")
    if a.pos == 0 and a.saves >= 3: o.append(n(a.saves, "save"))
    if a.penalties_saved: o.append("penalty saved")
    if a.bonus: o.append(f"{int(a.bonus)} bonus")
    if a.pos <= 1 and a.goals_conceded >= 2: o.append(f"{int(a.goals_conceded)} conceded")
    if a.penalties_missed: o.append("penalty missed")
    if a.own_goals: o.append("own goal")
    if a.red_cards: o.append("red card")
    elif a.yellow_cards: o.append("yellow card")
    return ", ".join(o) or "Appearance only"

def main():
    L = load(); p = M.frame(L); m = L["m"]; m["t"] = m.season * M.OFF + m.gw
    nx = L["next"]; tn = M.OFF + nx; H = min(MAX_H, 38 - nx + 1); dl = {M.OFF + e["id"]: e["deadline"] for e in L["events"]}
    if L["have"] < nx - 1: print(f"WARNING: archive has GW{L['have']} but the next gameweek is GW{nx}")
    tr = M.training(p, m, tn); mod = M.Model().fit(tr); R = M.ratings(m, tn)
    te = p[p.t == tn].reset_index(drop=True); pts, mins, br = M.horizon(mod, te, m, R, tn, H, dl)
    apath = os.path.join(ROOT, "data", "accuracy.json"); acc = json.load(open(apath)) if os.path.exists(apath) else {}
    if acc.get("through") != L["have"] or acc.get("v") != 1 or "--backtest" in sys.argv:
        acc = backtest(p, m, M.OFF + L["have"], dl); acc["v"] = 1; save("accuracy.json", acc)
    hist = p[(p.season == 1) & p.minutes.notna()].groupby("player_code"); hist = {c: g for c, g in hist}
    now = L["now"].set_index("player_code"); short = dict(zip(L["teams"].code, L["teams"].short_name)); pl = []
    for i, r in te.iterrows():
        q = now.loc[r.player_code]; g = hist.get(r.player_code); pr = acc["pred"].get(str(int(r.player_code)), acc["pred"].get(int(r.player_code), {}))
        h = [[int(a.gw), int(a.event_points), int(a.minutes), pr.get(str(a.gw), pr.get(int(a.gw)))] for a in g.tail(10).itertuples()] if g is not None else []
        z = g[g.gw == L["have"]] if g is not None else []
        pl.append(dict(**({"e": earned(z.iloc[0])} if len(z) else {}), id=int(q.id), n=q.web_name, f=f"{q.first_name} {q.second_name}", t=short[int(r.team_code)], p=int(r.pos), c=round(float(q.now_cost) * 10), sc=round(float(q.now_cost) * 10) - int(q.cost_change_start),
            s=float(q.selected_by_percent), st=q.status, nw=q.news if isinstance(q.news, str) else "", ch=int(r.chance), fo=float(q.form), tp=int(q.total_points),
            x=[r1(v) for v in pts[i]], m=[int(round(v)) for v in mins[i]], b=[r1(v) for v in br[i]], h=h))
    fx = {}
    for k in range(H):
        for f in M.fixtures(m, R, tn + k).itertuples():
            fx.setdefault(short[f.team_code], {}).setdefault(str(nx + k), []).append([short[f.opp], f.home, r1(f.lf), r1(f.la), r1(f.cs)])
    res = {}
    for r in m[(m.t == M.OFF + L["have"]) & m.fin].itertuples():
        a, b = short[r.h], short[r.a]; x, y = int(r.hs), int(r.as_)
        res.setdefault(a, []).append([b, 1, x, y]); res.setdefault(b, []).append([a, 0, y, x])
    # predictions for the gameweek being played now, kept from before its deadline, for the live page
    old = os.path.join(ROOT, "data", "model.json"); old = json.load(open(old, encoding="utf-8")) if os.path.exists(old) else {}
    cur = {"gw": old["next"], "x": {p["id"]: p["x"][0] for p in old["players"]}} if old.get("next") == nx - 1 else old.get("cur") if old.get("next") == nx else None
    chip100 = dict(money=1000, next=nx, freehit={nx + w: best_squad(pl, 1, 1000, w) for w in range(H)}, wildcard={nx + w: best_squad(pl, H - w, 1000, w) for w in range(H - 1)})
    best = {}
    for h in range(1, H + 1): best[h] = best_squad(pl, h, 1000)
    save("model.json", dict(updated=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), live=L["live"], archive=L["have"], next=nx, H=H, last=dict(gw=L["have"], avg=L["avg"], results=res),
        parts=M.PARTS + ["Model adjustment"], events=[e for e in L["events"] if nx <= e["id"] < nx + H],
        teams={short[c]: n for c, n in zip(L["teams"].code, L["teams"].name)}, tid={int(i): s for i, s in zip(L["teams"].id, L["teams"].short_name)}, cur=cur, chip100=chip100, fixtures=fx, players=pl, best=best))
    print("done: GW", nx, "players", len(pl), "training rows", len(tr), "live feed", L["live"])
if __name__ == "__main__":
    main()
    try: import news; news.main()
    except Exception as e: print("news FAILED, keeping the last copy:", repr(e)[:200])
