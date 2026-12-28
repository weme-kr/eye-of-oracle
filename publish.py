#!/usr/bin/env python3
"""Check a new vision and put it on its eye.

  python3 publish.py --today               which eye opens today (Korea time)
  python3 publish.py draft.json            check the draft and publish it for today
  python3 publish.py draft.json --replace  the same, over a vision already published today

A draft is {"en": {"title": "...", "stanzas": [["line", ...], ...]}, "ko": {...}, "ja": {...}}.
Nine days make a cycle: eyes 1 to 8 take one vision a day, and eye 9 joins those eight.
"""
import datetime as dt, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).parent
START = dt.date(2026, 12, 28)
LIMIT = {"en": 46, "ko": 27, "ja": 27}   # letters in a line
TITLE = {"en": 28, "ko": 16, "ja": 14}
SCRIPT = {"en": r"[A-Za-z]", "ko": r"[가-힣]", "ja": r"[ぁ-んァ-ヶ一-龯]"}


def check(draft):
    bad = []
    if set(draft) != {"en", "ko", "ja"}:
        return ["the draft needs exactly en, ko and ja"]
    for lang, v in draft.items():
        if set(v) != {"title", "stanzas"}:
            bad.append(f"{lang}: needs exactly title and stanzas"); continue
        lines = [l for st in v["stanzas"] for l in st]
        if len(v["stanzas"]) not in (2, 3) or not all(v["stanzas"]):
            bad.append(f"{lang}: two or three stanzas")
        if not 7 <= len(lines) <= 9:
            bad.append(f"{lang}: seven to nine lines, not {len(lines)}")
        if not 1 <= len(v["title"]) <= TITLE[lang]:
            bad.append(f"{lang}: title of at most {TITLE[lang]} letters")
        for l in lines + [v["title"]]:
            if l != l.strip() or not l:
                bad.append(f"{lang}: empty line or stray space: {l!r}")
            if len(l) > LIMIT[lang]:
                bad.append(f"{lang}: line longer than {LIMIT[lang]}: {l}")
            if re.search(r"[0-9０-９/<>&@#*_\[\]{}\\\n]|https?|www\.", l):
                bad.append(f"{lang}: digits, links and symbols are not allowed: {l}")
            if not re.search(SCRIPT[lang], l):
                bad.append(f"{lang}: not in this language: {l}")
        if lang == "en" and re.search(r"[^\x00-\x7f’‘“”—]", "".join(lines)):
            bad.append("en: unexpected letters")
    return bad


def main():
    args = sys.argv[1:]
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    n = (today - START).days
    if n < 0:
        sys.exit(f"The first cycle starts on {START}. Nothing to publish on {today}.")
    slot = n % 9
    data = json.loads((ROOT / "visions.json").read_text("utf-8"))
    done = data["visions"][slot]["date"] == str(today)
    if "--today" in args or not args:
        print(json.dumps({"date": str(today), "cycle": n // 9 + 1, "eye": slot + 1,
                          "joins_the_eight": slot == 8, "already_published": done}))
        return
    draft = json.loads(pathlib.Path(args[0]).read_text("utf-8"))
    bad = check(draft)
    old = {v[l]["title"] for v in data["visions"] for l in ("en", "ko", "ja") if v["date"] != str(today)}
    bad += [f"{l}: this title is already on another eye: {draft[l]['title']}" for l in draft if draft[l].get("title") in old]
    if bad:
        sys.exit("Not published:\n- " + "\n- ".join(bad))
    if done and "--replace" not in args:
        sys.exit("Today's vision is already published. Use --replace to change it.")
    vision = {"date": str(today), **{l: draft[l] for l in ("en", "ko", "ja")}}
    data["visions"][slot] = vision
    data["latest"], data["updated"] = slot, str(today)
    (ROOT / "visions.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    (ROOT / "archive").mkdir(exist_ok=True)
    (ROOT / "archive" / f"{today}.json").write_text(json.dumps({"eye": slot + 1, **vision}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"Eye {slot + 1} opened for {today}: {draft['en']['title']}")


main()
