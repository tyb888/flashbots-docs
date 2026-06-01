#!/usr/bin/env python3
"""
transcribe_youtube.py — robust, multi-strategy YouTube transcript fetcher.

Built for Claude Code "on the web" / sandboxed environments where YouTube
IP-blocks datacenter ranges. It walks a fallback chain (cheapest/most-reliable
first) and writes the transcript + metadata to disk.

USAGE
    python3 transcribe_youtube.py VIDEO_URL_OR_ID [VIDEO_URL_OR_ID ...] \
        [--out DIR] [--lang en] [--cookies cookies.txt] [--quiet]

OUTPUT (per video, in --out, default ./transcripts)
    <id>.txt    plain transcript text (one paragraph)
    <id>.vtt    timestamped WebVTT (when available)
    <id>.json   { id, title, source_strategy, lang, char_count, url }

STRATEGY CHAIN (stops at first success)
    1. youtube-transcript-api            (direct; best when IP not blocked)
    2. yt-dlp auto/manual subs           (uses --cookies if given; most robust)
    3. invidious instances               (server-side proxy; multi-instance)
    4. watch-page -> signed timedtext     (via GET CORS proxies: codetabs/allorigins)
    5. MANUAL fallback                    (prints exact copy-paste instructions)

WHY THE CHAIN: YouTube now gates auto-captions behind PO-tokens + IP reputation.
No single method is reliable everywhere, so we try many. In a normal (non-
datacenter) network, strategies 1-2 succeed instantly. With cookies exported
from a logged-in browser, yt-dlp succeeds almost everywhere.

This file has NO hard dependency: it uses what's installed and skips the rest.
    pip install youtube-transcript-api yt-dlp    # recommended
"""
from __future__ import annotations
import argparse, json, os, re, ssl, sys, time, urllib.parse, urllib.request, html as _html, subprocess, shutil

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
CTX = ssl.create_default_context()
INVIDIOUS = [
    "inv.nadeko.net", "yewtu.be", "invidious.privacyredirect.com",
    "iv.ggtyler.dev", "invidious.protokolla.fi", "invidious.f5.si",
    "invidious.fdn.fr", "invidious.einfachzocken.eu", "yt.artemislena.eu",
]
# GET-only CORS proxies that tolerate datacenter IPs (probe-verified).
def _codetabs(u): return "https://api.codetabs.com/v1/proxy/?quest=" + urllib.parse.quote(u, safe="")
def _allorigins(u): return "https://api.allorigins.win/raw?url=" + urllib.parse.quote(u, safe="")
PROXIES = [_codetabs, _allorigins]


def log(msg, quiet=False):
    if not quiet:
        print(msg, file=sys.stderr)


def video_id(s: str) -> str:
    s = s.strip()
    m = re.search(r"(?:v=|/shorts/|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})", s)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    raise ValueError(f"Could not parse a video id from: {s!r}")


def _get(url, timeout=70, headers=None):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    return urllib.request.urlopen(req, timeout=timeout, context=CTX).read().decode("utf-8", "replace")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _vtt_to_text(vtt: str) -> str:
    lines = []
    for ln in vtt.splitlines():
        ln = ln.strip()
        if not ln or ln == "WEBVTT" or "-->" in ln or ln.isdigit():
            continue
        if ln.startswith(("Kind:", "Language:", "NOTE")):
            continue
        ln = re.sub(r"<[^>]+>", "", ln)
        lines.append(ln)
    # de-dup consecutive identical lines (YT rolling captions)
    out = []
    for ln in lines:
        if not out or out[-1] != ln:
            out.append(ln)
    return _clean(" ".join(out))


# ---------- Strategy 1: youtube-transcript-api ----------
def s1_transcript_api(vid, lang, **_):
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return None
    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(vid, languages=[lang, "en"])
        text = _clean(" ".join(snip.text for snip in fetched))
        return {"text": text, "vtt": None, "strategy": "youtube-transcript-api", "lang": lang} if len(text) > 200 else None
    except Exception as e:
        log(f"  [1] transcript-api: {type(e).__name__}", _.get("quiet"))
        return None


