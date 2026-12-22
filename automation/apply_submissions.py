#!/usr/bin/env python3
"""Apply gallery form emails (pledges and guest book signatures) to gallery.json.

Input on stdin: a JSON list of emails, each {"id": "<mail id>", "date": "<ISO time>", "body": "<plain text>"}.
Each email is counted once: its id is remembered in automation/state.json, and
emails older than state["since"] are ignored (so test messages are never counted).
"""
import html, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GALLERY = os.path.join(ROOT, "gallery.json")
STATE = os.path.join(ROOT, "automation", "state.json")
MAX_DOLLARS, MAX_HOURS, MAX_MSG = 500, 100, 300

LINK = re.compile(r"(https?://|www\.|\b[\w-]+\.(com|net|org|io|ru|xyz|info|biz|co|ly)\b)", re.I)
ENTRY = re.compile(r'\{\s*"name"\s*:\s*"(?:[^"\\]|\\.)*"\s*,\s*"date"\s*:\s*"(?:[^"\\]|\\.)*"\s*,\s*"message"\s*:\s*"(?:[^"\\]|\\.)*"\s*\}')

def clean(s, n):
    s = unicodedata.normalize("NFC", str(s))
    s = "".join(c for c in s if unicodedata.category(c)[0] != "C" or c == " ")
    return re.sub(r"\s+", " ", s).strip()[:n]

def number(pattern, text):
    m = re.search(pattern, text, re.I)
    if not m: return 0.0
    try: return max(0.0, float(m.group(1).replace(",", "")))
    except ValueError: return 0.0

def main():
    emails = json.load(sys.stdin)
    raw = open(GALLERY, encoding="utf-8").read()
    g = json.loads(raw)
    st = json.load(open(STATE, encoding="utf-8"))
    done = set(st.get("processed", []))
    since = st.get("since", "")
    t = g.setdefault("totals", {"pledges": 0, "donated": 0, "volunteerHours": 0})
    book = g.setdefault("guestbook", [])
    seen_book = {(e.get("name"), e.get("date"), e.get("message")) for e in book}
    added = {"pledges": 0, "dollars": 0.0, "hours": 0.0, "signatures": 0, "skipped": 0}
    for em in sorted(emails, key=lambda e: e.get("date", "")):
        mid, date = str(em.get("id", "")), str(em.get("date", ""))
        if not mid or mid in done or (since and date and date < since):
            added["skipped"] += 1; continue
        body = html.unescape(str(em.get("body", "")))
        is_pledge = re.search(r"pledge for", body, re.I) and re.search(r"(Donation pledge|Volunteer hours pledge)\s*:", body, re.I)
        if is_pledge:
            d = min(number(r"Donation pledge\s*:\s*\$?\s*([\d,]+(?:\.\d+)?)", body), MAX_DOLLARS)
            h = min(number(r"Volunteer hours pledge\s*:\s*([\d,]+(?:\.\d+)?)", body), MAX_HOURS)
            if d or h:
                t["pledges"] = int(t.get("pledges", 0)) + 1
                t["donated"] = round(float(t.get("donated", 0)) + d, 2)
                t["volunteerHours"] = round(float(t.get("volunteerHours", 0)) + h, 2)
                added["pledges"] += 1; added["dollars"] += d; added["hours"] += h
                m = re.search(r"Picture file\s*:\s*(art/[\w\-./]+\.(?:jpe?g|png|webp|gif))", body, re.I)
                if m:
                    for a in g.get("art", []):
                        if a.get("file") == m.group(1):
                            a["pledges"] = int(a.get("pledges", 0) or 0) + 1
        m = ENTRY.search(body)
        if m:
            try:
                e = json.loads(m.group(0))
                name = clean(e.get("name", ""), 60)
                msg = clean(e.get("message", ""), MAX_MSG)
                if LINK.search(msg): msg = ""
                if LINK.search(name): name = ""
                key = (name, clean(e.get("date", ""), 20), msg)
                if name and key not in seen_book:
                    book.append({"name": key[0], "date": key[1], "message": key[2]})
                    seen_book.add(key); added["signatures"] += 1
            except (ValueError, TypeError):
                pass
        done.add(mid)
    st["processed"] = sorted(done)
    text = json.dumps(g, ensure_ascii=False, indent=2) + "\n"
    if added["pledges"] or added["signatures"]:
        open(GALLERY, "w", encoding="utf-8").write(text)
    json.dump(st, open(STATE, "w", encoding="utf-8"), indent=2); open(STATE, "a").write("\n")
    print(json.dumps(added))

if __name__ == "__main__":
    main()
