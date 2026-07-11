#!/usr/bin/env python3
"""
llmvault — extract LLM conversations into an Obsidian "LLM wiki", then drive a
goals / roadmap / parallel-execution layer on top of them.

Zero third-party dependencies (Python 3.9+, stdlib only).

Pipeline (the "ultracode" run):

    extract   read conversation transcripts -> normalized Conversation objects
    notes     render one Obsidian Markdown note per conversation
    wiki      build Maps-of-Content (project MOCs, tag pages, global index)
    goals     read goals.json -> goal notes + roadmap + parallel-exec + systems map
    all       run every stage in order

Sources supported:
  * claude-code : ~/.claude/projects/<slug>/<session>.jsonl   (Claude Code CLI/web)
  * claude-ai   : conversations.json from a claude.ai data export
  * chatgpt     : conversations.json from an OpenAI data export

Everything writes plain Markdown + YAML frontmatter, so the output IS an
Obsidian vault — no plugins required (Dataview blocks are added but optional).

Usage:
    python3 llmvault.py all     --vault ~/LLM-Wiki
    python3 llmvault.py extract --source claude-ai --input conversations.json --vault ~/LLM-Wiki
    python3 llmvault.py goals   --vault ~/LLM-Wiki --goals goals.json
    python3 llmvault.py all     --vault ~/LLM-Wiki --include-thinking --since 2026-01-01

See README.md for the full dynamics + strategic flows, and SYSTEMS-MAP.md for
the architecture diagram.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

# --------------------------------------------------------------------------- #
# Normalized data model
# --------------------------------------------------------------------------- #


@dataclass
class Message:
    role: str  # "user" | "assistant"
    ts: Optional[str] = None
    text: str = ""
    thinking: str = ""
    tool_calls: list[dict] = field(default_factory=list)  # {name, input}
    tool_results: list[str] = field(default_factory=list)


@dataclass
class Conversation:
    source: str
    session_id: str
    title: str = ""
    project: str = ""  # logical grouping (cwd slug / workspace)
    cwd: str = ""
    model: str = ""
    entrypoint: str = ""
    created: Optional[str] = None
    updated: Optional[str] = None
    messages: list[Message] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    @property
    def date(self) -> str:
        return (self.created or self.updated or "")[:10]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str, maxlen: int = 60) -> str:
    s = _SLUG_RE.sub("-", (text or "").lower()).strip("-")
    return (s[:maxlen].rstrip("-")) or "untitled"


def safe_filename(text: str, maxlen: int = 80) -> str:
    """Obsidian-safe note title (no path/illegal chars, keep readability)."""
    s = re.sub(r'[\\/:*?"<>|#^\[\]]', " ", text or "").strip()
    s = re.sub(r"\s+", " ", s)
    return (s[:maxlen].strip()) or "Untitled"


def yaml_scalar(v: Any) -> str:
    if v is None:
        return '""'
    s = str(v)
    if s == "":
        return '""'
    if re.search(r'[:#\[\]{}",&*!|>%@`]', s) or s != s.strip():
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def frontmatter(data: dict) -> str:
    lines = ["---"]
    for k, v in data.items():
        if isinstance(v, (list, tuple)):
            if not v:
                lines.append(f"{k}: []")
            else:
                lines.append(f"{k}:")
                for item in v:
                    lines.append(f"  - {yaml_scalar(item)}")
        else:
            lines.append(f"{k}: {yaml_scalar(v)}")
    lines.append("---")
    return "\n".join(lines)


def parse_date(s: Optional[str]) -> Optional[dt.datetime]:
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    try:
        return dt.datetime.fromisoformat(s)
    except ValueError:
        try:
            return dt.datetime.fromisoformat(s[:19])
        except ValueError:
            return None


def block_text(content: Any) -> str:
    """Flatten a tool_result / message content (str or list of blocks) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for b in content:
            if isinstance(b, dict):
                if b.get("type") == "text":
                    out.append(b.get("text", ""))
                elif "text" in b:
                    out.append(b.get("text", ""))
                else:
                    out.append(json.dumps(b)[:500])
            else:
                out.append(str(b))
        return "\n".join(x for x in out if x)
    return str(content) if content is not None else ""


