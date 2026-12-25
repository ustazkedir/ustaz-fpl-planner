"""Best 15 from scratch for a budget: exact optimization of lineups and captains over h gameweeks."""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
NEED = (2, 5, 5, 3); LO = (1, 3, 2, 1); HI = (1, 5, 5, 3)

def best_squad(pl, h, budget, start=0):
    if start: pl = [dict(p, x=p["x"][start:]) for p in pl]
    keep = []
    for k, n in enumerate((14, 34, 34, 22)):
        g = [p for p in pl if p["p"] == k]; tot = lambda p: sum(p["x"][:h])
        a = sorted(g, key=lambda p: -tot(p))[:n]; b = sorted(g, key=lambda p: -tot(p) / p["c"])[:8]; c = sorted([p for p in g if tot(p) > 0], key=lambda p: (p["c"], -tot(p)))[:4]
        keep += list({p["id"]: p for p in a + b + c}.values())
    n = len(keep); X = np.array([p["x"][:h] for p in keep]); N = n * (1 + 2 * h); s = lambda w: n * (1 + w); cp = lambda w: n * (1 + h + w)
    c = np.zeros(N); rows = []
    c[:n] = -.1 * X.sum(1) + 1e-5 * np.array([p["c"] for p in keep])          # bench counts for 10%
    for w in range(h): c[s(w):s(w) + n] = -.9 * X[:, w]; c[cp(w):cp(w) + n] = -X[:, w]
    pos = np.array([p["p"] for p in keep]); add = lambda d, lo, hi: rows.append((d, lo, hi))
    add({i: p["c"] for i, p in enumerate(keep)}, 0, budget)
    for k in range(4): add({i: 1 for i in np.where(pos == k)[0]}, NEED[k], NEED[k])
    for t in {p["t"] for p in keep}: add({i: 1 for i, p in enumerate(keep) if p["t"] == t}, 0, 3)
    for w in range(h):
        add({s(w) + i: 1 for i in range(n)}, 11, 11); add({cp(w) + i: 1 for i in range(n)}, 1, 1)
        for k in range(4): add({s(w) + i: 1 for i in np.where(pos == k)[0]}, LO[k], HI[k])
        for i in range(n): add({s(w) + i: 1, i: -1}, -1, 0); add({cp(w) + i: 1, s(w) + i: -1}, -1, 0)
    A = lil_matrix((len(rows), N))
    for r, (d, _, _) in enumerate(rows):
        for j, v in d.items(): A[r, j] = v
    integ = np.zeros(N); integ[:n * (1 + h)] = 1
    z = milp(c, constraints=LinearConstraint(A.tocsr(), [r[1] for r in rows], [r[2] for r in rows]), bounds=Bounds(0, 1), integrality=integ, options=dict(time_limit=40, mip_rel_gap=.002))
    if z.x is None: raise RuntimeError(z.message)
    ids = [keep[i]["id"] for i in range(n) if z.x[i] > .5]; assert len(ids) == 15
    return ids
