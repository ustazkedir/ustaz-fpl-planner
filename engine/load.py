"""Reads the FPL Core Insights archive and, when reachable, overlays the live FPL feed."""
import glob, re, warnings
import numpy as np, pandas as pd
from common import SRC, SEASONS, fpl
warnings.filterwarnings("ignore")
POS = {"Goalkeeper": 0, "Defender": 1, "Midfielder": 2, "Forward": 3}
STATS = ["event_points","minutes","starts","goals_scored","assists","expected_goals","expected_assists",
         "defensive_contribution","saves","bonus","bps","yellow_cards","threat","creativity"]
SNAP = ["now_cost","status","chance_of_playing_next_round","news","penalties_order","ep_next"]

EXTRA = ["clean_sheets","goals_conceded","own_goals","penalties_missed","penalties_saved","red_cards"]   # shown on the page, not model inputs

def gwnum(f): return int(re.search(r"GW(\d+)", f)[1])

def matches():
    out = []
    for s, k in SEASONS:
        for f in glob.glob(f"{SRC}{s}/By Tournament/Premier League/GW*/fixtures.csv") + glob.glob(f"{SRC}{s}/By Tournament/Premier League/GW*/matches.csv"):
            d = pd.read_csv(f)
            if d.empty: continue
            d = d[["gameweek","kickoff_time","home_team","away_team","home_score","away_score","home_expected_goals_xg","away_expected_goals_xg","finished","match_id"]].copy()
            d["season"] = k; out.append(d)
    m = pd.concat(out)
    m.columns = ["gw","ko","h","a","hs","as_","hxg","axg","fin","mid","season"]
    m["fin"] = m.fin.astype(str).str.lower().eq("true")
    m = m.dropna(subset=["h","a"]).sort_values("fin").drop_duplicates(["season","mid"], keep="last")
    m[["h","a"]] = m[["h","a"]].astype(int)
    return m.reset_index(drop=True)

def load():
    m = matches(); P = []; T = []
    for s, k in SEASONS:
        pl = pd.read_csv(f"{SRC}{s}/players.csv")
        for f in glob.glob(f"{SRC}{s}/By Gameweek/GW*/player_gameweek_stats.csv"):
            d = pd.read_csv(f)
            if d.empty: continue
            d = d[["id"] + STATS + EXTRA + SNAP].merge(pl[["player_id","player_code","position"]], left_on="id", right_on="player_id")
            d["season"] = k; d["gw"] = gwnum(f); P.append(d)
        for f in glob.glob(f"{SRC}{s}/By Gameweek/GW*/players.csv"):
            d = pd.read_csv(f)
            if d.empty: continue
            d["season"] = k; d["gw"] = gwnum(f); T.append(d[["player_code","team_code","season","gw"]])
    p = pd.concat(P, ignore_index=True)
    T = pd.concat(T).drop_duplicates(["player_code","season","gw"])
    cur = SRC + SEASONS[-1][0] + "/"
    ev = pd.read_csv(cur + "gameweek_summaries.csv").drop_duplicates("id").sort_values("id")
    ev["finished"] = ev.finished.astype(str).str.lower().eq("true")
    ev["is_next"] = ev.is_next.astype(str).str.lower().eq("true")
    teams = pd.read_csv(cur + "teams.csv")[["code","id","name","short_name"]].drop_duplicates("code")
    pl = pd.read_csv(cur + "players.csv")
    ps = pd.read_csv(cur + "playerstats.csv"); ps = ps[ps.gw == ps.gw.max()]
    now = ps[["id","web_name","first_name","second_name","cost_change_start","selected_by_percent","form","total_points"] + SNAP].merge(
        pl[["player_id","player_code","team_code","position"]], left_on="id", right_on="player_id")
    cc = pd.to_numeric(now.cost_change_start).fillna(0); now["cost_change_start"] = (cc if (cc % 1 == 0).all() else cc * 10).round().astype(int)   # tenths of a million
    events = [dict(id=int(e.id), deadline=e.deadline_time, finished=bool(e.finished), next=bool(e.is_next)) for e in ev.itertuples()]
    # only gameweeks the archive itself marks as finished: a half-played week would look like zeros
    have = max([e["id"] for e in events if e["finished"]], default=0)
    avg = next((int(e.average_entry_score) for e in ev.itertuples() if e.id == have and e.average_entry_score == e.average_entry_score), None)
    p = p[(p.season == 0) | (p.gw <= have)]; live = False
    try:                                   # live prices, injuries, deadlines and fixture moves
        b = fpl("bootstrap-static/"); fx = fpl("fixtures/")
        el = pd.DataFrame(b["elements"]); tid = {t["id"]: t["code"] for t in b["teams"]}
        n2 = pd.DataFrame(dict(id=el.id, web_name=el.web_name, first_name=el.first_name, second_name=el.second_name,
             selected_by_percent=el.selected_by_percent.astype(float), form=el.form.astype(float), total_points=el.total_points,
             now_cost=el.now_cost / 10, cost_change_start=el.cost_change_start, status=el.status, chance_of_playing_next_round=pd.to_numeric(el.chance_of_playing_next_round),
             news=el.news, penalties_order=pd.to_numeric(el.penalties_order), ep_next=pd.to_numeric(el.ep_next), player_id=el.id, player_code=el.code,
             team_code=el.team_code, position=el.element_type.map({1:"Goalkeeper",2:"Defender",3:"Midfielder",4:"Forward"})))
        ev2 = [dict(id=e["id"], deadline=e["deadline_time"], finished=e["finished"], next=e["is_next"]) for e in b["events"]]
        f2 = pd.DataFrame([dict(gw=f["event"], ko=f["kickoff_time"], h=tid[f["team_h"]], a=tid[f["team_a"]]) for f in fx if not f["finished"] and f["event"]])
        now, events = n2.dropna(subset=["position"]), ev2
        m = pd.concat([m[m.fin | (m.season == 0)], f2.assign(season=1, fin=False, mid=[f"live{i}" for i in range(len(f2))])], ignore_index=True)
        live = True
    except Exception as e:
        print("Live FPL feed not used:", repr(e)[:200])
    nxt = next((e["id"] for e in events if e["next"]), None)
    if nxt is None: raise SystemExit("Season over: no next gameweek.")
    return dict(m=m, p=p, T=T, teams=teams, now=now, events=events, live=live, next=nxt, have=int(have), avg=avg)
