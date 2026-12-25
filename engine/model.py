"""Points model.
Minutes (three small classifiers) x player rates x fixture goal expectation = scoring breakdown,
averaged with one gradient-boosted model per position. Predictions are per fixture, then summed."""
import re
import numpy as np, pandas as pd
from scipy.stats import poisson
from sklearn.ensemble import HistGradientBoostingRegressor as Reg, HistGradientBoostingClassifier as Clf
from load import POS, STATS
OFF = 38
GOAL = np.array([10, 6, 5, 4]); CS = np.array([4, 4, 1, 0])
Q = dict(max_iter=150, learning_rate=.04, max_leaf_nodes=12, min_samples_leaf=60, l2_regularization=5, random_state=7)
PARTS = ["Appearance","Goals","Assists","Clean sheet","Goals conceded","Saves","Defensive contributions","Bonus","Cards"]

def ratings(m, t, hl=14, pr=4.):
    """Attack and defense strength per club from xG (70%) and goals (30%), recent matches weighted more."""
    teams = sorted(set(m.h) | set(m.a)); old = set(m[m.season == 0].h)
    pa = np.array([1. if x in old else .8 for x in teams]); pd_ = np.array([1. if x in old else 1.22 for x in teams])
    d = m[(m.t < t) & m.fin]; ix = {x: i for i, x in enumerate(teams)}; n = len(teams)
    if d.empty: return ix, pa, pd_, 1.55, 1.25
    w = .5 ** ((t - d.t.values) / hl); h = d.h.map(ix).values; a = d.a.map(ix).values
    hg = np.where(d.hxg.isna(), d.hs, .7 * d.hxg + .3 * d.hs).astype(float); ag = np.where(d.axg.isna(), d.as_, .7 * d.axg + .3 * d.as_).astype(float)
    mh, ma = np.average(hg, weights=w), np.average(ag, weights=w); A, D = pa.copy(), pd_.copy()
    s = lambda i, v: np.bincount(i, v, n)
    for _ in range(12):
        A = (pr * pa + s(h, w * hg) + s(a, w * ag)) / (pr + s(h, w * mh * D[a]) + s(a, w * ma * D[h]))
        D = (pr * pd_ + s(h, w * ag) + s(a, w * hg)) / (pr + s(h, w * ma * A[a]) + s(a, w * mh * A[h]))
    return ix, A, D, mh, ma

