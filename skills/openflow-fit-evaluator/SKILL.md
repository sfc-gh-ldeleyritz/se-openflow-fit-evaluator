---
name: openflow-fit-evaluator
description: "Evaluate whether a customer is a good fit for Snowflake OpenFlow and produce a Snowflake-branded HTML scorecard explaining why or why not, plus what to be careful about. Use when: positioning OpenFlow vs Fivetran/Matillion, qualifying an OpenFlow opportunity, deciding tier of fit, building a quick fit assessment for a deal review. Triggers: openflow fit, evaluate openflow, openflow tier, openflow qualification, openflow scorecard, should we position openflow, is openflow right for, openflow vs fivetran for this customer."
---

# OpenFlow Fit Evaluator

Evaluates whether a customer is a good fit for **Snowflake OpenFlow** and produces a self-contained, Snowflake-branded HTML scorecard.

The skill is grounded in:
- **Research dossier:** `references/research-dossier.md` (bundled with this plugin) - REQUIRED reading before scoring.
- EMEA OpenFlow Champions enablement Sessions 1 + 2 (James Kinley, Luke Donegan, May 2026).

---

## Step 1 — Detect input type

Accept any of:
1. **Customer name only** (e.g. "Acme") -> glob for `{paths.customers_root}/{Country}/{Customer}/README.md` (resolve `paths.customers_root` from `../../config.json`). If multiple matches, ask user via `ask_user_question` which one.
2. **Path to README or folder** → read directly.
3. **Free-text context** (paste of discovery notes / call transcript / requirements) → use as-is.

If input is ambiguous, ask **one** clarifying question via `ask_user_question`.

---

## Step 2 — Read the research dossier

ALWAYS read `references/research-dossier.md` (bundled in this plugin) before scoring. This is the source of truth for:
- Tiering rubric (Section 7)
- Win themes (Section 5)
- Connector GA list (Section 4)
- Pricing model (Section 3)
- Blockers (Section 8)
- Reference customers (Section 9)

If the dossier is older than 60 days, flag to user and offer to refresh via Glean before scoring.

---

## Step 3 — Enrich context

In parallel:
- **Glean:** `mcp_glean_default_search` for "{customer} OpenFlow", "{customer} Fivetran", "{customer} ingestion", "{customer} ETL Matillion".
- **Raven:** `mcp_raven_raven_gtm_assistant` — "What do we know about {customer}? Industry, ARR, segment, current ingestion stack, OpenFlow status."
- **Local:** read full README.md if found.

Capture for the report:
- Cloud (AWS / Azure / GCP / on-prem)
- Source systems (with location: cloud-resident, on-prem, SaaS)
- Current ingestion stack (Fivetran, Matillion, Airbyte, custom, none)
- Snowflake edition (Standard / Enterprise / Business Critical)
- PrivateLink status
- Team profile (data engineering capacity, NiFi familiarity)
- Business pain (cost, customization, consolidation, other)
- Snowflake stage (first-time, existing customer, expansion)
- Timeline pressure
- Any open OpenFlow blockers (e.g. AS400, niche SaaS)

---

## Step 4 — Score against the 10-dimension rubric

For each dimension in dossier Section 7, assign 1 / 2 / 3 points and multiply by weight. Default to **2 (Tier 2)** if evidence is weak — never invent a Tier 1 score without grounding.

| # | Dimension | Weight |
|---|---|---|
| 1 | Cloud | 1.0 |
| 2 | Source location | 1.5 |
| 3 | Connector availability | 1.5 |
| 4 | Networking | 1.5 |
| 5 | Snowflake edition | 1.0 |
| 6 | Deployment fit | 1.0 |
| 7 | Team skills | 1.0 |
| 8 | Driver / pain | 1.5 |
| 9 | Snowflake stage | 1.0 |
| 10 | Timeline | 1.0 |

**Total max = 36.**
- **≥ 28 → Tier 1 (GREEN — strong recommend, engage James/Luke)**
- **20–27 → Tier 2 (AMBER — workable; smaller-scope POC; flag risks)**
- **< 20 → Tier 3 (RED — do not lead with OpenFlow)**