# ---------- Strategy 2: yt-dlp ----------
def s2_ytdlp(vid, lang, cookies=None, out=".", quiet=False, **_):
    if not shutil.which("yt-dlp"):
        return None
    url = f"https://www.youtube.com/watch?v={vid}"
    base = os.path.join(out, f".ytdlp_{vid}")
    cmd = ["yt-dlp", "--skip-download", "--write-auto-sub", "--write-sub",
           "--sub-lang", f"{lang}.*,en.*", "--sub-format", "vtt",
           "--no-check-certificate", "-o", base + ".%(ext)s", url]
    if cookies:
        cmd[1:1] = ["--cookies", cookies]
    try:
        subprocess.run(cmd, capture_output=True, timeout=180)
    except Exception as e:
        log(f"  [2] yt-dlp run: {type(e).__name__}", quiet)
        return None
    for f in sorted(os.listdir(out)):
        if f.startswith(f".ytdlp_{vid}") and f.endswith(".vtt"):
            p = os.path.join(out, f)
            vtt = open(p, encoding="utf-8", errors="replace").read()
            os.remove(p)
            text = _vtt_to_text(vtt)
            if len(text) > 200:
                return {"text": text, "vtt": vtt, "strategy": "yt-dlp", "lang": lang}
    return None


# ---------- Strategy 3: invidious ----------
def s3_invidious(vid, lang, quiet=False, **_):
    for inst in INVIDIOUS:
        try:
            lst = json.loads(_get(f"https://{inst}/api/v1/captions/{vid}", 30))
            caps = lst.get("captions", [])
            if not caps:
                continue
            cap = next((c for c in caps if c["languageCode"].startswith(lang)), caps[0])
            body = _get(f"https://{inst}{cap['url']}", 70)
            if len(body) > 1500 and "-->" in body:
                return {"text": _vtt_to_text(body), "vtt": body, "strategy": f"invidious:{inst}", "lang": cap["languageCode"]}
        except Exception as e:
            log(f"  [3] invidious {inst}: {type(e).__name__}", quiet)
        time.sleep(0.5)
    return None


# ---------- Strategy 4: watch-page -> signed timedtext via CORS proxies ----------
def _parse_timedtext(body):
    body = body.strip()
    if body.startswith("{"):
        try:
            data = json.loads(body)
            segs = ["".join(r.get("utf8", "") for r in ev.get("segs", []))
                    for ev in data.get("events", []) if ev.get("segs")]
            return _clean(" ".join(segs))
        except Exception:
            return ""
    texts = re.findall(r"<text[^>]*>(.*?)</text>", body, re.S)
    return _clean(" ".join(_html.unescape(re.sub("<[^>]+>", "", t)) for t in texts))


def s4_watchpage_proxy(vid, lang, quiet=False, **_):
    for proxy in PROXIES:
        try:
            html = _get(proxy(f"https://www.youtube.com/watch?v={vid}&bpctr=9999999999&hl=en"), 70)
        except Exception as e:
            log(f"  [4] page via proxy: {type(e).__name__}", quiet)
            continue
        m = re.search(r'"captionTracks":(\[.*?\])', html)
        if not m:
            continue
        try:
            tracks = json.loads(m.group(1).replace("\\u0026", "&").replace("\\/", "/"))
        except Exception:
            continue
        tr = next((t for t in tracks if t.get("languageCode", "").startswith(lang)), tracks[0])
        base = tr["baseUrl"]
        # the signed url is NOT ip-bound (ip=0.0.0.0); fetch via every proxy until one IP isn't throttled
        for p2 in PROXIES:
            for fmt in ("&fmt=json3", ""):
                try:
                    body = _get(p2(base + fmt), 70)
                except Exception:
                    continue
                if "Sorry" in body[:120] or len(body) < 300:
                    continue
                text = _parse_timedtext(body)
                if len(text) > 200:
                    return {"text": text, "vtt": None, "strategy": "watchpage+timedtext", "lang": tr.get("languageCode", lang)}
                time.sleep(0.5)
    return None


