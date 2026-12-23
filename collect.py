import json, re, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30))
G = "https://news.google.com/rss/search?q=site:{}+when:1d&hl=en-IN&gl=IN&ceid=IN:en"
B = "https://feeds.bbci.co.uk/news/{}rss.xml"
FEEDS = [("Reuters", G.format("reuters.com")), ("AP", G.format("apnews.com")),
         ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml")] + [("BBC", B.format(p)) for p in
         ("world/", "world/asia/india/", "health/", "technology/", "science_and_environment/", "business/")]
SKIP = r"\b(sports?|football|cricket|tennis|golf|nba|nfl|olympics?|world cup|premier league|movie|film|celebrity|singer|actor|actress|box office|album|shares|stocks|earnings|ipo|merger)\b|/sport|/entertainment"
TOPICS = [("Jobs", r"jobs?|layoffs?|hiring|unemploy\w*|workers?|wages?"),
  ("Economy", r"econom\w*|inflation|gdp|tariffs?|trade|interest rates?|central bank|budget"),
  ("Health", r"health|disease|virus|vaccin\w*|hospital|cancer|medical|drug"),
  ("Technology", r"tech\w*|ai|artificial intelligence|cyber\w*|chips?|software|robot\w*"),
  ("Earth", r"climate|earthquake|flood\w*|storm|cyclone|wildfire|emissions|wildlife"),
  ("Science", r"scien\w*|space|nasa|isro|research\w*|study|physics"),
  ("Politics", r"elections?|parliament|minister|president|government|senate|court|vote"),
  ("Culture", r"culture|heritage|museum|festival|archaeolog\w*|unesco")]
REGIONS = [("India", r"india\w*|delhi|mumbai|chennai|modi"), ("Nepal", r"nepal\w*|kathmandu"),
  ("China", r"china|chinese|beijing"), ("US & Canada", r"u\.s\.|us|america\w*|trump|canad\w*|washington"),
  ("UK", r"uk|britain|british|london"), ("Europe", r"europe\w*|eu|france|french|german\w*|italy|spain|poland"),
  ("Russia & Ukraine", r"russia\w*|ukrain\w*|kremlin|kyiv"),
  ("Middle East", r"israel\w*|gaza|iran\w*|iraq|syria\w*|lebanon|yemen|saudi|qatar"),
  ("Asia", r"japan\w*|korea\w*|pakistan\w*|bangladesh\w*|sri lanka|myanmar|indonesia\w*|philippin\w*|asia\w*"),
  ("Africa", r"africa\w*|sudan|nigeria\w*|kenya\w*|egypt\w*|congo|ethiopia\w*"),
  ("Latin America", r"brazil\w*|mexic\w*|argentin\w*|venezuela\w*|colombia\w*|cuba\w*"),
  ("Oceania", r"australia\w*|new zealand|pacific")]

def match(rules, text, default):
    return next((n for n, p in rules if re.search(rf"(?<!\w)(?:{p})(?!\w)", text, re.I)), default)

def read(source, url):
    req = urllib.request.Request(url, headers={"User-Agent": "personal-news-reader/1.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
    for i in root.iter("item"):
        title, link = (i.findtext("title") or "").strip(), (i.findtext("link") or "").strip()
        desc = ""
        if "news.google.com" in url:
            title = re.sub(r" - [^-]+$", "", title)
        else:
            desc = html.unescape(re.sub(r"<[^>]+>", "", i.findtext("description") or "")).strip()[:220]
        when = i.findtext("pubDate")
        if not (title and link.startswith("https://") and when) or re.search(SKIP, title + " " + link, re.I):
            continue
        t = parsedate_to_datetime(when)
        text = title + " " + desc
        topic = match(TOPICS, text, "Global affairs")
        if "/business/" in url and topic not in ("Jobs", "Economy"):
            continue
        yield dict(headline=title, url=link, source=source, summary=desc, topic=topic,
                   region=match(REGIONS, text, "Global"), ts=int(t.timestamp() * 1000),
                   date=t.astimezone(IST).strftime("%Y-%m-%d"))

def words(s):
    return {w for w in re.findall(r"[a-z]{4,}", s["headline"].lower())}

def dedupe(items):
    kept = []
    for s in sorted(items, key=lambda s: (s["source"] == "BBC", -len(s["summary"]))):
        a = words(s)
        if not any(s["url"] == k["url"] or len(a & words(k)) >= 0.6 * max(1, min(len(a), len(words(k)))) for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda s: -s["ts"])

def main():
    try:
        old = json.load(open("news.json"))["stories"]
    except Exception:
        old = []
    new, count = [], {}
    for source, url in FEEDS:
        try:
            got = list(read(source, url))[:25]
        except Exception as e:
            print("FAILED", source, url, e)
            got = []
        new += got
        count[source] = count.get(source, 0) + len(got)
    print(count)
    cutoff = (datetime.now(IST) - timedelta(days=6)).strftime("%Y-%m-%d")
    stories = dedupe([s for s in new + old if s["date"] >= cutoff])
    json.dump(dict(updated=datetime.now(IST).strftime("%d %b, %I:%M %p"),
                   missing=[n for n, c in count.items() if not c], stories=stories), open("news.json", "w"))

if __name__ == "__main__":
    main()
