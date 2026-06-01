# 🧠 llmvault — your conversations → an Obsidian "LLM Wiki" → a strategy engine

A zero-dependency toolkit (one Python file, stdlib only) that turns every
Claude / ChatGPT conversation you've ever had into a searchable Obsidian vault,
then layers **goals → roadmap → parallel-execution** on top so the vault becomes
something you *operate from*, not just read.

> **Honest scope note.** You told me "ultracode", "/goals", "obsidian vault",
> and "LLM wiki" belong to a *separate personal system* of yours. I can't see
> that machine from here, so I did **not** reverse-engineer or invent your
> existing tools. Instead I built a real, runnable reference implementation
> against the **actual on-disk formats** Claude uses (verified against a live
> `~/.claude` transcript). Where your system already has a "/goals" command or
> an "ultracode" runner, treat the pieces below as the adapter they plug into —
> the names are mapped explicitly in the table at the end.

---

## TL;DR — run it

```bash
cd tools/llm-vault
cp goals.example.json goals.json            # optional: the strategy layer

# Extract every Claude Code session on this machine + build the whole wiki
python3 llmvault.py all --vault ~/LLM-Wiki

# Or a single stage:
python3 llmvault.py extract --vault ~/LLM-Wiki --include-thinking
python3 llmvault.py wiki    --vault ~/LLM-Wiki
python3 llmvault.py goals   --vault ~/LLM-Wiki --goals goals.json
```

Open `~/LLM-Wiki` as an Obsidian vault. Start at **`LLM Wiki.md`**.

---

## The dynamics, in detail (the "workflows")

There are **five flows**. Each is a verb. The whole system is these five run in
a loop.

### ① Capture (passive, already happening)
You don't do anything here — your clients already write transcripts to disk:

| Source        | Where it lives                                   | Format                  |
|---------------|--------------------------------------------------|-------------------------|
| Claude Code   | `~/.claude/projects/<slug>/<session>.jsonl`      | one JSON object / line  |
| claude.ai     | data export → `conversations.json`               | array of conversations  |
| ChatGPT       | data export → `conversations.json`               | mapping-tree per convo  |

The Claude Code line schema (verified live): records are typed
`user | assistant | attachment | ai-title | queue-operation | summary`. Message
`content` is **either a string or a list of typed blocks** —
`text`, `thinking`, `tool_use`, `tool_result`. `parentUuid` links messages into
a tree; `aiTitle` records carry the auto-generated title; assistant messages
carry `model`. `llmvault` parses all of it.

### ② Extract & Normalize
`llmvault extract` reads a source and produces a uniform `Conversation` object
(session id, project, model, timestamps, ordered `Message`s with text/thinking/
tool-calls/tool-results). This is the **anti-corruption layer**: every source,
no matter how messy, becomes the same shape. Add a new source = add one function.

### ③ Materialize the Obsidian LLM Wiki
`llmvault notes` + `wiki` write plain Markdown:

- **One note per conversation** under `Conversations/<project>/` with YAML
  frontmatter (title, model, date, session id, tags, message count). Tool calls
  render as **collapsible Obsidian callouts** so notes stay readable; thinking is
  opt-in via `--include-thinking`.
- **Project MOCs** (`Projects/*.md`) — a Map-of-Content per workspace, with a
  Dataview table.
- **Tag pages** (`Tags/*.md`) — auto-tags like `model/claude-opus-4-8`,
  `project/...`, `source/claude-code`.
- **`LLM Wiki.md`** — the home index: strategy links, projects by size, recent.

Because it's all Markdown + wikilinks, the vault works in vanilla Obsidian.
Dataview just makes it prettier.

### ④ Strategize (`goals.json` — *this is "/goals"*)
`goals.json` is the only file you hand-edit. Each goal has `why`, `status`,
`horizon`, `metrics`, `match` (keywords that auto-link conversations to the goal),
and **`workstreams`** with a `parallel_group` and `depends_on`. From it,
`llmvault goals` generates:

- `Goals/*.md` + `Goals.md` — goal notes with linked conversations and checkbox metrics.
- **`Roadmap.md`** — a Mermaid **gantt** grouped by horizon (Now / Next / Later).
- **`Parallel Execution.md`** — a Mermaid **flowchart**: same `parallel_group`
  = runs concurrently; arrows = hard dependencies. Plus an explicit **wave plan**.
- **`Systems Map.md`** — the whole pipeline as a diagram (see SYSTEMS-MAP.md).

### ⑤ Execute in parallel (the "ultracode" run / "gains")
Read `Parallel Execution.md`. A **wave** = all workstreams whose dependencies are
done. Run them **concurrently** — one agent/worktree per workstream. In Claude
Code that's literally: spawn one subagent per workstream in the current wave.
Each agent's work creates **new conversations**, which ② re-extracts next run.

That closing edge is the point: **execution feeds capture**. It's a knowledge
flywheel — every wave makes the wiki richer, which sharpens the next set of goals.

---

## The strategic flow you "operate from"

```
weekly:   /goals review     → status of every goal, which are stalled, what's unlinked
          /goals plan       → next runnable wave (deps satisfied)
          spawn agents       → one per workstream in the wave  (parallel = the gain)
daily:    llmvault all       → re-extract + rebuild  (cron it)
ad-hoc:   /goals link        → tune match-keys so new convos attach to goals
```

Suggested cron (idempotent — safe to re-run):

```cron
0 7 * * *  cd ~/code/llm-vault && python3 llmvault.py all --vault ~/LLM-Wiki >> ~/.llmvault.log 2>&1
```

---

## Files in this folder

| File                        | What it is                                              |
|-----------------------------|---------------------------------------------------------|
| `llmvault.py`               | the whole toolkit (extract / notes / wiki / goals / all)|
| `goals.example.json`        | copy → `goals.json`, your strategy layer (git-ignored)  |
| `templates/goals.command.md`| drop into `.claude/commands/goals.md` to get **/goals** |
| `SYSTEMS-MAP.md`            | architecture + roadmap + parallel diagram (static)      |
| `.gitignore`                | keeps your personal `goals.json` / vault out of git     |

### Wiring up the real `/goals` slash command
Copy the template into any repo (or `~/.claude/commands/` for a global command):

```bash
mkdir -p .claude/commands
cp tools/llm-vault/templates/goals.command.md .claude/commands/goals.md
```

Then `/goals review`, `/goals plan`, `/goals link`, `/goals next` work in Claude Code.

---

## Mapping your vocabulary → this implementation

| Your term            | Concrete piece here                                                        |
|----------------------|----------------------------------------------------------------------------|
| **extract conversations** | `llmvault extract` (claude-code / claude-ai / chatgpt sources)         |
| **obsidian vault ecosystem** | the `--vault` output tree (Conversations / Projects / Tags / Goals) |
| **LLM wiki**         | `LLM Wiki.md` + project MOCs + tag pages                                    |
| **/goals**           | `goals.json` + `templates/goals.command.md`                                |
| **strategic flows**  | `Roadmap.md` + the weekly/daily flow above                                  |
| **systems map / roadmaps** | `Systems Map.md`, `Roadmap.md` (generated) + `SYSTEMS-MAP.md` (static) |
| **parallel execution / gains** | `Parallel Execution.md` waves → spawn one agent per workstream    |
| **ultracode**        | the `all` pipeline run (+ the parallel agent spawn in ⑤)                    |

If your real "ultracode" or "/goals" differ, tell me what they do and I'll make
this match them exactly instead of standing in for them.

## Tested
Verified end-to-end against a live `~/.claude/projects/*.jsonl` transcript on
Python 3.11: extract → notes (frontmatter, tool callouts) → MOCs/tags/index →
goals/roadmap/parallel/systems-map, all generated and well-formed.
