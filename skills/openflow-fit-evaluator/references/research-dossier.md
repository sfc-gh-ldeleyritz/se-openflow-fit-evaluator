# OpenFlow — Research Dossier (EMEA Commercial)

**Compiled:** 2026-05-07 | **Last updated:** 2026-05-18
**Sources:** Glean (docs, Slack, decks, JIRA/PLT), Raven (deals), EMEA OpenFlow Champions enablement Session 1 + Session 2 transcripts (James Kinley, Luke Donegan — May 2026), Monavate field experience.
**Maintainer:** Louise De Leyritz (EMEA Commercial SE)

This dossier is the grounding document for the `openflow-fit-evaluator` skill. Update as product evolves.

---

## 1. What OpenFlow is (1-paragraph framing)

OpenFlow is Snowflake's **first-party, containerized data integration framework**, built on Apache NiFi 2 (open source, originally from US gov, ~10+ years old) and packaged as a **Kubernetes-deployed runtime** that sits on top of Snowpipe / Snowpipe Streaming v2. It ships with **first-party "stock" connectors** for popular sources, and a NiFi canvas with **437 processors** for **custom flows**. Customers deploy OpenFlow either inside Snowflake (SPCS) or in their own cloud (BYOC). A third deployment option — **Data Connectivity Proxy (DCP)** — is on the roadmap for complex networking scenarios.

**Position vs APIs:** Snowpipe (batch) and Snowpipe Streaming v2 (low-latency, tested to 10 GB/s, soft limit) are the underlying APIs. OpenFlow makes them usable without writing SDK code.

---

## 2. Deployment models

| Model | Where it runs | When to pick | Networking implication |
|---|---|---|---|
| **SPCS** | Snowpark Container Services inside Snowflake | Default for Tier 1 — easiest, fastest setup | Source must be reachable from SPCS (public endpoint, PrivateLink, or via SPCS external access integration). PrivateLink to private sources requires **Business Critical edition**. |
| **BYOC** | Customer's own VPC (EKS today; Azure/GCP not yet supported) | When source systems are private and customer cannot/will not get Business Critical PrivateLink | Customer manages Kubernetes infra via CloudFormation (AWS only; moving to Terraform cross-cloud). Push direction (BYOC → Snowflake) avoids inbound PrivateLink. Shared-responsibility model: Snowflake owns uptime/upgrades but customer must run scripts to trigger them. Customers CANNOT modify CF scripts (breaks ToS/support). CAN bring their own VPC. Has had bootstrap issues (e.g. Monavate ndots_policy / kyverno; recovery via `helm uninstall ndots-policy` etc. — see `monavate-openflow-byoc-research.md`). |
| **DCP** (Private Preview May 2026, AWS) | Lightweight proxy agent (single VM/container) in customer VPC or on-prem, control plane stays in SPCS | Best-of-both-worlds: no PrivateLink required, no Business Critical required, no heavyweight K8s cluster in customer network. Works over TLS (public internet) — equivalent to HTTPS connection back to Snowflake. Optional: route proxy over PrivateLink for extra security. | Requires SPCS deployment. Multiple proxy agents supported (one per network zone). Will become the **preferred deployment method** once GA — James Kinley: "I don't know why you would deploy BYOC once we've got the proxy agent." |

---

## 3. Runtimes, compute pools, bin-packing & pricing

OpenFlow runtimes are containerized NiFi instances. Each runtime is the **boundary for compute, security and RBAC**.

### SPCS pricing (Snowflake credits/hour, per node)

| Runtime size | SPCS instance | Credits/hr/node | vCPU / RAM |
|---|---|---|---|
| Small | CPU_X64_S | **0.11** | 1 vCPU / 2 GB |
| Medium | CPU_X64_SL | **0.41** | 4 vCPU / 10 GB |
| Large | CPU_X64_L | **0.83** | 8 vCPU / 20 GB |
| Control pool (always on) | CPU_X64_S | **0.11** (~80 credits/month) | 1 vCPU / 2 GB |

### Bin-packing rule (CRITICAL for cost forecasting)

**3 runtimes of the same size = 1 compute pool node** of that size. Confirmed by Dan (OpenFlow PM) Apr 2026: "Openflow Pricing Calculator updated — all Runtimes now pack at 3:1 ratio, including Small."

→ Runtimes 1–3 of size X cost the same. Runtime #4 spins up a 2nd node (cost step). Auto-scales back down when CPU drops.

### BYOC pricing