# --------------------------------------------------------------------------- #
# Extractors -> [Conversation]
# --------------------------------------------------------------------------- #


def default_claude_code_root() -> Path:
    return Path(os.path.expanduser("~/.claude/projects"))


def extract_claude_code(root: Path) -> list[Conversation]:
    convos: list[Conversation] = []
    files = sorted(glob.glob(str(root / "**" / "*.jsonl"), recursive=True))
    for fp in files:
        convo = _parse_claude_code_file(Path(fp))
        if convo and convo.messages:
            convos.append(convo)
    return convos


def _parse_claude_code_file(path: Path) -> Optional[Conversation]:
    convo = Conversation(source="claude-code", session_id=path.stem,
                         project=path.parent.name)
    ai_title = ""
    tses: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = o.get("type")
        if o.get("sessionId"):
            convo.session_id = o["sessionId"]
        if o.get("cwd"):
            convo.cwd = o["cwd"]
        if o.get("entrypoint"):
            convo.entrypoint = o["entrypoint"]
        ts = o.get("timestamp")
        if ts:
            tses.append(ts)

        if t == "ai-title":
            ai_title = o.get("aiTitle") or ai_title
        elif t in ("user", "assistant"):
            m = o.get("message", {}) or {}
            if t == "assistant" and m.get("model"):
                convo.model = m["model"]
            msg = Message(role=t, ts=ts)
            content = m.get("content")
            if isinstance(content, str):
                msg.text = content
            elif isinstance(content, list):
                texts, thinks = [], []
                for b in content:
                    if not isinstance(b, dict):
                        continue
                    bt = b.get("type")
                    if bt == "text":
                        texts.append(b.get("text", ""))
                    elif bt == "thinking":
                        thinks.append(b.get("thinking", b.get("text", "")))
                    elif bt == "tool_use":
                        msg.tool_calls.append(
                            {"name": b.get("name", "?"), "input": b.get("input", {})}
                        )
                    elif bt == "tool_result":
                        msg.tool_results.append(block_text(b.get("content")))
                msg.text = "\n".join(x for x in texts if x)
                msg.thinking = "\n".join(x for x in thinks if x)
            # Drop pure tool-result user turns with no human text? keep, but flag.
            if msg.text or msg.thinking or msg.tool_calls or msg.tool_results:
                convo.messages.append(msg)

    if tses:
        convo.created = min(tses)
        convo.updated = max(tses)
    if ai_title:
        convo.title = ai_title
    else:
        first_user = next((m for m in convo.messages if m.role == "user" and m.text), None)
        convo.title = (first_user.text[:80] if first_user else convo.session_id)
    # logical project name: strip leading dash slug into readable
    convo.project = convo.project.lstrip("-").replace("-", " ").strip() or "unsorted"
    return convo


def extract_claude_ai(input_path: Path) -> list[Conversation]:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    convos = []
    for c in data:
        convo = Conversation(
            source="claude-ai",
            session_id=c.get("uuid", ""),
            title=c.get("name") or "Untitled",
            project="claude.ai",
            created=c.get("created_at"),
            updated=c.get("updated_at"),
        )
        for msg in c.get("chat_messages", []):
            sender = msg.get("sender", "")
            role = "user" if sender in ("human", "user") else "assistant"
            text = msg.get("text") or block_text(msg.get("content"))
            convo.messages.append(Message(role=role, ts=msg.get("created_at"), text=text))
        if not convo.title or convo.title == "Untitled":
            fu = next((m for m in convo.messages if m.role == "user" and m.text), None)
            if fu:
                convo.title = fu.text[:80]
        convos.append(convo)
    return convos


