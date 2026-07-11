#!/usr/bin/env python3
"""
orchestrate — the advanced layer on top of llmvault.

Where llmvault turns conversations into a vault + goals, `orchestrate` operates
that second brain at the highest level:

    workflows     multi-level (strategic/tactical/operational) + multi-agent
                  dispatch: turn goal waves into ready-to-spawn agent task specs
    brands        multi-brand portfolios: one vault namespace per brand
    integrations  systems-integration manifest + export artifacts + topology map
                  (Notion / Google Drive / Calendar / GitHub / Mermaid Chart)
    map           regenerate all operational-flow / org / topology maps
    all           workflows + integrations (and brands if brands.json exists)

It reuses llmvault's data model and writers, so output stays a plain Obsidian
vault. Zero third-party deps (stdlib only).

IMPORTANT — outbound boundary:
  This script never sends anything to an external service. For live targets it
  only emits (a) export-ready artifacts and (b) a manifest describing exactly
  what *would* sync where. The actual push to Notion/Drive/Calendar/GitHub is an
  explicit, separately-authorized step performed by the agent via MCP tools.

Usage:
    python3 orchestrate.py all          --vault ~/LLM-Wiki
    python3 orchestrate.py workflows    --vault ~/LLM-Wiki --goals goals.json --workflows workflows.json
    python3 orchestrate.py brands       --vault ~/LLM-Wiki --brands brands.json
    python3 orchestrate.py integrations --vault ~/LLM-Wiki --integrations integrations.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

import llmvault as lv


# --------------------------------------------------------------------------- #
# Shared
# --------------------------------------------------------------------------- #


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _expand(p: str) -> Path:
    return Path(os.path.expanduser(p))


# --------------------------------------------------------------------------- #
# WORKFLOWS — multi-level + multi-agent dispatch
# --------------------------------------------------------------------------- #


def _runnable_waves(goals: list[dict]) -> list[tuple[str, list[dict]]]:
    """Return parallel groups in dependency order with their workstreams."""
    streams: dict[str, dict] = {}
    group_of: dict[str, str] = {}
    for g in goals:
        for w in g.get("workstreams", []):
            wid = w["id"]
            w = {**w, "goal": g.get("id"), "goal_title": g.get("title"),
                 "metrics": g.get("metrics", [])}
            streams[wid] = w
            group_of[wid] = str(w.get("parallel_group", "?"))

    # topological wave ordering by depends_on
    done: set[str] = set()
    waves: list[tuple[str, list[dict]]] = []
    remaining = dict(streams)
    guard = 0
    while remaining and guard < 100:
        guard += 1
        ready = [w for wid, w in remaining.items()
                 if all(d in done for d in w.get("depends_on", []))]
        if not ready:  # cycle / unknown dep — flush rest as final wave
            ready = list(remaining.values())
        # group the ready streams by their parallel_group
        by_grp: dict[str, list[dict]] = {}
        for w in ready:
            by_grp.setdefault(group_of[w["id"]], []).append(w)
        for grp in sorted(by_grp):
            waves.append((grp, by_grp[grp]))
        for w in ready:
            done.add(w["id"])
            remaining.pop(w["id"], None)
    return waves


def _agent_for(workstream: dict, wf: dict) -> dict:
    agents = {a["id"]: a for a in wf.get("agents", [])}
    aid = workstream.get("agent") or wf.get("routing", {}).get("default_agent")
    return agents.get(aid, {"id": aid or "builder", "role": "Builder",
                            "allowed_tools": ["Read", "Edit", "Write", "Bash"]})


def _dispatch_prompt(w: dict, agent: dict, vault: Path) -> str:
    tasks = "\n".join(f"  - {t}" for t in w.get("tasks", [])) or "  - (define tasks)"
    metrics = "\n".join(f"  - {m}" for m in w.get("metrics", [])) or "  - (goal metrics)"
    tools = ", ".join(agent.get("allowed_tools", [])) or "(role default)"
    return (
        f"### {w['id']} → agent `{agent['id']}` ({agent.get('role','')})\n\n"
        f"```text\n"
        f"ROLE: {agent.get('role','')}\n"
        f"GOAL: {w.get('goal')} — {w.get('goal_title')}\n"
        f"WORKSTREAM: {w['id']} — {w.get('title')}\n"
        f"PARALLEL GROUP: {w.get('parallel_group')}  (runs concurrently with same-group streams)\n\n"
        f"OBJECTIVE:\n  Complete the workstream below; it advances the goal above.\n\n"
        f"TASKS:\n{tasks}\n\n"
        f"SUCCESS CRITERIA (goal metrics):\n{metrics}\n\n"
        f"INPUTS:\n"
        f"  - Vault: {vault}\n"
        f"  - Linked conversations: see [[Goals/{lv.safe_filename(w.get('goal','') + ' ' + (w.get('goal_title') or ''))}]]\n\n"
        f"ALLOWED TOOLS: {tools}\n\n"
        f"REPORT BACK:\n"
        f"  - What changed, files touched, and which success criteria are now met.\n"
        f"  - Any new follow-up workstreams discovered.\n"
        f"```\n"
    )


def build_workflows(wf: dict, goals_doc: dict, vault: Path) -> None:
    goals = goals_doc.get("goals", [])
    wdir = vault / "Workflows"
    wdir.mkdir(parents=True, exist_ok=True)
    levels = wf.get("levels", [])
    agents = wf.get("agents", [])

    # ---- level notes ----
    for lvl in levels:
        lines = [lv.frontmatter({"title": f"{lvl['id']} · {lvl.get('name','')}",
                                 "type": "workflow-level",
                                 "cadence": lvl.get("cadence", ""),
                                 "tags": ["workflow", f"level/{lv.slugify(lvl.get('name',''))}"]}),
                 "", f"# {lvl.get('name','')} ({lvl['id']})", "",
                 f"**Cadence:** {lvl.get('cadence','')}  ·  **Owner:** {lvl.get('owner','you')}", "",
                 lvl.get("role", ""), "",
                 "## Agents at this level", ""]
        for a in agents:
            if a.get("level") == lvl["id"]:
                lines.append(f"- `{a['id']}` — {a.get('role','')}")
        (wdir / f"{lv.safe_filename(lvl['id'] + ' ' + lvl.get('name',''))}.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")

    # ---- per-wave dispatch ----
    waves = _runnable_waves(goals)
    dispatch = {"waves": []}
    overview = [lv.frontmatter({"title": "Agent Dispatch", "type": "dispatch",
                               "tags": ["workflow", "dispatch"]}),
                "", "# 🤖 Agent Dispatch", "",
                "Each wave below is a set of workstreams that **run concurrently**. "
                "Spawn one agent per block (in Claude Code: one subagent each, in a "
                "single message so they run in parallel).", ""]
    for i, (grp, streams) in enumerate(waves, 1):
        overview.append(f"## Wave {i} · group {grp}  ({len(streams)} parallel agents)")
        wave_rec = {"wave": i, "group": grp, "tasks": []}
        for w in streams:
            agent = _agent_for(w, wf)
            overview.append("")
            overview.append(_dispatch_prompt(w, agent, vault))
            wave_rec["tasks"].append({
                "workstream": w["id"], "agent": agent["id"],
                "goal": w.get("goal"), "title": w.get("title"),
                "tasks": w.get("tasks", []),
                "allowed_tools": agent.get("allowed_tools", []),
            })
        dispatch["waves"].append(wave_rec)
    (wdir / "Agent Dispatch.md").write_text("\n".join(overview) + "\n", encoding="utf-8")
    (wdir / "dispatch.json").write_text(json.dumps(dispatch, indent=2), encoding="utf-8")

    _org_map(wf, vault)
    _ops_flow_map(wf, vault)
    print(f"• workflows: {len(levels)} levels, {len(agents)} agents, "
          f"{len(waves)} waves -> {wdir}")


def _org_map(wf: dict, vault: Path) -> None:
    lines = [lv.frontmatter({"title": "Org Map", "type": "map", "tags": ["map", "agents"]}),
             "", "# 🧭 Multi-Agent Org Map", "",
             "```mermaid", "flowchart TD"]
    for lvl in wf.get("levels", []):
        lines.append(f"    subgraph {lvl['id']}[\"{lvl.get('name','')} · {lvl.get('cadence','')}\"]")
        for a in wf.get("agents", []):
            if a.get("level") == lvl["id"]:
                lines.append(f"        {a['id']}[\"{a['id']}<br/>{a.get('role','')}\"]")
        lines.append("    end")
    for a in wf.get("agents", []):
        for child in a.get("spawns", []):
            lines.append(f"    {a['id']} --> {child}")
    lines += ["```", ""]
    (vault / "Workflows" / "Org Map.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ops_flow_map(wf: dict, vault: Path) -> None:
    levels = wf.get("levels", [])
    lines = [lv.frontmatter({"title": "Operational Flow", "type": "map", "tags": ["map", "ops"]}),
             "", "# 🔄 Operational Flow", "",
             "```mermaid", "sequenceDiagram", "    participant You"]
    for lvl in levels:
        lines.append(f"    participant {lvl['id']} as {lvl.get('name','')}")
    if levels:
        lines.append(f"    You->>{levels[0]['id']}: set direction ({levels[0].get('cadence','')})")
        for a, b in zip(levels, levels[1:]):
            lines.append(f"    {a['id']}->>{b['id']}: cascade goals → plan ({b.get('cadence','')})")
        lines.append(f"    {levels[-1]['id']}-->>You: execution results + new conversations")
    lines += ["```", "",
              "Highest level sets *what & why*; each lower level translates it into "
              "*how & now*. Results flow back up as evidence, and new conversations "
              "re-enter the wiki (the flywheel).", ""]
    (vault / "Workflows" / "Operational Flow.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# BRANDS — multi-brand portfolios
# --------------------------------------------------------------------------- #


def _filter_brand(convos, keys: list[str]):
    if not keys:
        return convos
    keys = [k.lower() for k in keys]
    out = []
    for c in convos:
        hay = f"{c.project} {c.title} {c.cwd}".lower()
        if any(k in hay for k in keys):
            out.append(c)
    return out


def build_brands(brands_doc: dict, base_vault: Path, args) -> None:
    brands = brands_doc.get("brands", [])
    portfolio = [lv.frontmatter({"title": "Brands", "type": "moc", "tags": ["moc", "brands"]}),
                 "", "# 🏷 Brand Portfolio", ""]
    for b in brands:
        sub = base_vault / lv.safe_filename(b.get("vault_subdir", b["id"]))
        sub.mkdir(parents=True, exist_ok=True)
        source = b.get("source", "claude-code")
        convos = lv.extract(source, b.get("input"), b.get("root"))
        convos = _filter_brand(convos, b.get("match_projects", []))
        rendered = lv.write_notes(convos, sub, args.include_thinking, args.max_tool_chars)
        lv.build_wiki(rendered, sub)
        gpath = b.get("goals")
        gcount = 0
        if gpath and _expand(gpath).exists():
            gdoc = lv.load_goals(_expand(gpath))
            lv.build_goals(gdoc, rendered, sub)
            gcount = len(gdoc.get("goals", []))
        portfolio.append(
            f"- **{b.get('name', b['id'])}** — {len(rendered)} conversations, "
            f"{gcount} goals → [[{lv.safe_filename(b.get('vault_subdir', b['id']))}/LLM Wiki|open]]")
        print(f"• brand {b.get('name', b['id'])}: {len(rendered)} convos -> {sub}")
    (base_vault / "Brands.md").write_text("\n".join(portfolio) + "\n", encoding="utf-8")

    # cross-brand map
    lines = [lv.frontmatter({"title": "Brand Map", "type": "map", "tags": ["map", "brands"]}),
             "", "# 🗺 Brand Map", "", "```mermaid", "flowchart LR",
             "    HUB([Second Brain])"]
    for b in brands:
        bid = lv.slugify(b["id"])
        lines.append(f"    HUB --> {bid}[\"{b.get('name', b['id'])}\"]")
    lines += ["```", ""]
    (base_vault / "Brand Map.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# INTEGRATIONS — manifest + export artifacts + topology (no live sends)
# --------------------------------------------------------------------------- #

_SCOPE_GLOBS = {
    "Conversations": "Conversations/**/*.md",
    "Goals": "Goals*.md",
    "Roadmap": "Roadmap.md",
    "Parallel Execution": "Parallel Execution.md",
    "Systems Map": "Systems Map.md",
    "Workflows": "Workflows/**/*.md",
}

_TARGET_ACTION = {
    "notion": "create/update Notion pages",
    "google-drive": "upload Markdown files",
    "google-calendar": "create events from goal horizons/roadmap",
    "gmail": "draft digest emails",
    "github": "open issues per workstream",
    "mermaid-chart": "publish diagrams",
}


def _files_in_scope(vault: Path, scope: list[str]) -> list[Path]:
    seen: list[Path] = []
    for s in scope:
        pat = _SCOPE_GLOBS.get(s, f"{s}")
        for p in sorted(vault.glob(pat)):
            if p.is_file() and p not in seen:
                seen.append(p)
    return seen


def build_integrations(doc: dict, vault: Path) -> None:
    idir = vault / "Integrations"
    idir.mkdir(parents=True, exist_ok=True)
    targets = doc.get("targets", [])

    manifest = [lv.frontmatter({"title": "Integration Manifest", "type": "manifest",
                               "tags": ["integration", "manifest"]}),
                "", "# 🔌 Integration Manifest (dry-run)", "",
                "> No data leaves your machine from this file. It lists exactly what "
                "**would** sync where. Run the live sync only via the agent, with "
                "explicit approval.", ""]
    machine = {"vault": str(vault), "targets": []}
    for t in targets:
        ttype = t.get("type", "?")
        enabled = t.get("enabled", False)
        files = _files_in_scope(vault, t.get("scope", [])) if enabled else []
        action = _TARGET_ACTION.get(ttype, "sync")
        manifest.append(f"## {t.get('id', ttype)} — `{ttype}`  "
                        f"[{'ENABLED' if enabled else 'disabled'}]")
        manifest.append(f"- **Action:** {action}")
        manifest.append(f"- **Destination:** {t.get('destination', '(set in config)')}")
        manifest.append(f"- **Scope:** {', '.join(t.get('scope', [])) or '—'}")
        manifest.append(f"- **Items:** {len(files)}")
        for f in files[:20]:
            manifest.append(f"  - `{f.relative_to(vault).as_posix()}`")
        if len(files) > 20:
            manifest.append(f"  - … +{len(files) - 20} more")
        if t.get("note"):
            manifest.append(f"- _Note:_ {t['note']}")
        manifest.append("")
        machine["targets"].append({
            "id": t.get("id", ttype), "type": ttype, "enabled": enabled,
            "destination": t.get("destination"), "action": action,
            "scope": t.get("scope", []),
            "files": [f.relative_to(vault).as_posix() for f in files],
        })
    (idir / "Manifest.md").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    (idir / "manifest.json").write_text(json.dumps(machine, indent=2), encoding="utf-8")

    _integrations_topology(targets, vault)
    print(f"• integrations: {sum(1 for t in targets if t.get('enabled'))}/{len(targets)} "
          f"enabled -> {idir}/Manifest.md (dry-run)")


def _integrations_topology(targets: list[dict], vault: Path) -> None:
    lines = [lv.frontmatter({"title": "Integration Topology", "type": "map",
                            "tags": ["map", "integration"]}),
             "", "# 🛰 Integration Topology", "", "```mermaid", "flowchart LR",
             "    BRAIN([Obsidian LLM Wiki])"]
    for t in targets:
        tid = lv.slugify(t.get("id", t.get("type", "t")))
        style = "==>" if t.get("enabled") else "-.->"
        lines.append(f"    BRAIN {style} {tid}[\"{t.get('type','')}<br/>{t.get('destination','')}\"]")
    lines += ["```", "",
              "Solid arrow = enabled. Dashed = configured but off. Sync direction is "
              "brain → service; the agent performs sends with your approval.", ""]
    (vault / "Integrations" / "Topology.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _ensure_goals(args) -> dict:
    gp = _expand(args.goals)
    if not gp.exists():
        sys.exit(f"goals file not found: {gp} (copy goals.example.json)")
    return lv.load_goals(gp)


def _ensure_rendered(args, vault: Path):
    """Rebuild notes so map/integration stages can run standalone."""
    convos = lv.filter_since(lv.extract(args.source, args.input, args.root), args.since)
    return lv.write_notes(convos, vault, args.include_thinking, args.max_tool_chars)


def cmd_workflows(args):
    vault = _expand(args.vault)
    wf = _load_json(_expand(args.workflows)) if _expand(args.workflows).exists() else \
        sys.exit(f"workflows file not found: {args.workflows} (copy workflows.example.json)")
    build_workflows(wf, _ensure_goals(args), vault)


def cmd_brands(args):
    vault = _expand(args.vault)
    bp = _expand(args.brands)
    if not bp.exists():
        sys.exit(f"brands file not found: {bp} (copy brands.example.json)")
    build_brands(_load_json(bp), vault, args)


def cmd_integrations(args):
    vault = _expand(args.vault)
    ip = _expand(args.integrations)
    if not ip.exists():
        sys.exit(f"integrations file not found: {ip} (copy integrations.example.json)")
    build_integrations(_load_json(ip), vault)


def cmd_all(args):
    vault = _expand(args.vault)
    if _expand(args.workflows).exists() and _expand(args.goals).exists():
        build_workflows(_load_json(_expand(args.workflows)), lv.load_goals(_expand(args.goals)), vault)
    else:
        print("• (skipped workflows: need workflows.json + goals.json)")
    if _expand(args.brands).exists():
        build_brands(_load_json(_expand(args.brands)), vault, args)
    if _expand(args.integrations).exists():
        build_integrations(_load_json(_expand(args.integrations)), vault)
    else:
        print("• (skipped integrations: integrations.json not found)")
    print("✓ orchestrate done")


def main(argv=None):
    p = argparse.ArgumentParser(prog="orchestrate", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--vault", required=True)
        sp.add_argument("--source", default="claude-code",
                        choices=["claude-code", "claude-ai", "chatgpt"])
        sp.add_argument("--input")
        sp.add_argument("--root")
        sp.add_argument("--since")
        sp.add_argument("--include-thinking", action="store_true")
        sp.add_argument("--max-tool-chars", type=int, default=4000)
        sp.add_argument("--goals", default="goals.json")
        sp.add_argument("--workflows", default="workflows.json")
        sp.add_argument("--brands", default="brands.json")
        sp.add_argument("--integrations", default="integrations.json")

    for name in ("workflows", "brands", "integrations", "all"):
        common(sub.add_parser(name))

    args = p.parse_args(argv)
    {"workflows": cmd_workflows, "brands": cmd_brands,
     "integrations": cmd_integrations, "all": cmd_all}[args.cmd](args)


if __name__ == "__main__":
    main()
