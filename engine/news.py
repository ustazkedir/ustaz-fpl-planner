"""Injuries, doubts, suspensions and players close to a ban, from the public FPL API,
and headlines from the Premier League site's own news feed, which includes the clubs' articles."""
import datetime as dt, html, json, re, urllib.request
from common import fpl, save

FEED = "https://api.premierleague.com/content/premierleague/TEXT/EN/?limit=100&offset="
SKIP = re.compile(r"\bwomen|\bladies\b|\bu-?(16|17|18|19|21|23)s?\b|under-?\s?(16|17|18|19|21|23)|academy|\bWN?SL\b|\bWNL\b|\bPL2\b|ticket|hospitality|gallery|\bpics\b|quiz|wallpaper|megastore", re.I)
TEAM = re.compile(r"injur|team news|fitness|\b(un)?fit\b|press conference|pre-?match|in training|to training|ruled out|sidelined|suspen|\bban(ned)?\b|available|availability|unavailable|doubt|ready to (start|play|return)|recover|surgery|set-?back|absen|squad update|line-?up|starting XI|^[A-Z][\w'’ -]{2,24}: ", re.I)
TALK = re.compile(r"press conference|pre-match|spoke to the media|told reporters|injury (update|news)|team news", re.I)

def headlines(codes, days=5, pages=12):
    """Title, club, time and link of each article. The article itself stays on the club's site."""
    out, seen, since = [], set(), (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for n in range(0, pages * 100, 100):
        r = urllib.request.Request(FEED + str(n), headers={"User-Agent": "Mozilla/5.0 (ustaz-fpl-planner)"})
        rows = json.load(urllib.request.urlopen(r, timeout=30)).get("content", []); new = 0
        for a in rows:
            if a["id"] in seen: continue
            seen.add(a["id"]); new += 1
            text = " ".join([a["title"], a.get("hotlinkUrl") or "", (a.get("description") or "")[:250]])
            if a["date"] < since or SKIP.search(text): continue
            m = [codes.get(x["label"][8:]) for x in a.get("tags") or [] if x["label"].startswith("OptaID_t")]; clubs = sorted({c for c in m if c})
            link = a.get("hotlinkUrl") or ""
            out.append(dict(c=clubs[0] if len(clubs) == 1 else "", h=re.sub(r"\s+", " ", html.unescape(a["title"])).strip(), d=a["date"], k=int(bool(TEAM.search(a["title"]) or TALK.search(text)) and not a["title"].startswith("LIVE")),
                u=link if link.startswith("https://") else f"https://www.premierleague.com/en/news/{a['id']}"))
        if not new or min(a["date"] for a in rows) < since: break
    return out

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
    b = fpl("bootstrap-static/"); n = build(b, fpl("fixtures/")); n["feed"] = []
    try: n["feed"] = headlines({str(t["code"]): t["short_name"] for t in b["teams"]})
    except Exception as e: print("headlines FAILED:", repr(e)[:200])
    save("news.json", n); print("headlines:", len(n["feed"])); print("news:", len(n["out"]), "flagged,", len(n["risk"]), "one booking from a ban")
if __name__ == "__main__": main()
