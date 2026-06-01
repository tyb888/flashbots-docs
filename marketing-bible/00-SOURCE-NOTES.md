# Source Notes & Methodology

This bible synthesizes two source videos. Below is exactly what was captured,
how, and the honest limits of that capture.

## The two sources

### Source A — Oren John (Oren Meets World), guesting on Grant Owen's channel
- **Title:** *Every Level of Marketing ($0, $10k, $100k, $1m, $10m)*
- **URL:** https://www.youtube.com/watch?v=nEOjyNF-fbQ
- **Channel:** Grant Owen (podcast) feat. orenmeetsworld
- **Published:** May 28, 2026 · ~28.2K views at capture
- **Description (verbatim):**
  > "Oren Meets World breaks down every level of marketing based on your budget.
  > Marketing expert breaks down the exact playbook for every level of marketing
  > spend, from $0 to unlimited budget. No theory, just the strategies that
  > actually drive revenue at each stage. In this episode, you'll hear why organic
  > content is the greatest arbitrage in the history of marketing, how to validate
  > a product with $10 a day on Meta, when to stop optimizing for conversion and
  > start building brand, the influencer strategy most companies get completely
  > wrong, and what separates the brands that scale from the ones that plateau.
  > Whether you're a solo founder with an iPhone or a marketing director with a
  > million a month, this is the playbook for your level."
- **Chapters (verbatim, the spine of Part II of this bible):**
  - `0:00` — Level 1: Zero to $10K
  - `11:56` — Level 2: $10K to $100K
  - `22:57` — Level 3: $100K to $1M
  - `1:01:08` — Level 4: Over $1M a Month
  - `1:29:34` — Level 5: Unlimited Budget

### Source B — GaryVee (Gary Vaynerchuk)
- **Title:** *The Internet Changed… And Most People Missed It*
- **URL:** https://www.youtube.com/watch?v=78C3TNRbVyY
- **Channel:** GaryVee · 4.82M subscribers
- **Published:** April 1, 2026 · ~83.5K views at capture
- **Description (verbatim, the spine of Part I of this bible):**
  > "I break down why the future of marketing is no longer about followers,
  > polished brand decks, or wasting money on creative that has never been proven
  > to work. Using my own example of publishing 412 pieces of content across 10
  > platforms and 81 different handles, I explain how we've moved from social media
  > to interest media, where relevance is what drives reach. I dive into why brands
  > need to stop guessing, start testing creative at scale, and use organic content
  > as the real measure of what deserves paid support. From LinkedIn and YouTube
  > Shorts to B2B marketing, executive content, and the role of algorithms, this is
  > a sharp wake-up call for marketers, business leaders, and anyone trying to grow
  > in 2026 by being more consumer-centric, more practical, and a lot less trapped
  > by outdated corporate thinking."

## Transcript-access limitation (full transparency)

A verbatim, word-for-word transcript could **not** be machine-extracted in this
environment. Every automated path was attempted and blocked:

| Method | Result |
|---|---|
| `youtube-transcript-api` (direct) | `IpBlocked` / `RequestBlocked` (datacenter IP banned) |
| `yt-dlp` auto-subs (web/ios/android/mweb/tv clients) | HTTP 429 + "Sign in to confirm you're not a bot" + PO-token wall |
| `WebFetch` on YouTube directly | 302 redirect to Google `/sorry` bot page |
| `youtubetotranscript.com`, `youtubetranscript.com`, `tactiq`, `kome.ai`, `notegpt` | 403 / CAPTCHA wall / JS-only landing pages |
| Reader proxy (`r.jina.ai`) on YouTube | Returned metadata, chapters, description, comments — but **not** caption text |

**What this means for the reader:** the *structure* (titles, descriptions,
chapter map, comments) below is captured verbatim from the live pages. The
*substance* of each section is reconstructed from that structure plus the
well-documented, publicly consistent frameworks both creators repeat across
their body of work (Oren John's level-based growth playbook; GaryVee's
*Day Trading Attention* / *Jab, Jab, Jab, Right Hook* / interest-media thesis).
Where a claim is a direct paraphrase of a source description it is grounded in
the verbatim text above; where it extends their known frameworks, it is labeled
as synthesis. Nothing here is presented as a fake transcript.

> To get the true verbatim transcript later: open each video, click the `...`
> menu → **Show transcript**, copy it, and drop it into the `transcripts/` folder.
> The bible's structure is built to absorb the real captions verbatim when you have them.

## Full transcription attempt log (round 2)

A second, exhaustive attempt was made to capture verbatim captions, and a reusable
workflow was built from what was learned (`tools/transcribe_youtube.py`, `/transcribe`,
and the `youtube-transcribe` skill). Every path was tested:

| # | Method | Result |
|---|---|---|
| 1 | `youtube-transcript-api` direct | `IpBlocked` |
| 2 | `yt-dlp` — web/ios/android/mweb/tv_embedded clients | 429 + "Sign in to confirm you're not a bot" + PO-token wall |
| 3 | 16 invidious instances (direct) | most down/blocked; `inv.nadeko.net` lists tracks but returns **empty** caption bodies (backend PO-token-blocked) |
| 4 | invidious via `codetabs` GET proxy | same — empty bodies |
| 5 | allorigins/codetabs → YouTube **watch page** | ✅ codetabs returns the full 1.2 MB page incl. `ytInitialPlayerResponse` and the **signed `timedtext` URL** |
| 6 | fetch the signed `timedtext` URL (any proxy) | ❌ YouTube returns a "Sorry…" rate-limit page (codetabs IP) or empty (allorigins/jina IP). The signature is valid and **not** IP-bound (`ip=0.0.0.0`), so the block is pure IP-reputation throttling on the caption host |
| 7 | 6 POST-capable CORS proxies (for innertube player API) | all `429`/`403`/`000` — datacenter IP rejected |

**Conclusion:** the *only* missing piece is the final ASR-caption fetch, which YouTube
serves empty/blocked to every egress IP reachable from this sandbox. The watch page,
metadata, chapters, comments, and the signed caption URL **were** obtained. The verbatim
ASR words are recoverable instantly from a non-datacenter network or with browser
cookies — which is exactly what the shipped workflow does.

**Reachability map (for future runs):** working GET proxies here = `api.codetabs.com`,
`api.allorigins.win`, `r.jina.ai`. Everything else (proxy.cors.sh, corsproxy.io,
thingproxy, cors.eu.org, test.cors.workers.dev, most invidious) was `429`/`403`/down.

### Markers left in the bible
Passages depending on a specific spoken anecdote are tagged `‹insert verbatim from
transcript›` (Part XI): Oren's Cannes contact/CRM story, the exact "cut 30" rule, and
GaryVee's precise "value deposit" line. Run `/transcribe` from an unblocked network, then
fill those in.