- Snowflake side: **0.0225 credits/vCPU/hour** for active runtimes only.
  - Small = 2 vCPU → 0.0225 × 2 = **0.045 credits/hr**
  - Medium = 4 vCPU → 0.0225 × 4 = **0.09 credits/hr**
  - Large = 8 vCPU → 0.0225 × 8 = **0.18 credits/hr**
  - Formula: credit price × total active vCPUs (regardless of runtime size mix).
- Customer pays CSP (EC2/EKS/networking) at their own contracted rates.
- Suspended runtimes incur **zero** Snowflake credits (CSP infra may continue).

### BYOC instance types (fixed, non-negotiable)

| Runtime size | AWS instance type | Notes |
|---|---|---|
| Small | M7i.xlarge | Supports up to 3 small runtimes per node |
| Medium | M7i.4xlarge | Supports up to 3 medium runtimes per node |
| Large | (TBC — likely M7i.8xlarge or similar) | Supports up to 3 large runtimes per node |

Customers can reserve these instance types with AWS for discounts, but cannot substitute different types (breaks sizing/support). Savings Plans / Reserved Instances apply if they match.

### Calculator tips (from Session 2 enablement)

- **Don't double-count base infrastructure** across multiple connectors — control plane is shared.
- **Don't double-count warehouse costs** — all CDC connectors can share a warehouse. Use "reuse existing warehouse" option in calculator.
- **Salesforce pricing via REST API tab** — use 14 endpoints (Salesforce Bulk API endpoint count), then estimate daily calls per endpoint based on table count.
- **Multi-connector pricing:** price each connector separately, then subtract duplicate base infra + shared warehouse.
- **If customer doesn't answer sizing questions:** leave calculator defaults and note as assumption.

### Snowpipe Streaming v2 impact (big deal for CDC)

Pre-V2: database CDC connectors **required Medium** runtimes minimum.
Post-V2: same workloads run on **Small** runtimes → **~73% reduction in runtime credits** for small CDC workloads. Multiple CDC connectors can co-exist in one Small runtime up to event-volume limits (rule of thumb: <100K / 100K–500K / >500K events per DB per day → S / M / L).

Snowpipe Streaming v2 ingest rate: **0.0037 credits/uncompressed GB** (unchanged from v1).

---

## 4. Connector landscape (May 2026)

Always verify status on docs.snowflake.com **before** quoting in customer collateral — moving fast.

### GA (production-safe)

- **Database CDC:** PostgreSQL, MySQL, SQL Server (CT-based, GA 24 Mar 2026 PLT-50960), Oracle (GA 27 Feb 2026 PLT-33763)
- **Streaming:** Apache Kafka (source), Amazon Kinesis Data Streams
- **SaaS:** Salesforce (Bulk API 2.0, GA 31 Mar 2026 PLT-52606), Slack, Jira Cloud, Microsoft Dataverse / Dynamics 365, Meta Ads, Google Ads
- **Unstructured / Files:** SharePoint (+ Cortex variant), Google Drive (+ Cortex variant)
- **SAP:** SAP BDC / SAP-SQL — treat as GA-recent; verify availability line in docs
- **Observability:** OpenFlow Connectors Dashboard (GA 17 Apr 2026 PLT-50439)

### Public Preview (PuPr) — caution for production

- Google BigQuery (PuPr 25 Mar 2026; GA TED 28 Jul 2026)
- Snowflake → Kafka (sink) — GA on hold/deprioritized
- HubSpot, Workday, Amazon Ads, LinkedIn Ads, Google Sheets, Box, MongoDB
- Snowflake → PowerPlatform/PowerApps

### Roadmap / Private Preview

- MS SQL Server CDC-based variant (FLOW-10040, TED 29 May 2026)
- Managed Iceberg as first-class destination (FLOW-3891)
- OpenFlow Connector Scheduling / pause-windows (PGAP-3161, two quarters out)

### NOT covered (must use Fivetran/custom today)

- **Reverse ETL / push-out connectors** — only via custom NiFi flows; off-the-shelf push connectors not GA. Fivetran acquired Census so they have a packaged offering.
- AS400 / DB2 (use Fivetran)
- Zendesk, Freshdesk (use Fivetran)
- Long tail of niche SaaS — Fivetran has 700+ connectors; OpenFlow has ~30 GA.

---

## 5. The three OpenFlow win themes (from EMEA Champions session)

When customer pain matches one of these, OpenFlow is well-positioned vs Fivetran/Matillion:

