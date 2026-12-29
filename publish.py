#!/usr/bin/env python3
"""Check the nine visions of a day and put them on the site.

  python3 publish.py --start               all that is needed before writing: date, style, what was used lately
  python3 publish.py draft.json --check    only check the draft
  python3 publish.py draft.json            check the draft and publish it for today
  python3 publish.py draft.json --push     the same, then wait for 7:48 in Seoul (nine minutes at most) and push
  python3 publish.py draft.json --replace  publish over visions already published today

A draft is a list of nine visions, in order:
  [{"en": {"title": "...", "stanzas": [["line", ...], ...]}, "ko": {...}, "ja": {...}}, ...]
All nine are new every day. The ninth joins the other eight and is the one the site opens with.
"""
import datetime as dt, json, pathlib, re, subprocess, sys, time

ROOT = pathlib.Path(__file__).parent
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


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)


def push(today, title):
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)
    left = (now.replace(hour=7, minute=48, second=0, microsecond=0) - now).total_seconds()
    if 0 < left <= 3600:
        time.sleep(min(left, 540))
    git("add", "visions.json", f"archive/{today}.json")
    git("-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-m", f"{today}: {title}")
    done = git("push", "origin", "HEAD:main")
    if done.returncode:
        git("-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "pull", "--rebase", "origin", "main")
        done = git("push", "origin", "HEAD:main")
    here = git("rev-parse", "HEAD").stdout.strip()
    there = git("ls-remote", "origin", "refs/heads/main").stdout.split("\t")[0]
    if done.returncode or here != there:
        sys.exit("NOT PUBLISHED, the push failed:\n" + done.stderr)
    print("Published: the site shows it within about five minutes.")


def main():
    args = sys.argv[1:]
    files = [a for a in args if not a.startswith("--")]
    today = str((dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date())
    data = json.loads((ROOT / "visions.json").read_text("utf-8"))
    done = all(v["date"] == today for v in data["visions"])
    if not files:
        print(json.dumps({"date": today, "already_published": done}))
        if "--start" in args and not done:
            print("\n" + (ROOT / "STYLE.md").read_text("utf-8"))
            print("# Used in the last two weeks (title: first line). Do not repeat.")
            for f in sorted((ROOT / "archive").glob("*.json"))[-14:]:
                vs = json.loads(f.read_text("utf-8"))["visions"]
                print(f.stem, " / ".join(f"{v['en']['title']}: {v['en']['stanzas'][0][0]}" for v in vs))
        return
    draft = json.loads(pathlib.Path(files[0]).read_text("utf-8"))
    if not isinstance(draft, list) or len(draft) != 9:
        sys.exit("Not published: the draft must be a list of nine visions.")
    bad = [f"eye {i}: {b}" for i, v in enumerate(draft, 1) for b in check(v)]
    if not bad:
        used = {}
        for f in sorted((ROOT / "archive").glob("*.json"))[-30:]:
            if f.stem != today:
                for v in json.loads(f.read_text("utf-8"))["visions"]:
                    for l in ("en", "ko", "ja"):
                        used[v[l]["title"]] = used[v[l]["stanzas"][0][0]] = f.stem
        for i, v in enumerate(draft, 1):
            for l in ("en", "ko", "ja"):
                for t in (v[l]["title"], v[l]["stanzas"][0][0]):
                    if t in used:
                        bad.append(f"eye {i}: {l}: already used ({used[t]}): {t}")
                    used[t] = f"eye {i}"
    if bad:
        sys.exit("Not published:\n- " + "\n- ".join(bad))
    if "--check" in args:
        print("The draft is fine. Nothing was published.")
        return
    if done and "--replace" not in args:
        sys.exit("Today's visions are already published. Use --replace to change them.")
    visions = [{"date": today, **{l: v[l] for l in ("en", "ko", "ja")}} for v in draft]
    write = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8")
    write(ROOT / "visions.json", {"latest": 8, "updated": today, "visions": visions})
    (ROOT / "archive").mkdir(exist_ok=True)
    write(ROOT / "archive" / f"{today}.json", {"date": today, "visions": visions})
    title = draft[8]["en"]["title"]
    print(f"Nine visions ready for {today}. The ninth: {title}")
    if "--push" in args:
        push(today, title)


main()