def fixtures(m, R, t):
    """Both sides of every fixture in gameweek t, using ratings R."""
    ix, A, D, mh, ma = R; out = []
    for r in m[m.t == t].itertuples():
        i, j = ix[r.h], ix[r.a]; lh, la = mh * A[i] * D[j], ma * A[j] * D[i]
        out += [(r.h, r.a, 1, lh, la, A[i], D[i]), (r.a, r.h, 0, la, lh, A[j], D[j])]
    f = pd.DataFrame(out, columns=["team_code","opp","home","lf","la","att","dfn"])
    k = np.arange(1, 9); f["cs"] = np.exp(-f.la)
    f["pen2"] = [-(poisson.pmf(k, l) * (k // 2)).sum() for l in f.la]
    return f

RATE = ["expected_goals","expected_assists","saves","bonus","dcf","yellow_cards"]
BASE = STATS + ["r60","app","dcf"]
FE = [f"{c}_e{h}" for c in BASE for h in (2, 5, 15)] + ["minutes_l1","event_points_l1"]
FX = ["home","lf","la","att","dfn","cs","pen2"]
COLS = FE + ["chance","pen","now_cost"] + ["q_" + c for c in RATE] + FX

def frame(L):
    """One row per player and gameweek, features known before that gameweek, plus one row for the next."""
    p, T, now = L["p"].copy(), L["T"].copy(), L["now"]
    for d in (p, T): d["t"] = d.season * OFF + d.gw
    p = p.merge(T[["player_code","t","team_code"]], on=["player_code","t"], how="left")
    tn = OFF + L["next"]; p = p[p.t < tn]
    last = now[["player_code","position","team_code","now_cost"]].copy(); last["t"] = tn; last["season"] = 1; last["gw"] = L["next"]
    p = pd.concat([p, last], ignore_index=True).sort_values(["player_code","t"]).reset_index(drop=True)
    p["pos"] = p.position.map(POS); g = p.groupby("player_code")
    # injury flags, price and penalties as they stood BEFORE the gameweek
    for c in ["status","chance_of_playing_next_round","news","penalties_order","ep_next"]: p["pre_" + c] = g[c].shift(1)
    p["now_cost"] = g.now_cost.shift(1).fillna(p.now_cost)
    i = p.index[p.t == tn]; z = now.set_index("player_code").reindex(p.loc[i, "player_code"])
    for c in ["status","chance_of_playing_next_round","news","penalties_order","ep_next"]: p[("pre_" + c)] = p["pre_" + c].astype(object); p.loc[i, "pre_" + c] = z[c].astype(object).values
    p.loc[i, "now_cost"] = z.now_cost.values
    ch = pd.to_numeric(p.pre_chance_of_playing_next_round); out = p.pre_status.isin(["i","s","u","n"])
    p["chance"] = np.where(out, ch.fillna(0), ch.fillna(100)); p["pen"] = (pd.to_numeric(p.pre_penalties_order) == 1).astype(float)
    p["fpl"] = pd.to_numeric(p.pre_ep_next)
    p["r60"] = (p.minutes >= 60).astype(float).where(p.minutes.notna()); p["app"] = (p.minutes > 0).astype(float).where(p.minutes.notna())
    p["dcf"] = ((p.defensive_contribution >= np.where(p.pos == 1, 10, 12)) & (p.pos > 0)).astype(float).where(p.minutes.notna())
    new = {}; g = p.groupby("player_code")
    for c in BASE:
        s = g[c].shift(1)
        for h in (2, 5, 15): new[f"{c}_e{h}"] = s.groupby(p.player_code).ewm(halflife=h, ignore_na=True).mean().reset_index(level=0, drop=True)
    new["minutes_l1"] = g.minutes.shift(1); new["event_points_l1"] = g.event_points.shift(1)
    new["form5"] = g.event_points.transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
    new["m3"] = g.minutes.transform(lambda x: x.shift(1).rolling(3, min_periods=1).sum())
    p = pd.concat([p, pd.DataFrame(new)], axis=1)
    tr = p[p.season == 0].groupby("pos"); n90 = p.minutes_e15.fillna(0) / 90
    for c in RATE:                       # per-90 rates pulled toward the position average when minutes are few
        p["q_" + c] = (p[c + "_e15"].fillna(0) + .25 * p.pos.map(tr[c].sum() / (tr.minutes.sum() / 90))) / (n90 + .25)
    return p

def parts(d):
    pos = d.pos.values.astype(int); mm = d.xm.values / 90; att = d.lf.values / np.maximum(d.att.values * 1.45, .4); cs = d.cs.values
    gk, df = pos == 0, pos <= 1; q = lambda c: d["q_" + c].values
    return np.column_stack([d.p1 + d.p60, mm * att * q("expected_goals") * GOAL[pos], mm * att * q("expected_assists") * 3 * 1.25,
        d.p60 * cs * CS[pos], np.where(df, d.p60 * d.pen2, 0), np.where(gk, mm * q("saves") * np.clip(d.la / 1.4, .5, 1.8) / 3 * .85, 0),
        np.where(gk, 0, mm * q("dcf") * 2), mm * q("bonus") * np.where(pos >= 2, att, np.clip(cs / .27, .6, 1.6)), -mm * q("yellow_cards")])

class Model:
    def fit(s, tr):
        s.c1 = Clf(**Q).fit(tr[COLS + ["pos"]], tr.minutes > 0); s.c6 = Clf(**Q).fit(tr[COLS + ["pos"]], tr.minutes >= 60)
        s.rm = Reg(**Q).fit(tr[COLS + ["pos"]], tr.minutes)
        s.g = [Reg(**Q).fit(tr[tr.pos == k][COLS], tr[tr.pos == k].event_points) for k in range(4)]; return s
    def predict(s, d):
        X = d[COLS + ["pos"]]; d = d.copy()
        d["p1"] = s.c1.predict_proba(X)[:, 1]; d["p60"] = np.minimum(s.c6.predict_proba(X)[:, 1], d.p1); d["xm"] = np.clip(s.rm.predict(X), 0, 90)
        P = parts(d); gb = np.zeros(len(d))
        for k in range(4):
            i = (d.pos == k).values
            if i.any(): gb[i] = s.g[k].predict(d[COLS][i])
        return d.xm.values, P, .5 * P.sum(1) + .5 * gb

MON = {x: i + 1 for i, x in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
def availability(st, chance, news, k, deadline):
    """Share of normal minutes a flagged player is expected to have k gameweeks after the next one."""
    if st == "a" or not isinstance(st, str): return 1.
    if st in ("u", "n"): return 0.
    x = re.search(r"(?:back|until)\s+(\d{1,2})\s+([A-Z][a-z]{2})", str(news))
    if x and deadline is not None and x[2] in MON:
        dl = pd.Timestamp(deadline); y = dl.year + (1 if MON[x[2]] - dl.month < -6 else -1 if MON[x[2]] - dl.month > 6 else 0)
        gap = (dl.tz_localize(None) - pd.Timestamp(y, MON[x[2]], int(x[1]))).days
        return 0. if gap < 0 else (1. if st == "s" or gap >= 10 else .7)
    if st == "d": return min(1., chance / 100 + .25 * k)
    if st == "s": return 1. if k >= 1 else 0.
    return min(.8, .15 * k)              # injured, no return date given

def horizon(mod, rows, m, R, t, H, deadlines):
    """Points for each player in gameweeks t .. t+H-1. rows = player rows as known before t."""
    n = len(rows); pts = np.zeros((n, H)); mins = np.zeros((n, H)); br = np.zeros((n, len(PARTS) + 1)); rows = rows.reset_index(drop=True); rows["i"] = rows.index
    fit = rows.assign(chance=100.)       # what they'd play if available, used beyond the next gameweek
    for k in range(H):
        f = fixtures(m, R, t + k)
        if f.empty: continue
        d = (rows if k == 0 else fit).merge(f, on="team_code")
        if d.empty: continue
        xm, P, y = mod.predict(d)
        if k: av = np.array([availability(a, b, c, k, deadlines.get(t + k)) for a, b, c in zip(d.pre_status, rows.chance.values[d.i], d.pre_news)])
        else: av = np.where(d.pre_status.isin(["u", "n"]) | (d.chance == 0), 0., 1.)
        np.add.at(pts, (d.i.values, k), np.maximum(y, 0) * av); np.add.at(mins, (d.i.values, k), xm * av)
        if k == 0: np.add.at(br, d.i.values, np.column_stack([P, np.maximum(y, 0) - P.sum(1)]) * av[:, None])
    return pts, mins, br

def training(p, m, t):
    """Rows before t from single-fixture gameweeks, each with the fixture numbers known at the time."""
    out = []
    for u in range(4, t):
        if u not in _cache: _cache[u] = fixtures(m, ratings(m, u), u)
        f = _cache[u]; f = f[~f.team_code.duplicated(keep=False)]; out.append(p[(p.t == u) & p.minutes.notna()].merge(f, on="team_code"))
    return pd.concat(out)
_cache = {}
