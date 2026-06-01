# 📕 The Marketing Bible

A multi-level marketing operating system synthesized from two source videos:

- **Oren John (Oren Meets World)** — *Every Level of Marketing ($0, $10k, $100k, $1m, $10m)*
  → the **budget ladder** (what to do at each level of spend).
- **GaryVee** — *The Internet Changed… And Most People Missed It*
  → the **new physics** (interest media; organic as the truth-test for paid).

## What's here

| File | What it is |
|---|---|
| [`THE-MARKETING-BIBLE.md`](./THE-MARKETING-BIBLE.md) | The full document — organic, strategy, experiential, world-building & brand, wired as flows across all 5 levels, **plus** Part XI (advanced gems: value deposits, "cut 30", the Relationship/Attention CRM, GaryVee's experiential doctrine, repurposing/import flows) and Part XII (the Claude Code pipeline). |
| [`00-SOURCE-NOTES.md`](./00-SOURCE-NOTES.md) | Verbatim captures (titles, descriptions, chapters, comments) + the full transcription attempt log and methodology. |
| [`tools/transcribe_youtube.py`](./tools/transcribe_youtube.py) | Robust multi-strategy YouTube transcript fetcher (yt-dlp + 4 fallbacks). |
| [`tools/README.md`](./tools/README.md) | How to run the fetcher; cookies guide; fallback chain. |
| [`transcripts/`](./transcripts/) | Where `<id>.txt`/`.vtt`/`.json` land (the verbatim source of truth). |

### Claude Code integration (operate from here)
- **`/transcribe <url|id>`** — slash command (`.claude/commands/transcribe.md`).
- **`youtube-transcribe`** — auto-triggering skill (`.claude/skills/youtube-transcribe/`).
- See **Part XII** of the bible for the full transcription → bible pipeline and
  future-operation playbook.

> The verbatim ASR transcript could not be pulled **in this sandbox** (YouTube hard-blocks
> the egress IP and gates captions behind PO-tokens — full log in `00-SOURCE-NOTES.md`).
> The shipped workflow produces it instantly from a normal network or with browser
> cookies, after which the `‹insert verbatim from transcript›` markers in Part XI fill in.

## The bible in 5 lines

1. **Relevance, not followers, drives reach.** (interest media)
2. **Play your level** — disciplines accumulate, never replace. (the ladder)
3. **Organic is the truth** — run it as a lab at every level. (the engine)
4. **Only fund what's already proven** — paid is a megaphone. (the hinge)
5. **Spend the winnings on brand, world, and experience** — that's the moat.

## The system at a glance

```
INTEREST MEDIA (relevance = reach)
        │
        ▼
ORGANIC ENGINE  ──proven creative──►  PAID (megaphone, $10/day → scale)
(test lab,                  │
 every level)               └──proven hooks/codes──►  BRAND & WORLD
        ▲                                                   │
        │                                                   ▼
        └──── EXPERIENTIAL  ◄────────────────►  CREATORS (portfolio + whitelisting)
              (events = content factories)

Gating by spend:  L1 organic · L2 +$10/day · L3 +brand · L4 +creators · L5 +worlds/IP
```

> ℹ️ **On transcripts:** verbatim captions could not be machine-extracted here (YouTube
> IP-blocks this datacenter; transcript services require JS/login). Structure was captured
> live; substance is synthesized from that structure plus the creators' documented public
> frameworks. To add real verbatim transcripts later, open each video → `...` →
> *Show transcript* and drop the text into a `transcripts/` folder — the bible is built to
> absorb them. Full details in `00-SOURCE-NOTES.md`.
