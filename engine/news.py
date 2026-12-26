"""Injuries, doubts, suspensions and players close to a ban, from the public FPL API,
and headlines from the Premier League site's own news feed, which includes the clubs' articles."""
import datetime as dt, html, json, os, re, urllib.request
from common import ROOT, fpl, save

FEED = "https://api.premierleague.com/content/premierleague/TEXT/EN/?limit=100&offset="
SKIP = re.compile(r"\bwomen|\bladies\b|\bu-?(16|17|18|19|21|23)s?\b|under-?\s?(16|17|18|19|21|23)|academy|\bWN?SL\b|\bWNL\b|\bPL2\b|ticket|hospitality|gallery|\bpics\b|quiz|wallpaper|megastore", re.I)
TEAM = re.compile(r"injur|team news|fitness|\b(un)?fit\b|press conference|in training|to training|ruled out|out for|side-?lined|suspen|\bban(ned)?\b|available|availability|unavailable|doubt|concern|recover|surgery|set-?back|absen[ct]|miss(es)? out|to miss|will miss|in line for|to feature|feature against|\brest(ed)?\b|bench|(will|ready to|to|can) (start|play|return)\b|\bstarts?\b|starting|line-?ups?\b|(names?|makes?) (an? )?(un|\w+ )?changed?s?|\bchanges? (to|for|at|as)\b|latest (on|from)|update on|\breturns?\b|\bback (for|in)\b|\bknock\b", re.I)
SAID = re.compile(r"^[A-Z][^\d:|]{2,28}: ['‘\"A-Z]")                 # "Pochettino: Rashford is ready to start"
NOISE = re.compile(r"^live\b|live (blog|audio|match)|commentary|^listen|how to (watch|follow)|player of the match|podcast|programme|goers|matchday (guide|messages)|christmas|tradition|captain for|price change|transfer (radar|cent|window|news|talk)|contract|\b\d+ ?[-–] ?\d+\b|\w \d+,? \w[\w ]+ \d\b", re.I)
TALK = re.compile(r"press conference|pre-match|spoke to the media|told reporters|injury (update|news)|team news", re.I)

def team_news(title, text):
    """Does a headline look like injuries, line-ups or something a manager said?"""
    return bool((TEAM.search(title) or SAID.search(title) or TALK.search(text)) and not NOISE.search(title))

def headlines(codes, known=(), days=5, pages=8):
    """New articles since the last sync, added to the ones already known. Only the title, club, time and link
    are kept. The feed sometimes refuses a request: then this stops, and the known headlines stay up."""
    now = dt.datetime.now(dt.timezone.utc); since = (now - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"); cut = (now - dt.timedelta(days=days)).timestamp() * 1000
    have = {x["i"]: x for x in known if "i" in x and x["d"] >= since}; old, at, ok = set(have), 0, True
    for _ in range(pages):
        try:
            r = urllib.request.Request(FEED + str(at), headers={"User-Agent": "Mozilla/5.0 (ustaz-fpl-planner)"})
            rows = json.load(urllib.request.urlopen(r, timeout=30)).get("content") or []
        except Exception as e: ok = at > 0; print("headlines stopped at", at, repr(e)[:120]); break
        at += len(rows)
        for a in rows:
            title, when, labels = a.get("title") or "", a.get("date") or "", [x.get("label") or "" for x in a.get("tags") or []]
            text = " ".join([title, a.get("hotlinkUrl") or "", (a.get("description") or "")[:250]])
            if not title or when < since or SKIP.search(text): continue
            m = [codes.get(x[8:]) for x in labels if x.startswith("OptaID_t")]
            if m and not any(m): continue             # a club from another division
            clubs = sorted({c for c in m if c}); link = a.get("hotlinkUrl") or ""
            have[a["id"]] = dict(i=a["id"], c=clubs[0] if len(clubs) == 1 else "", h=re.sub(r"\s+", " ", html.unescape(title)).strip(), d=when, k=int(team_news(title, text)),
                u=link if link.startswith("https://") else f"https://www.premierleague.com/en/news/{a['id']}")
        # newest first by publishing time (an old article can be published again), so stop at old ground
        if len(rows) < 100 or (rows[-1].get("publishFrom") or 0) < cut or (old and sum(a["id"] in old for a in rows) > 20): break
    return sorted(have.values(), key=lambda x: x["d"], reverse=True), ok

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
    path = os.path.join(ROOT, "data", "news.json"); last = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    b = fpl("bootstrap-static/"); n = build(b, fpl("fixtures/"))
    n["feed"], ok = headlines({str(t["code"]): t["short_name"] for t in b["teams"]}, last.get("feed") or [])
    n["feedAt"] = n["updated"] if ok else last.get("feedAt")
    save("news.json", n); print("headlines:", len(n["feed"]), "| news:", len(n["out"]), "flagged,", len(n["risk"]), "one booking from a ban")
if __name__ == "__main__": main()
