# 🛰 Systems Map — LLM Wiki & parallel-execution ecosystem

The architecture, the roadmap, and the parallel-execution plan in one place.
(The vault also generates live versions of these as `Systems Map.md`,
`Roadmap.md`, and `Parallel Execution.md` from your real `goals.json`.)

## 1. The whole system (capture → operate → gain)

```mermaid
flowchart TD
    subgraph Capture["① Capture (passive)"]
        CC["Claude Code<br/>~/.claude/projects/*.jsonl"]
        CA["claude.ai export<br/>conversations.json"]
        GPT["ChatGPT export"]
    end
    subgraph Extract["② Extract & Normalize"]
        EX["llmvault extract<br/>→ Conversation model"]
    end
    subgraph Vault["③ Obsidian LLM Wiki"]
        N["Conversation notes<br/>(frontmatter + tool callouts)"]
        MOC["Project MOCs / Tag pages"]
        IDX["LLM Wiki.md (home index)"]
    end
    subgraph Strategy["④ Strategy — goals.json (/goals)"]
        G["Goals"]
        R["Roadmap (gantt)"]
        P["Parallel Execution (waves)"]
    end
    subgraph Execute["⑤ Execute in parallel (ultracode)"]
        A1["Agent · workstream 1"]
        A2["Agent · workstream 2"]
        A3["Agent · workstream N"]
    end

    CC --> EX
    CA --> EX
    GPT --> EX
    EX --> N --> MOC --> IDX
    IDX --> G --> R --> P
    P --> A1 & A2 & A3
    A1 -. new conversations .-> CC
    A2 -. new conversations .-> CC
    A3 -. new conversations .-> CC
```

The dashed edges are the **flywheel**: every execution wave creates new
conversations that re-enter at ①, so the wiki compounds over time.

## 2. Roadmap (horizons)

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    title  LLM Wiki roadmap
    axisFormat %b
    section Now
    Stand up the LLM Wiki      :active, G1, 2026-06-01, 14d
    section Next
    Strategic goals layer      :        G2, 2026-06-15, 30d
    section Later
    Multi-source + retrieval    :        G3, 2026-07-15, 30d
```

## 3. Parallel-execution plan (waves)

Same group = run concurrently. Arrows = must finish first. Each box is one agent.

```mermaid
flowchart LR
    subgraph WaveA["Wave A · parallel"]
        W1["W1 Extraction pipeline"]
        W2["W2 Vault & MOCs"]
    end
    subgraph WaveB["Wave B · parallel"]
        W3["W3 Search / retrieval UX"]
    end
    subgraph WaveC["Wave C · parallel"]
        W4["W4 Goal↔convo linking"]
        W5["W5 Parallel exec waves"]
    end
    W1 --> W3
    W2 --> W3
    W3 --> W4
    W3 --> W5
```

**How "gains" compound:** with 3 workstreams in a wave run concurrently instead
of serially, a wave that would take `t1+t2+t3` finishes in `max(t1,t2,t3)`. The
roadmap is sized in *waves*, not tasks — that's the leverage.

## 4. Operating cadence

```mermaid
sequenceDiagram
    participant You
    participant Goals as /goals
    participant Vault as llmvault
    participant Agents
    Note over Vault: daily cron — llmvault all
    You->>Goals: /goals review
    Goals-->>You: stalled goals, unlinked convos
    You->>Goals: /goals plan
    Goals-->>You: next runnable wave
    You->>Agents: spawn 1 agent / workstream (parallel)
    Agents-->>Vault: produce new conversations
    Vault-->>Vault: re-extract next run (flywheel)
```
