# Project Chantilly — Launch Runbook & Operational Flows

Companion to the [Master Operational Blueprint](./chantilly-operational-blueprint.md). This document turns the strategy into an executable 15-day plan with explicit go/no-go gates, owners, and the core operational flows that must run end-to-end before go-live.

> **Compliance note (read first):** This product is a pressurized aerosol classified UN1950 and a regulated cosmetic (FDA/CPNP). Nothing in this runbook waives dangerous-goods carrier rules, cosmetic labeling/INCI requirements, or truth-in-advertising obligations. The "edible-looking" presentation must carry clear *not for consumption* labeling, and every shipping lane must be confirmed hazmat-eligible before a label is generated. Treat the compliance gates below as hard blockers, not advisory steps.

---

## 1. Critical Path & Go/No-Go Gates

The 15 days run as three concurrent streams, but the launch has only **four gates that can sink it**. If any gate is red, go-live slips — do not ship around a red gate.

| Gate | Day | Owner | Pass condition | If red |
|---|---|---|---|---|
| **G1 — Thermodynamic** | 3 | WFOE Lead | UN1950 50 °C water-bath cert issued on the pilot lot | Hold blending; re-engineer fill ratio / valve |
| **G2 — Payments live** | 9 | Eng Lead | Stripe → webhook → 3PL handshake passes synthetic load test | Block storefront; no pre-orders open |
| **G3 — Compliance** | 12 | Reg/Legal | Can label + SDS approved; destination lanes hazmat-certified | B2B drops proceed, B2C ship held |
| **G4 — Go-live** | 15 | Founder | G1–G3 green + ≥ 1 fulfilled test order per lane | Soft-launch B2B only; delay global pre-order |

```mermaid
flowchart LR
    G1[G1 Thermodynamic<br/>Day 3] --> G2[G2 Payments live<br/>Day 9]
    G2 --> G3[G3 Compliance<br/>Day 12]
    G3 --> G4[G4 Go-live<br/>Day 15]
    G1 -. red .-> H1[Hold blending]
    G2 -. red .-> H2[No pre-orders]
    G3 -. red .-> H3[B2B only, hold B2C]
    G4 -. red .-> H4[Soft launch / slip]
```

---

## 2. The 15-Day Sprint (Gantt)

```mermaid
gantt
    title Project Chantilly - 15-Day Launch Sprint
    dateFormat YYYY-MM-DD
    axisFormat D%d

    section Stream 1 - Hardware & Chemical
    WFOE audit (Majesty/Botny)      :s1a, 2026-06-01, 1d
    Lock formula + NNN agreements   :s1b, after s1a, 1d
    5k pilot + UN1950 bath (G1)     :crit, s1c, after s1b, 1d
    Can lithography sign-off        :s1d, after s1c, 1d
    Blending + propellant inject    :s1e, after s1d, 1d

    section Stream 2 - Digital & Telemetry
    Next.js headless storefront     :s2a, 2026-06-06, 1d
    Stripe webhook listeners        :s2b, after s2a, 1d
    Address-normalization agents    :s2c, after s2b, 1d
    HK<->3PL API + load test (G2)   :crit, s2d, after s2c, 1d
    CLI system-check all-nodes      :s2e, after s2d, 1d

    section Stream 3 - Content & B2B
    3D render + ASMR macro shoot    :s3a, 2026-06-11, 1d
    Dispatch 500 PR boxes (G3)      :crit, s3b, after s3a, 1d
    B2B consignment drops + train   :s3c, after s3b, 1d
    Whitelist + paid amplification  :s3d, after s3c, 1d
    Go-live + Stripe Connect (G4)   :crit, s3e, after s3d, 1d
```

### Day-by-day with exit criteria

**Stream 1 — Hardware & Chemical Securitization (Days 1–5)**

| Day | Action | Exit criteria |
|---|---|---|
| 1 | WFOE agents audit Majesty (BOV tilt-valves) + Botny (SPF 30 base) | Both suppliers pass; capacity for 5k confirmed |
| 2 | Lock peptide/Squalane micro-%; sign NNN under HK entity | Formula frozen; NNN executed |
| 3 | Authorize 5k pilot; live-feed UN1950 50 °C bath test | **G1** cert issued |
| 4 | Finalize matte-black/brushed-gold can lithography | Proofs signed off on factory floor |
| 5 | Begin blending + propellant injection | First cans filled to spec |

**Stream 2 — Agentic Digital & Telemetry (Days 6–10)**

| Day | Action | Exit criteria |
|---|---|---|
| 6 | Stand up Next.js headless storefront | Cart + checkout reachable in staging |
| 7 | Deploy Stripe webhook listeners (FastAPI) | `payment_intent.succeeded` captured < 50 ms |
| 8 | Claude address-normalization agents on Redis queue | Malformed addresses auto-corrected in test set |
| 9 | HK node ↔ Shenzhen 3PL API; 10k-checkout load test | **G2** handshake holds under load |
| 10 | Finalize CLI; `droid-cli system-check --all-nodes` | All nodes green end-to-end |

**Stream 3 — Content & B2B Ignition (Days 11–15)**

