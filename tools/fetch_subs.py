"""Download English subtitles for one YouTube video into subs/<id>.vtt.

Prefers subtitles written by the uploader; falls back to YouTube's
automatic captions. Also updates subs/index.json, which the site reads.
"""
import glob, json, os, re, subprocess, sys, time

url = sys.argv[1].strip()
m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", url) or re.fullmatch(r"([\w-]{11})", url)
if not m:
    sys.exit("看不懂這個網址：" + url)
vid = m.group(1)
os.makedirs("subs", exist_ok=True)
tmp = "subs/_tmp"

def run(extra):
    for f in glob.glob(tmp + "*"):
        os.remove(f)
    cmd = ["yt-dlp", "--skip-download", "--sub-format", "vtt", "--sub-langs", "en.*,en",
           "-o", tmp + ".%(ext)s", "--print-to-file", "%(title)s", tmp + ".title",
           *extra, "https://www.youtube.com/watch?v=" + vid]
    subprocess.run(cmd, check=False)
    files = sorted(glob.glob(tmp + "*.vtt"), key=lambda f: (not f.endswith(".en.vtt"), len(f)))
    return files[0] if files else None

kind = "uploader"
f = run(["--write-subs"])
if not f:
    kind = "auto"
    f = run(["--write-auto-subs"])
if not f:
    sys.exit("這部影片找不到英文字幕（作者沒有提供，YouTube 也沒有自動字幕），或 YouTube 拒絕了下載。")

raw = open(f, encoding="utf-8").read()
title = vid
if os.path.exists(tmp + ".title"):
    title = open(tmp + ".title", encoding="utf-8").read().strip() or vid

def clean_auto(vtt):
    """Auto captions repeat each line as it scrolls. The lines carrying
    word timings (<00:00:01.000><c>) are the new words; keep only those."""
    cues, cur = [], None
    for line in vtt.replace("\r", "").split("\n"):
        if "-->" in line:
            start, end = [p.strip().split(" ")[0] for p in line.split("-->")]
            cur = {"start": start, "end": end, "lines": []}
            cues.append(cur)
        elif cur is not None and line.strip():
            cur["lines"].append(line)
    out, last = ["WEBVTT", ""], ""
    timed = any("<c>" in l for c in cues for l in c["lines"])
    for c in cues:
        lines = [l for l in c["lines"] if "<c>" in l] if timed else c["lines"]
        text = re.sub(r"\s+", " ", " ".join(re.sub(r"<[^>]+>", "", l) for l in lines)).strip()
        if not text or text == last:
            continue
        out += [f"{c['start']} --> {c['end']}", text, ""]
        last = text
    return "\n".join(out)

body = clean_auto(raw) if kind == "auto" else raw
open(f"subs/{vid}.vtt", "w", encoding="utf-8").write(body)
for x in glob.glob(tmp + "*"):
    os.remove(x)

idx_path = "subs/index.json"
idx = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else []
idx = [x for x in idx if x["id"] != vid]
idx.insert(0, {"id": vid, "title": title, "kind": kind, "at": int(time.time())})
json.dump(idx, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"OK {vid} ({kind}): {title}")
