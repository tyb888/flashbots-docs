# transcripts/

Verbatim transcripts live here, one set per video:

- `<id>.txt`  — plain transcript text (the source of truth)
- `<id>.vtt`  — timestamped captions (when a strategy returns them)
- `<id>.json` — `{ id, title, source_strategy, lang, char_count, url }`

## Get a transcript

```bash
python3 ../tools/transcribe_youtube.py <youtube-url-or-id> --out .
```
or from Claude Code: `/transcribe <youtube-url-or-id>`

## If automated fetch is blocked (this sandbox's case)

YouTube hard-blocks datacenter IPs and gates auto-captions behind PO-tokens, so
the automated chain can fail *here* (it works on residential networks / with
cookies). Two reliable fixes:

**A — cookies (works almost everywhere):**
```bash
yt-dlp --cookies-from-browser chrome --write-auto-sub --skip-download \
       "https://www.youtube.com/watch?v=<id>"
# or: python3 ../tools/transcribe_youtube.py <id> --cookies cookies.txt
```

**B — manual paste (30s, 100% reliable):**
1. Open the video on YouTube.
2. `...` (below the video) → **Show transcript**.
3. Toggle timestamps off, select all, copy.
4. Paste into `<id>.txt` here.

The bible is structured to absorb these verbatim transcripts as soon as they exist.

## Pending for this project
- `nEOjyNF-fbQ.txt` — Oren John, *Every Level of Marketing* — _awaiting verbatim (blocked here)_
- `78C3TNRbVyY.txt` — GaryVee, *The Internet Changed…* — _awaiting verbatim (blocked here)_
