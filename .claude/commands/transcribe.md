---
description: Transcribe one or more YouTube videos into marketing-bible/transcripts/
argument-hint: <youtube-url-or-id> [more urls...]
allowed-tools: Bash(python3:*), Bash(pip:*), Bash(yt-dlp:*), Read, Write
---

You are running the YouTube transcription workflow.

Target video(s): **$ARGUMENTS**

Steps:

1. Ensure deps (quietly): `pip install -q youtube-transcript-api yt-dlp 2>/dev/null || true`
2. Run the robust multi-strategy fetcher:
   ```
   python3 marketing-bible/tools/transcribe_youtube.py $ARGUMENTS --out marketing-bible/transcripts
   ```
3. If it prints "ALL AUTOMATED STRATEGIES FAILED" for any video (common in
   sandboxed/datacenter networks because YouTube IP-blocks them and gates ASR
   captions behind PO-tokens), do NOT fabricate a transcript. Instead:
   - Tell the user it was blocked and show the two real options the script printed:
     **(A)** re-run with browser cookies — `yt-dlp --cookies-from-browser chrome ...`
     or `--cookies cookies.txt`; **(B)** the 30-second manual paste
     (`...` → *Show transcript* → save to `marketing-bible/transcripts/<id>.txt`).
   - Offer to proceed using video metadata (title/description/chapters) pulled via
     the `r.jina.ai` reader, clearly labeling synthesis vs. verbatim.
4. On success, report for each video: id, title, strategy used, and char count
   (read `marketing-bible/transcripts/<id>.json`). The transcript text is in
   `<id>.txt`; timestamped captions, when available, in `<id>.vtt`.

Keep it tight. The deliverable is transcripts on disk, not narration.
