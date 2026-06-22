---
name: youtube-transcribe
description: >
  Fetch verbatim transcripts/captions from YouTube videos into
  marketing-bible/transcripts/. Use when the user gives YouTube links/IDs and
  wants the spoken content (to summarize, quote, analyze, or feed the marketing
  bible). Handles datacenter IP-blocks via a multi-strategy fallback chain and a
  manual-paste path. TRIGGER on: "transcribe this video", "get the transcript",
  "what does this YouTube video say", or any task that needs a video's words.
allowed-tools: Bash, Read, Write, WebFetch
---

# YouTube Transcribe

## What this does
Runs `marketing-bible/tools/transcribe_youtube.py`, which tries, in order:
1. `youtube-transcript-api` (direct — instant when the network isn't blocked)
2. `yt-dlp` auto/manual subs (most robust; honors `--cookies`)
3. invidious instances (server-side proxy, multi-instance)
4. watch-page → signed `timedtext` via GET CORS proxies (codetabs/allorigins)
5. manual-paste fallback (prints exact instructions)

## How to run
```bash
pip install -q youtube-transcript-api yt-dlp 2>/dev/null || true
python3 marketing-bible/tools/transcribe_youtube.py <URL_OR_ID> [more...] \
        --out marketing-bible/transcripts [--cookies cookies.txt] [--lang en]
```
Outputs per video: `<id>.txt` (text), `<id>.vtt` (timestamps if available),
`<id>.json` (title/strategy/lang/char_count).

## Operating rules
- **Never fabricate a transcript.** If all strategies fail, surface the two real
  options the script prints (cookies re-run, or manual `...`→*Show transcript*
  paste to `marketing-bible/transcripts/<id>.txt`), then ask how to proceed.
- When only metadata is reachable, you may pull title/description/chapters via the
  `r.jina.ai/https://www.youtube.com/watch?v=<id>` reader, but **label** any
  resulting analysis as synthesis, not verbatim.
- An existing non-empty `<id>.txt` on disk is treated as the source of truth
  (so manual pastes win). Re-running won't overwrite it.

## Environment notes
This sandbox's egress IP is hard-blocked by YouTube and ASR captions are gated
behind PO-tokens, so strategies 1–4 may all fail here. They succeed normally on
a residential network or when cookies are supplied — the workflow is built for
"future operation" exactly so it just works in those environments.