1. **Cost** — Fivetran MAR-based pricing escalates fast. OpenFlow shifts spend into Snowflake credit commit. Buymedia: ~$400–600/mo OpenFlow vs ~$1,500+/mo Fivetran for Azure SQL CDC.
2. **Customization / flexibility** — Fivetran is rigid; OpenFlow's NiFi canvas + 437 processors lets customers build genuinely custom flows.
3. **Platform consolidation** — single budget line for ingestion + warehouse. Trustonic's primary driver: avoid a separate Fivetran SaaS line item to the CFO.

If pain ≠ one of the above, OpenFlow probably is not the right play.

---

## 6. Tier 1 / Tier 2 / Tier 3 qualification framework

From Luke Donegan's field guide (EMEA OpenFlow Champions, May 2026). Customer rarely scores 100% in one tier — this is a weighted picture.

### Tier 1 (high probability of success — engage the OpenFlow specialists)

- **Cloud:** AWS (best-supported deployment footprint)
- **Sources:** Cloud-resident or publicly accessible endpoints
- **Connector match:** Stock GA connector exists for the primary source(s)
- **Networking:** Public endpoints OR PrivateLink already operational
- **Deployment:** SPCS preferred
- **Skills:** Customer has NiFi or Cortex Code experience, or strong data engineering team
- **Business pain:** Clear Fivetran/Matillion cost or flexibility complaint, exec sponsor, executable timeline
- **Snowflake context:** Existing Snowflake customer (expansion motion), not first-time / trial

### Tier 2 (workable with caveats)

- Mixed cloud (Azure/GCP plus public sources)
- Some custom flows needed (NiFi processor work)
- PrivateLink in flight or being negotiated as part of deal
- Data engineering team but no NiFi experience
- BYOC under consideration

### Tier 3 (high probability of pain — likely deflect or deprioritize)

- On-prem heavy with no pre-approved cloud connectivity
- All-custom connector portfolio (no GA stock match)
- Standard edition, no path to Business Critical or PrivateLink
- Business users only; expectation of Fivetran-level "zero ops" UX
- First-time Snowflake customer / trial-heavy motion (OpenFlow extends cycles, hurts first impression)
- Timeline of <1 month to production

---

## 7. Scoring dimensions (codified for the skill)

| # | Dimension | Tier 1 (3 pts) | Tier 2 (2 pts) | Tier 3 (1 pt) | Weight |
|---|---|---|---|---|---|
| 1 | Cloud | AWS | Azure / GCP with cloud sources | Heavy on-prem | 1.0 |
| 2 | Source location | Public OR same-VPC | Mixed | Private on-prem only | 1.5 |
| 3 | Connector availability | GA stock connector | Some custom flows needed | All custom / niche source | 1.5 |
| 4 | Networking | Public OR PrivateLink already live | PrivateLink upgrade in scope | Tight controls + 3rd-party gates | 1.5 |
| 5 | Snowflake edition | Business Critical | Enterprise willing to upgrade | Standard, no upgrade path | 1.0 |
| 6 | Deployment fit | SPCS | BYOC | Air-gapped / on-prem only | 1.0 |
| 7 | Team skills | NiFi or Cortex Code experience | Strong DEs without NiFi | Business users only | 1.0 |
| 8 | Driver / pain | Fivetran cost / customization / consolidation | Generic ETL refresh | "Just cheaper Fivetran" without DE | 1.5 |
| 9 | Snowflake stage | Existing customer, expansion | Mid-deployment | First-time / trial | 1.0 |
| 10 | Timeline | 8–14 weeks realistic | 4–8 weeks tight | <1 month to prod | 1.0 |

**Score = Σ (dimension_pts × weight). Max = 36. Tier mapping:**
- **≥ 28 → Tier 1 (recommend OpenFlow, engage James/Luke)**
- **20–27 → Tier 2 (workable; flag risks; smaller scope POC)**
- **< 20 → Tier 3 (do not lead with OpenFlow; consider Fivetran/Matillion or hybrid)**

Confidence % = (number of dimensions with hard evidence) / 10 × 100.

---

## 8. Top blockers / gotchas

### A. Networking (cause of ~60% of POC delays)