def extract_chatgpt(input_path: Path) -> list[Conversation]:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    convos = []
    for c in data:
        convo = Conversation(
            source="chatgpt",
            session_id=str(c.get("id") or c.get("conversation_id") or ""),
            title=c.get("title") or "Untitled",
            project="chatgpt",
        )
        ct = c.get("create_time")
        ut = c.get("update_time")
        if isinstance(ct, (int, float)):
            convo.created = dt.datetime.utcfromtimestamp(ct).isoformat() + "Z"
        if isinstance(ut, (int, float)):
            convo.updated = dt.datetime.utcfromtimestamp(ut).isoformat() + "Z"
        # walk the mapping tree in time order
        nodes = list((c.get("mapping") or {}).values())
        msgs = []
        for n in nodes:
            m = (n or {}).get("message")
            if not m:
                continue
            role = (m.get("author") or {}).get("role", "")
            if role not in ("user", "assistant"):
                continue
            parts = ((m.get("content") or {}).get("parts")) or []
            text = "\n".join(p for p in parts if isinstance(p, str))
            t = m.get("create_time")
            ts = dt.datetime.utcfromtimestamp(t).isoformat() + "Z" if isinstance(t, (int, float)) else None
            if text.strip():
                msgs.append((t or 0, Message(role=role, ts=ts, text=text)))
        msgs.sort(key=lambda x: x[0])
        convo.messages = [m for _, m in msgs]
        convos.append(convo)
    return convos


def extract(source: str, input_path: Optional[str], root: Optional[str]) -> list[Conversation]:
    if source == "claude-code":
        return extract_claude_code(Path(root) if root else default_claude_code_root())
    if source == "claude-ai":
        if not input_path:
            sys.exit("claude-ai source requires --input conversations.json")
        return extract_claude_ai(Path(os.path.expanduser(input_path)))
    if source == "chatgpt":
        if not input_path:
            sys.exit("chatgpt source requires --input conversations.json")
        return extract_chatgpt(Path(os.path.expanduser(input_path)))
    sys.exit(f"unknown source: {source}")


# --------------------------------------------------------------------------- #
# Note rendering (Obsidian)
# --------------------------------------------------------------------------- #


def auto_tags(convo: Conversation) -> list[str]:
    tags = {f"source/{convo.source}"}
    if convo.project:
        tags.add(f"project/{slugify(convo.project)}")
    if convo.model:
        tags.add(f"model/{slugify(convo.model)}")
    return sorted(tags)


def render_note(convo: Conversation, include_thinking: bool, max_tool_chars: int) -> str:
    tags = sorted(set(auto_tags(convo)) | set(convo.tags))
    fm = frontmatter({
        "title": convo.title,
        "aliases": [convo.session_id],
        "source": convo.source,
        "session_id": convo.session_id,
        "project": convo.project,
        "cwd": convo.cwd,
        "model": convo.model,
        "entrypoint": convo.entrypoint,
        "date": convo.date,
        "created": convo.created or "",
        "updated": convo.updated or "",
        "messages": len(convo.messages),
        "tags": tags,
    })

    body = [fm, "", f"# {convo.title}", ""]
    # breadcrumbs / links into the wiki
    proj_link = f"[[Projects/{safe_filename(convo.project)}|{convo.project}]]"
    body.append(f"> Project:: {proj_link} · Date:: [[{convo.date}]] · Model:: `{convo.model or 'n/a'}`")
    body.append("")
    body.append("```dataviewjs")
    body.append("// optional: shows backlinks if Dataview installed")
    body.append("```")
    body.append("")

    for i, m in enumerate(convo.messages, 1):
        who = "🧑 User" if m.role == "user" else "🤖 Assistant"
        body.append(f"## {who}")
        if include_thinking and m.thinking:
            body.append("> [!quote]- 💭 thinking")
            for ln in m.thinking.splitlines():
                body.append(f"> {ln}")
            body.append("")
        if m.text:
            body.append(m.text)
            body.append("")
        for call in m.tool_calls:
            inp = json.dumps(call.get("input", {}), indent=2, ensure_ascii=False)
            if len(inp) > max_tool_chars:
                inp = inp[:max_tool_chars] + "\n… (truncated)"
            body.append(f"> [!note]- 🛠 tool · `{call.get('name','?')}`")
            for ln in ("```json\n" + inp + "\n```").splitlines():
                body.append(f"> {ln}")
            body.append("")
        for res in m.tool_results:
            if not res.strip():
                continue
            r = res if len(res) <= max_tool_chars else res[:max_tool_chars] + "\n… (truncated)"
            body.append("> [!success]- 📤 tool result")
            for ln in ("```\n" + r + "\n```").splitlines():
                body.append(f"> {ln}")
            body.append("")
    return "\n".join(body).rstrip() + "\n"


