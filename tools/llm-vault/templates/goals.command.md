---
description: Strategic goals layer — review goals, link conversations, plan parallel waves
argument-hint: "[review|plan|link|next]"
allowed-tools: Bash(python3 *), Read, Edit, Glob, Grep
---

# /goals — operate the strategy layer of your LLM Wiki

You are the operator of a personal "LLM Wiki" (an Obsidian vault built by
`tools/llm-vault/llmvault.py`). The strategy layer lives in `goals.json`.

Action requested: **$ARGUMENTS** (default: `review`).

## Context to load
- @goals.json
- Run: `python3 tools/llm-vault/llmvault.py all --vault "$VAULT" --goals goals.json`
  (assume `$VAULT` is exported; if not, ask once and remember it for the session)

## What to do per action
- **review** — Summarize each goal: status, horizon, % of success metrics checked,
  and how many conversations are linked. Flag goals with zero linked conversations
  (their `match` keys probably need tuning) and stale `active` goals.
- **link** — For goals with few links, propose better `match` keywords by scanning
  `Conversations/**` titles/tags, then edit `goals.json`.
- **plan** — Read `Parallel Execution.md`; list the next runnable wave (workstreams
  whose `depends_on` are all done) and propose one agent task per workstream so they
  can run concurrently.
- **next** — Pick the single highest-leverage next action across all goals and explain
  why (impact × unblocked-ness).

Always finish by regenerating the vault (`llmvault.py all`) so Roadmap, Parallel
Execution, and Systems Map reflect your edits. Keep replies tight; the vault is the
source of truth, not the chat.