def fetch_title(vid):
    for proxy in (PROXIES[0],):
        try:
            html = _get(proxy(f"https://www.youtube.com/watch?v={vid}&hl=en"), 60)
            m = re.search(r'<meta name="title" content="([^"]+)"', html) or re.search(r"<title>([^<]+)</title>", html)
            if m:
                return _html.unescape(m.group(1)).replace(" - YouTube", "")
        except Exception:
            pass
    return None


STRATEGIES = [s1_transcript_api, s2_ytdlp, s3_invidious, s4_watchpage_proxy]


def transcribe(vid, lang="en", cookies=None, out=".", quiet=False):
    for fn in STRATEGIES:
        log(f"  -> {fn.__name__}", quiet)
        res = fn(vid, lang, cookies=cookies, out=out, quiet=quiet)
        if res and len(res["text"]) > 200:
            res["id"] = vid
            res["url"] = f"https://www.youtube.com/watch?v={vid}"
            res["char_count"] = len(res["text"])
            return res
    return None


MANUAL_HELP = """\
ALL AUTOMATED STRATEGIES FAILED for {vid} (YouTube is hard-blocking this network's IPs
and gating ASR captions behind PO-tokens). Two reliable ways forward:

  A) Re-run WITH browser cookies (works almost everywhere):
       yt-dlp --cookies-from-browser chrome --write-auto-sub --skip-download \\
              "https://www.youtube.com/watch?v={vid}"
     or export cookies.txt and:  python3 {prog} {vid} --cookies cookies.txt

  B) Manual paste (30 seconds, 100% reliable):
       1. Open https://www.youtube.com/watch?v={vid}
       2. Click  ...  (under the video)  ->  "Show transcript"
       3. Toggle off timestamps, select all, copy
       4. Save to:  {out}/{vid}.txt
     The marketing-bible build will pick it up automatically.
"""


def main():
    ap = argparse.ArgumentParser(description="Robust multi-strategy YouTube transcript fetcher.")
    ap.add_argument("videos", nargs="+", help="YouTube URL(s) or 11-char id(s)")
    ap.add_argument("--out", default="transcripts", help="output dir (default: transcripts)")
    ap.add_argument("--lang", default="en", help="preferred language code (default: en)")
    ap.add_argument("--cookies", help="path to cookies.txt (Netscape format)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    failures = []
    for v in a.videos:
        vid = video_id(v)
        log(f"\n=== {vid} ===", a.quiet)
        # If a manual paste already exists, honor it.
        txt_path = os.path.join(a.out, f"{vid}.txt")
        if os.path.exists(txt_path) and os.path.getsize(txt_path) > 200 and "MANUAL" not in open(txt_path).read(40):
            log("  found existing transcript on disk; skipping fetch.", a.quiet)
            continue
        res = transcribe(vid, a.lang, a.cookies, a.out, a.quiet)
        if not res:
            failures.append(vid)
            print(MANUAL_HELP.format(vid=vid, out=a.out, prog=os.path.basename(__file__)))
            continue
        title = res.get("title") or fetch_title(vid) or ""
        open(txt_path, "w", encoding="utf-8").write(res["text"])
        if res.get("vtt"):
            open(os.path.join(a.out, f"{vid}.vtt"), "w", encoding="utf-8").write(res["vtt"])
        json.dump({"id": vid, "title": title, "source_strategy": res["strategy"],
                   "lang": res["lang"], "char_count": res["char_count"], "url": res["url"]},
                  open(os.path.join(a.out, f"{vid}.json"), "w"), indent=2)
        log(f"  OK  {res['char_count']} chars via {res['strategy']}  -> {txt_path}", a.quiet)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