| Day | Action | Exit criteria |
|---|---|---|
| 11 | 3D can renders + 120fps "Whip" ASMR macro shoot | Master assets + affiliate kit packaged |
| 12 | Dispatch 500 PR boxes; lock can label + SDS | **G3** label/lanes approved |
| 13 | B2B consignment drops (Marbella/Ibiza); train technicians | Venues live with consignment + Stripe Connect |
| 14 | Whitelist top creator content for Meta/TikTok | Paid pixels firing; CAC tracking on |
| 15 | Go-live; activate Stripe Connect revenue-share | **G4** ≥ 1 fulfilled test order per lane |

---

## 3. Operational Flows

### 3.1 Order → Fulfillment (B2C)

```mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant SF as Next.js Storefront
    participant ST as Stripe
    participant WH as Webhook Worker (FastAPI)
    participant AG as Claude Agent (Redis queue)
    participant HK as HK Financial Node
    participant TPL as Shenzhen 3PL

    C->>SF: Add $44 dual-pack, checkout
    SF->>ST: Create PaymentIntent
    ST-->>WH: payment_intent.succeeded
    WH->>AG: Enqueue order job
    AG->>AG: Normalize address + score fraud
    alt Address invalid / high fraud
        AG-->>WH: Flag for manual review
    else Clean order
        AG->>HK: Reconcile funds + margin ledger
        AG->>TPL: Create shipment + attach UN1950 SDS
        TPL-->>AG: Tracking number
        AG-->>C: Confirmation + tracking
    end
```

### 3.2 Hazmat Compliance Gate (hard blocker before any label)

```mermaid
flowchart TD
    A[Order ready to ship] --> B{UN1950 SDS attached?}
    B -- No --> X[Hold: block label generation]
    B -- Yes --> C{Destination lane certified for aerosol?}
    C -- No --> X
    C -- Yes --> D{Carrier hazmat service active?}
    D -- No --> X
    D -- Yes --> E[Generate hazmat label + manifest]
    E --> F[Release to 3PL pick/pack]
    X --> G[Notify ops in Antigravity dashboard]
```

### 3.3 B2B Consignment & VIP Activation

```mermaid
sequenceDiagram
    autonumber
    participant OPS as Ops (droid-cli)
    participant V as Venue (Marbella/Ibiza)
    participant ST as Stripe Connect
    participant HK as HK Entity

    OPS->>V: Consign 500 units (free, on loan)
    Note over V: VIP table activates $200 "Drop"
    V->>ST: Charge $200
    ST->>V: Route 60% to venue
    ST->>HK: Route 40% to HK entity
    OPS->>OPS: event-sync reconciles consumption vs. stock
```

### 3.4 Affiliate Attribution → Payout (end of 14-day window)

```mermaid
flowchart LR
    A[14-day tracking window closes] --> B[affiliate-sync command]
    B --> C[Pull attributed conversions per creator]
    C --> D[Deduct refunds + chargebacks]
    D --> E{Net commission > 0?}
    E -- No --> F[Skip / carry balance]
    E -- Yes --> G[Stripe Connect transfer: 20% of $44]
    G --> H[Update creator ledger + receipt]
```

### 3.5 Predictive Replenishment Loop (Day 16+)

```mermaid
flowchart TD
    A[Real-time checkout + B2B velocity] --> B[Forecast depletion rate]
    B --> C["Compute Safety Stock: SS = Z * sigma_d * sqrt(L)"]
    C --> D{Inventory floor breached?}
    D -- No --> A
    D -- Yes --> E[Auto-generate PO qty 15000]
    E --> F[HK node transfers RMB to WFOE]
    F --> G[Zhongshan production run starts]
    G --> A
```

---

## 4. Command Reference (operational)

| Command | When | Effect |
|---|---|---|
| `droid-cli factory-telemetry --target zhongshan --query "bov-fill-rate"` | Days 3–5 | Live manufacturing counts |
| `droid-cli system-check --all-nodes` | Day 10 (G2) | End-to-end data-integrity check |
| `droid-cli b2b-consign --venue "marbella-ocean-club" --split 60-40 --activate-stripe-connect` | Day 13 | Stand up VIP revenue routing |
| `droid-cli event-sync --action "dropship-bundle" --priority high` | Go-live | Checkout at massage tables → 3PL |
| `droid-cli affiliate-sync --execute-stripe-transfer --tier all` | Window close | Pay 500 creators |
| `droid-cli forecast --model "chantilly_velocity" --auto-po --qty 15000` | Day 16+ | Auto-PO on floor breach |

---

## 5. Top Launch Risks & Contingencies

| Risk | Likelihood | Impact | Mitigation / fallback |
|---|---|---|---|
| UN1950 cert fails (G1) | Med | Launch-blocking | Pre-line a second Zhongshan valve supplier; keep B2B-only fallback |
| Hazmat lane not certified for a market | Med | Region blackout | Open only certified lanes at go-live; waitlist the rest |
| Stripe load/webhook failure at spike | Med | Lost orders | Idempotent webhooks + Redis retry/DLQ; queue-and-confirm, never drop |
| Auto-PO mis-fires (false floor breach) | Low | Capital tied up | Human approval threshold on PO > set RMB ceiling |
| Affiliate fraud / fake conversions | Med | Margin leak | Hold payout 14 days; deduct refunds/chargebacks before transfer |
| "Edible look" mislabel / consumption claim | Med | Regulatory + safety | Mandatory *not for consumption* labeling; no ingestion language in any asset |

---

*Last updated: 2026-06-01. Owners are roles, not individuals — assign names before Day 1.*