**Confidence %** = (dimensions with hard evidence) / 10 × 100.

For **connector availability**, cross-reference the customer's source systems against dossier Section 4 (GA / PuPr / not covered). If a critical source has no GA connector → cap that dimension at Tier 2.

---

## Step 5 — Identify watch-outs

Always include these if applicable (mapped from dossier Section 8):
- Networking gates (PrivateLink + Business Critical requirement, DNS, EAI)
- Custom-flow support boundary (customer owns; not Snowflake-supported; PM direction is to hide canvas from non-NiFi users)
- Reverse ETL gap (no GA push connectors; custom only)
- SQL Server CDC ~4–5× warehouse credit overhead vs Fivetran
- NiFi UX learning curve (Windows-95-era canvas, not for business users)
- Snowpipe Streaming v2 unlocks Small runtimes for CDC (recent improvement)
- Stability / connector maturity (cite Trustonic, etc. when relevant)
- OpenFlow + first-time Snowflake motion = anti-pattern
- Runtimes run 24/7 today — no native scheduling; ~$2K/mo minimum cost barrier for commercial accounts (auto-suspend on roadmap)
- BYOC dual responsibility — customer must run upgrade scripts; cannot modify CloudFormation; cannot share existing K8s cluster
- DCP (Data Connectivity Proxy) coming PrPr May 2026 — if customer's primary blocker is networking, flag that DCP may solve it without BYOC once GA
- Azure/GCP BYOC not yet available — only SPCS path for non-AWS clouds today
- CloudFormation scripts non-modifiable (breaks ToS/support) — governance-heavy customers may push back

---

## Step 6 — Render the HTML report

Use the template at `templates/report.html` (next to this SKILL.md).

**Output location:**
- If a customer folder exists at `{paths.customers_root}/{Country}/{Customer}/` (resolve `paths.customers_root` from `../../config.json`), save to `{customer-folder}/deliverables/openflow-fit-{slug}.html` (create `deliverables/` if missing).
- Else, save to `{paths.output_dir}/openflow-fit-{slug}-{YYYY-MM-DD}.html` (default output_dir `/tmp`), or the current working folder.

**Filename slug:** lowercase, hyphenated customer name.

**Required sections:**
1. **Header** — Snowflake logo, customer name, date, big verdict badge (Tier 1 GREEN / Tier 2 AMBER / Tier 3 RED), total score X/36, confidence %.
2. **Executive summary** — 3 sentences. What the verdict is, the 1–2 strongest reasons, the 1–2 biggest risks.
3. **Scorecard** — 10-row table with dimension, score (1/2/3), weighted score, evidence line.
4. **Why OpenFlow does / does not fit** — 4–6 bullets, each citing evidence (call note quote, README excerpt, Raven datapoint, dossier section).
5. **Watch-outs** — 3–5 bullets specific to this customer's profile (not generic).
6. **Recommended next steps** — concrete actions: "Engage James/Luke", "Run connectivity notebooks for {source}", "Confirm Business Critical upgrade path", "Position Fivetran for {source-X} until OpenFlow GA", etc.
7. **Sources** — bullets with links to Glean docs, Raven snippets, customer README path, dossier section refs.
8. **Footer** — `Snowflake Confidential — Generated {date} via openflow-fit-evaluator skill`.

---

## Step 7 — Print clickable link to the user

End the response with:
```
[Open report](file:///{absolute-path}.html)
```

Plus a 2-sentence summary of verdict + top recommendation. Nothing more.

---

## Hard rules

1. **Never invent connector availability.** Always cross-check dossier Section 4. If unsure, flag as "verify with `docs.snowflake.com` before customer message."
2. **Never inflate score to Tier 1 without grounding.** Default ambiguity to Tier 2.
3. **Always ground recommendations in research.** Cite section numbers from the dossier.
4. **Never create a generic deliverable.** Customer-specific evidence on every bullet.
5. **No emojis** in the HTML output (house rule).
6. **Single self-contained HTML file.** No external CSS/JS files; inline everything except the Snowflake logo and Google Fonts CDN.
7. **Use Snowflake brand tokens** from the template — do not deviate.