def write_notes(convos: list[Conversation], vault: Path, include_thinking: bool,
                max_tool_chars: int) -> list[tuple[Conversation, Path]]:
    out = []
    for c in convos:
        proj_dir = vault / "Conversations" / safe_filename(c.project)
        proj_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{c.date or '0000-00-00'} {safe_filename(c.title, 70)} ({c.session_id[:8]}).md"
        path = proj_dir / fname
        path.write_text(render_note(c, include_thinking, max_tool_chars), encoding="utf-8")
        out.append((c, path))
    return out


# --------------------------------------------------------------------------- #
# Wiki / Maps of Content
# --------------------------------------------------------------------------- #


def note_link(path: Path, vault: Path) -> str:
    rel = path.relative_to(vault).with_suffix("")
    return f"[[{rel.as_posix()}|{path.stem}]]"


def build_wiki(rendered: list[tuple[Conversation, Path]], vault: Path) -> None:
    by_project: dict[str, list[tuple[Conversation, Path]]] = {}
    by_tag: dict[str, list[tuple[Conversation, Path]]] = {}
    for c, p in rendered:
        by_project.setdefault(c.project, []).append((c, p))
        for tag in sorted(set(auto_tags(c)) | set(c.tags)):
            by_tag.setdefault(tag, []).append((c, p))

    (vault / "Projects").mkdir(parents=True, exist_ok=True)
    (vault / "Tags").mkdir(parents=True, exist_ok=True)

    # Project MOCs
    for project, items in sorted(by_project.items()):
        items.sort(key=lambda x: x[0].date, reverse=True)
        lines = [frontmatter({"title": project, "type": "MOC",
                              "tags": ["moc", f"project/{slugify(project)}"]}),
                 "", f"# 🗂 {project}", "",
                 f"{len(items)} conversations.", "",
                 "```dataview",
                 "table date, model, messages",
                 f'from "Conversations/{safe_filename(project)}"',
                 "sort date desc", "```", "",
                 "## Conversations", ""]
        for c, p in items:
            lines.append(f"- {c.date} — {note_link(p, vault)}  ·  `{c.model or '—'}`")
        (vault / "Projects" / f"{safe_filename(project)}.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")

    # Tag pages
    for tag, items in sorted(by_tag.items()):
        items.sort(key=lambda x: x[0].date, reverse=True)
        safe = tag.replace("/", "-")
        lines = [frontmatter({"title": tag, "type": "tag-index"}),
                 "", f"# #{tag}", ""]
        for c, p in items:
            lines.append(f"- {c.date} — {note_link(p, vault)}")
        (vault / "Tags" / f"{safe}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Global index
    total = len(rendered)
    lines = [frontmatter({"title": "LLM Wiki", "type": "home",
                         "tags": ["moc", "home"]}),
             "", "# 🧠 LLM Wiki", "",
             f"**{total}** conversations across **{len(by_project)}** projects.",
             "", "## Strategy layer", "",
             "- [[Goals|🎯 Goals]]", "- [[Roadmap|🗺 Roadmap]]",
             "- [[Parallel Execution|⚡ Parallel Execution]]",
             "- [[Systems Map|🛰 Systems Map]]", "",
             "## Projects", ""]
    for project, items in sorted(by_project.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- [[Projects/{safe_filename(project)}|{project}]] — {len(items)}")
    lines += ["", "## Recent", ""]
    for c, p in sorted(rendered, key=lambda x: x[0].date, reverse=True)[:25]:
        lines.append(f"- {c.date} — {note_link(p, vault)}")
    (vault / "LLM Wiki.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Goals / Roadmap / Parallel execution / Systems map
# --------------------------------------------------------------------------- #


def load_goals(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _match_conversations(goal: dict, rendered: list[tuple[Conversation, Path]]) -> list[tuple[Conversation, Path]]:
    keys = [k.lower() for k in goal.get("match", [])]
    if not keys:
        return []
    hits = []
    for c, p in rendered:
        hay = f"{c.title} {c.project} {' '.join(c.tags)} {c.session_id}".lower()
        if any(k in hay for k in keys):
            hits.append((c, p))
    return sorted(hits, key=lambda x: x[0].date, reverse=True)


def build_goals(goals_doc: dict, rendered: list[tuple[Conversation, Path]], vault: Path) -> None:
    goals = goals_doc.get("goals", [])
    (vault / "Goals").mkdir(parents=True, exist_ok=True)

    # ---- per-goal notes ----
    for g in goals:
        gid = g.get("id", "G?")
        title = g.get("title", gid)
        hits = _match_conversations(g, rendered)
        lines = [frontmatter({
            "title": f"{gid} · {title}", "type": "goal",
            "status": g.get("status", "active"),
            "horizon": g.get("horizon", ""),
            "tags": ["goal", f"status/{slugify(g.get('status','active'))}"],
        }), "", f"# 🎯 {gid} — {title}", ""]
        if g.get("why"):
            lines += [f"**Why:** {g['why']}", ""]
        if g.get("metrics"):
            lines += ["## Success metrics", ""]
            lines += [f"- [ ] {m}" for m in g["metrics"]] + [""]
        if g.get("workstreams"):
            lines += ["## Workstreams", ""]
            for w in g["workstreams"]:
                dep = ", ".join(w.get("depends_on", [])) or "—"
                lines.append(f"### {w.get('id','W?')} · {w.get('title','')}  "
                             f"`group {w.get('parallel_group','?')}` · deps: {dep}")
                lines += [f"- [ ] {t}" for t in w.get("tasks", [])] + [""]
        lines += ["## Linked conversations", ""]
        lines += ([f"- {c.date} — {note_link(p, vault)}" for c, p in hits]
                  or ["_No linked conversations yet (tune `match` keys in goals.json)._"])
        (vault / "Goals" / f"{safe_filename(gid + ' ' + title)}.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")

    # ---- Goals index ----
    idx = [frontmatter({"title": "Goals", "type": "moc", "tags": ["moc", "goals"]}),
           "", "# 🎯 Goals", ""]
    for g in goals:
        link = f"[[Goals/{safe_filename(g.get('id','G?') + ' ' + g.get('title',''))}|{g.get('id')} {g.get('title')}]]"
        idx.append(f"- `{g.get('status','active'):<9}` {link} — _{g.get('horizon','')}_")
    (vault / "Goals.md").write_text("\n".join(idx) + "\n", encoding="utf-8")

    _build_roadmap(goals, vault)
    _build_parallel(goals, vault)
    _build_systems_map(goals_doc, rendered, vault)


def _build_roadmap(goals: list[dict], vault: Path) -> None:
    lines = [frontmatter({"title": "Roadmap", "type": "roadmap", "tags": ["roadmap"]}),
             "", "# 🗺 Roadmap", "",
             "```mermaid", "gantt", "    dateFormat  YYYY-MM-DD",
             "    title Roadmap by horizon", "    axisFormat %b"]
    horizons: dict[str, list[dict]] = {}
    for g in goals:
        horizons.setdefault(g.get("horizon", "Unscheduled"), []).append(g)
    for horizon, gs in horizons.items():
        lines.append(f"    section {horizon}")
        for g in gs:
            start = g.get("start", "2026-01-01")
            dur = g.get("duration_days", 30)
            done = "done, " if g.get("status") == "done" else (
                "active, " if g.get("status") == "active" else "")
            lines.append(f"    {g.get('title','goal')[:30]} :{done}{g.get('id','g')}, {start}, {dur}d")
    lines += ["```", "", "## Detail", ""]
    for g in goals:
        lines.append(f"- **{g.get('id')}** {g.get('title')} — _{g.get('status','active')}_, "
                     f"horizon {g.get('horizon','?')}")
    (vault / "Roadmap.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_parallel(goals: list[dict], vault: Path) -> None:
    # group workstreams by parallel_group; edges by depends_on
    groups: dict[str, list[tuple[str, str]]] = {}
    edges: list[tuple[str, str]] = []
    labels: dict[str, str] = {}
    for g in goals:
        for w in g.get("workstreams", []):
            wid = w.get("id", "W?")
            labels[wid] = w.get("title", wid)
            groups.setdefault(str(w.get("parallel_group", "?")), []).append((wid, g.get("id", "")))
            for d in w.get("depends_on", []):
                edges.append((d, wid))
    lines = [frontmatter({"title": "Parallel Execution", "type": "plan",
                         "tags": ["plan", "parallel"]}),
             "", "# ⚡ Parallel Execution Plan", "",
             "Workstreams in the **same group run concurrently**; arrows are hard "
             "dependencies (must finish before the target starts).", "",
             "```mermaid", "flowchart LR"]
    for grp, items in sorted(groups.items()):
        lines.append(f"    subgraph G{slugify(grp)}[\"Group {grp} · parallel\"]")
        for wid, _ in items:
            lines.append(f"        {wid}[\"{wid}: {labels.get(wid, '')[:24]}\"]")
        lines.append("    end")
    for a, b in edges:
        lines.append(f"    {a} --> {b}")
    lines += ["```", "", "## Wave plan", ""]
    for grp, items in sorted(groups.items()):
        names = ", ".join(f"{wid} ({labels.get(wid,'')})" for wid, _ in items)
        lines.append(f"- **Wave {grp}:** {names}")
    (vault / "Parallel Execution.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_systems_map(goals_doc: dict, rendered, vault: Path) -> None:
    n = len(rendered)
    lines = [frontmatter({"title": "Systems Map", "type": "map", "tags": ["map", "systems"]}),
             "", "# 🛰 Systems Map", "",
             f"_Auto-generated. {n} conversations indexed._", "",
             "```mermaid", "flowchart TD",
             "    subgraph Capture[\"① Capture\"]",
             "        CC[Claude Code<br/>~/.claude/projects/*.jsonl]",
             "        CA[claude.ai export<br/>conversations.json]",
             "        GPT[ChatGPT export]",
             "    end",
             "    subgraph Extract[\"② Extract & Normalize\"]",
             "        EX[llmvault extract<br/>Conversation model]",
             "    end",
             "    subgraph Vault[\"③ Obsidian LLM Wiki\"]",
             "        N[Conversation notes]",
             "        MOC[Project MOCs / Tag pages]",
             "        IDX[LLM Wiki index]",
             "    end",
             "    subgraph Strategy[\"④ Strategy / goals.json\"]",
             "        G[Goals]",
             "        R[Roadmap]",
             "        P[Parallel Execution]",
             "    end",
             "    subgraph Execute[\"⑤ Execute\"]",
             "        A1[Agent wave A]",
             "        A2[Agent wave B]",
             "    end",
             "    CC --> EX",
             "    CA --> EX",
             "    GPT --> EX",
             "    EX --> N --> MOC --> IDX",
             "    IDX --> G --> R --> P",
             "    P --> A1",
             "    P --> A2",
             "    A1 -. new conversations .-> CC",
             "    A2 -. new conversations .-> CC",
             "```", "",
             "The dashed arrows close the loop: every execution wave produces new "
             "conversations, which are re-extracted on the next run — a compounding "
             "knowledge flywheel.", ""]
    (vault / "Systems Map.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def filter_since(convos: list[Conversation], since: Optional[str]) -> list[Conversation]:
    if not since:
        return convos
    cut = parse_date(since)
    if not cut:
        return convos
    out = []
    for c in convos:
        d = parse_date(c.updated or c.created)
        if d is None or d.replace(tzinfo=None) >= cut.replace(tzinfo=None):
            out.append(c)
    return out


def cmd_extract(args) -> list[tuple[Conversation, Path]]:
    vault = Path(os.path.expanduser(args.vault))
    vault.mkdir(parents=True, exist_ok=True)
    convos = filter_since(extract(args.source, args.input, args.root), args.since)
    print(f"• extracted {len(convos)} conversations from {args.source}")
    rendered = write_notes(convos, vault, args.include_thinking, args.max_tool_chars)
    print(f"• wrote {len(rendered)} notes -> {vault}/Conversations")
    return rendered


def cmd_wiki(args, rendered=None):
    vault = Path(os.path.expanduser(args.vault))
    if rendered is None:
        # rebuild from sources so wiki can run standalone
        convos = filter_since(extract(args.source, args.input, args.root), args.since)
        rendered = write_notes(convos, vault, args.include_thinking, args.max_tool_chars)
    build_wiki(rendered, vault)
    print(f"• built wiki (MOCs, tags, index) -> {vault}")
    return rendered


def cmd_goals(args, rendered=None):
    vault = Path(os.path.expanduser(args.vault))
    goals_path = Path(os.path.expanduser(args.goals))
    if not goals_path.exists():
        sys.exit(f"goals file not found: {goals_path} (see goals.example.json)")
    if rendered is None:
        convos = filter_since(extract(args.source, args.input, args.root), args.since)
        rendered = write_notes(convos, vault, args.include_thinking, args.max_tool_chars)
    build_goals(load_goals(goals_path), rendered, vault)
    print(f"• built goals/roadmap/parallel/systems-map -> {vault}")


def cmd_all(args):
    rendered = cmd_extract(args)
    cmd_wiki(args, rendered)
    if Path(os.path.expanduser(args.goals)).exists():
        cmd_goals(args, rendered)
    else:
        print(f"• (skipped goals: {args.goals} not found — copy goals.example.json)")
    print("✓ done")


def main(argv=None):
    p = argparse.ArgumentParser(prog="llmvault", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--vault", required=True, help="Obsidian vault output dir")
        sp.add_argument("--source", default="claude-code",
                        choices=["claude-code", "claude-ai", "chatgpt"])
        sp.add_argument("--input", help="export file for claude-ai/chatgpt sources")
        sp.add_argument("--root", help="override Claude Code projects dir")
        sp.add_argument("--since", help="only conversations updated on/after YYYY-MM-DD")
        sp.add_argument("--include-thinking", action="store_true",
                        help="include assistant <thinking> blocks in notes")
        sp.add_argument("--max-tool-chars", type=int, default=4000,
                        help="truncate tool input/result blocks (default 4000)")
        sp.add_argument("--goals", default="goals.json", help="goals JSON file")

    for name in ("extract", "wiki", "goals", "all"):
        common(sub.add_parser(name))

    args = p.parse_args(argv)
    if args.cmd == "extract":
        cmd_extract(args)
    elif args.cmd == "wiki":
        cmd_wiki(args)
    elif args.cmd == "goals":
        cmd_goals(args)
    elif args.cmd == "all":
        cmd_all(args)


if __name__ == "__main__":
    main()