- **No PrivateLink + private source** → customer must upgrade to Business Critical AND set up outbound (not inbound) PrivateLink. Often kills the deal at qualification.
- DNS issues (internal hostnames not resolvable from EKS/SPCS).
- Source firewall blocks Snowflake CIDRs.
- No External Access Integration (EAI) configured.
- Workaround: BYOC pushes from customer network → Snowflake without PrivateLink, but requires a technical team.
- First test: run [snowflakedb/openflow-quickstart](https://github.com/snowflakedb/openflow-quickstart) connectivity notebooks in SPCS before deploying OpenFlow.

### B. Expectations / motion mismatch

- Customers expecting Fivetran's 700+ connectors and zero-ops UX will be disappointed.
- "First Snowflake motion" + OpenFlow = bad first impression. Get them on Snowflake first.
- Realistic timeline: **POC 4–8 weeks + 4–6 weeks production hardening**.
- **Custom flows = customer problem:** PM confirmed direction — if customers build custom flows on the canvas without NiFi experience, they "hang themselves". Snowflake won't support custom flows. Only stock connectors are fully supported. Qualify customer skill level before enabling canvas access.
- **BYOC dual responsibility:** Customers must accept running upgrade scripts. Some push back on non-modifiable CloudFormation. Cannot use existing K8s clusters (must be isolated, dedicated EKS).

### C. Product / connector / ops

- **Custom flows are not Snowflake-supported** — customer owns. Stock connectors are fully supported. PM vision: canvas hidden behind feature flag in future; only exposed to NiFi-experienced customers.
- **Reverse ETL** off-the-shelf does not exist; only custom flows today.
- **SQL Server CDC ~4–5× higher warehouse credits vs Fivetran** for comparable workload (open issue SNOW-3067116, MERGE pattern).
- **Stability:** Trustonic experienced "frequent errors every day" across multiple connectors in early 2026 — improving but not at Fivetran-level reliability.
- **RBAC granularity** still maturing — currently full runtime control or read-only.
- **NiFi UI** still looks like Windows 95 — wizard-based UX in SnowSight on roadmap; deeper Cortex Code integration coming.
- **Runtimes run 24/7 today** — no native scheduling. Must manually stop/start. Barrier for commercial customers (~$2K/mo minimum). Auto-suspend is on roadmap for this year.

### D. Networking (expanded from Session 2)

- **AFE resource:** Pierre Lewandowski — networking guru. Request his time for complex customer networking challenges.
- **Reference diagrams:** Slides 109 (Azure SPCS → on-prem) and 110 (AWS SPCS → on-prem) from enablement deck.
- **Azure has no BYOC today** — only SPCS path. For on-prem connectivity in Azure, must tunnel from SPCS via PrivateLink through customer's Azure VNET down to ExpressRoute.
- **DCP will eliminate most networking complexity** — once GA, deploy proxy agent wherever source lives (cloud VPC or on-prem), TLS tunnel back to SPCS. No PrivateLink, no Business Critical, no K8s.
- **Stable egress IPs** still relevant when customer won't run proxy agent but will whitelist inbound connections from Snowflake.

---

## 9. EMEA Commercial reference customers (Raven, May 2026)

### Wins / live OpenFlow

- **Trustonic (UK)** — primary driver: single budget line vs separate Fivetran SaaS line. Live with Postgres, Kinesis, Salesforce, MongoDB design partner. Stability issues but committed.
- **Teckro, Jaja Finance, Multi Tech Century** — deployed.
- **Buymedia (Ireland)** — Azure SQL OpenFlow ($400–600/mo vs $1,500+/mo Fivetran); Fivetran retained for ad SaaS sources. Hybrid pattern.
- **TeamFeePay** — Postgres CDC + Jira + SharePoint via OpenFlow; Fivetran for Stripe/Xero. Estimated $3K–$8K/year savings.
- **HappyStack (UK)** — replacing Fivetran for Postgres + Hightouch use case (POC stage).

### Active evaluations

- **ZEAL Network** vs Fivetran
- **global-e** vs Rivery
- **Believ** (Postgres CDC)
- **Yeo Valley** vs Matillion (renewal Oct 2026)

### Hybrid / Fivetran-still-recommended

- **Monceau Assurances** — AS400 needs Fivetran; SQL Server/MySQL OpenFlow.
- **Enterpryze** — MongoDB on Fivetran until OpenFlow GA.
- **NAVI Group, Abtrace, IBTS** — Fivetran/Airbyte primary, OpenFlow evaluate-in-POC only.

### Losses / postponed

- **MENA INFINOX** — OpenFlow POC postponed.
- **Lansweeper** — waiting for Fivetran rounding fix; not switching.

---

## 10. Roadmap (May 2026, subject to change)

- **DCP (Data Connectivity Proxy)** — Private Preview May 2026 (AWS, select customers). Lightweight VM/container proxy agent in customer VPC/on-prem, tunnels over TLS back to SPCS. No Business Critical required. Will become preferred connectivity method. James: "I don't know why you would deploy BYOC once we've got the proxy agent."
- **Runtime auto-suspend (warehouse-like behavior)** — Vision: runtimes idle → shut down → zero cost. Prerequisites completed: NiFi API available + SDK built. Next: Snowflake SQL API for objects (deployments, runtimes, RBAC). Then: scheduling automation. Planned this year.
- **Canvas retirement for non-experts** — PM direction: hide NiFi canvas behind feature flag. Connectors configurable from control plane (Fivetran-like wizard UX). Canvas access only for proven NiFi-experienced customers (e.g. LGM/Legal in General UK, Geodis France — migrating from Cloudera NiFi).
- **Wizard-based UX in SnowSight** — eliminates need for canvas for connector deployment.
- **Deeper Cortex Code integration** — NiFi API + SDK available; CoCo skills for deploying connectors and building custom flows already working.
- **BYOC CloudFormation → Terraform** — moving to Terraform for cross-cloud support (Azure/GCP BYOC).
- **Azure BYOC + GCP BYOC** — not yet available; engineering working on it.
- **Improved RBAC granularity**.
- **MongoDB GA, BigQuery GA (Jul 2026 TED), Workday GA, LinkedIn/Amazon Ads GA**.
- **Iceberg first-class destination** (FLOW-3891).
- **Connector scheduling / pause-windows** (PGAP-3161, ~2 quarters out).

---

## 11. Sources

### Internal docs / decks
- [Meeting Summary] OpenFlow Enablement Commercial assets (2026-05-06): https://docs.google.com/document/d/1WGaeXOAiuZsKm6wxLtnT-CYnHPMNeXCjxmN7cO3xHgQ
- OpenFlow Office Hours: https://docs.google.com/document/d/1NALgvJ4JIJbMSUm0Q5qtfOWIobL5fHBQiDOe30z0oDo
- OpenFlow & Snowpipe Streaming Rules of Engagement: https://docs.google.com/document/d/15E6IV0dDEOjlIpmwlDmz2VwHuwP4btyvdOXlVFbNn9U
- OpenFlow FAQ (Internal): https://docs.google.com/document/d/1_vHitjyvreK1gcf7C_xWhvFDQQTTAvA1zDbz6luMPtw
- OpenFlow Connectivity Roadmap (Connectors): https://docs.google.com/presentation/d/1AGxMiXTXzxrGEwpnIUZeESS1KBFQM80MpIIQXJWIrrw
- OpenFlow Pricing Calculator: https://snow.gitlab-dedicated.com/snowflakecorp/SE/sales-engineering/openflow-pricing-calculator
- OpenFlow Qualification Guide (jbennett-notes): https://snow.gitlab-dedicated.com/snowflakecorp/SE/sales-engineering/jbennett-notes/-/blob/main/openflow_qualification_guide.md

### Public docs
- OpenFlow connectors index: https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/about-openflow-connectors
- SPCS cost & scaling: https://docs.snowflake.com/en/user-guide/data-integration/openflow/cost-spcs
- BYOC setup: https://docs.snowflake.com/en/user-guide/data-integration/openflow/setup-openflow-byoc
- Feature releases 2026: https://docs.snowflake.com/en/release-notes/feature-releases-2026

### Key PLT / FLOW epics
- PLT-50960 SQL Server CT GA (Mar 2026)
- PLT-33763 Oracle GA (Feb 2026)
- PLT-52606 Salesforce Bulk API 2.0 GA (Mar 2026)
- PLT-50439 OpenFlow Connectors Dashboard GA (Apr 2026)
- PLT-54004 BigQuery GA (TED Jul 2026)
- PLT-46102 Dataverse GA
- PLT-42200 Kinesis GA (Jan 2026)
- FLOW-4028 Workday GA (Backlog)
- FLOW-3891 Managed Iceberg destination
- PGAP-3161 Connector scheduling

### Customer references
- Trustonic 2026 usage discussion: https://docs.google.com/presentation/d/1xnZARFMc7tL8KvtyWGIr0oXJRu78JELrugCRsDMJT3E
- WeWork OpenFlow deck: https://docs.google.com/presentation/d/1jFMenwW5XQgnmW0olPoBEKeyHixiOFGrvrhuntPcqJ8
- JCrew OpenFlow deck: https://docs.google.com/presentation/d/1LcuA_GuafSZd7Pai6sX-clT6Ho_9FC6YE0kItJ4mwVg

### Field experience
- Monavate BYOC bootstrap (ndots_policy fix): `~/memories/monavate-openflow-byoc-research.md`
- EMEA OpenFlow Champions transcript (May 2026): James Kinley + Luke Donegan
