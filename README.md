# CookPlate AI V3

[![CookPlate CI](https://github.com/Shelton-beep/cookplate-ai-v3-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/Shelton-beep/cookplate-ai-v3-mcp/actions/workflows/ci.yml)

**Smarter meals. Better care.**

An inventory-grounded, multi-agent meal planning research prototype for Adult Family Homes (AFHs). CookPlate transforms confirmed kitchen inventory into practical seven-day American-style meal plans using specialized AI workers, retrieval-augmented generation (RAG), Model Context Protocol (MCP), persistent memory and deterministic scheduling.

![Version](https://img.shields.io/badge/version-3.0.0-blue) ![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB) ![Next.js](https://img.shields.io/badge/Next.js-16-black) ![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-16803c) ![MCP](https://img.shields.io/badge/MCP-v1-purple) ![Database](https://img.shields.io/badge/database-Neon%20PostgreSQL-00a86b) ![Status](https://img.shields.io/badge/status-research%20prototype-orange)

> **Important:** CookPlate supports personal and shared kitchens. It has no clinical certification. Do not enter patient identifiers, medical records or protected health information (PHI). All meal plans require caregiver and appropriate clinical review before use. Never skip required meals because a slot is unplanned.

## Getting started with kitchens

After [starting the app](http://localhost:3000), choose **Try the demo** to explore a sample week without registering. For your own data, [create a passkey and choose a kitchen](#accounts-and-kitchens). Personal kitchens are private. Organization members share inventory, plans and meal feedback within their selected kitchen.

**Upgrading an existing installation?** Follow [the transfer instructions](#bringing-back-an-existing-kitchen) before adding inventory to your new account. Older records stay hidden until an operator assigns them.

## Using the caregiver workspace

- **Home** shows the selected day’s menu, open meals, inventory count and shopping progress.
- **Scan and Inventory** support camera uploads and manual entry. Search and page through items before confirming quantities, servings and restrictions.
- **Meal plan** shows live progress during planning. Refreshing the page reconnects to the active job. Select a day and open a recipe to review ingredients, cooking steps and safety guidance.
- **Groceries** lets you search and check off suggestions across pages. Checkmarks last for the current session. Add purchased food to Inventory before generating another plan.

Eggs and egg dishes are reserved for breakfast. This preference uses explicit food labels and recipe text and does not establish allergen safety.

The planner uses 72 recipe templates and checks the assembled week for unused foods. It can request another review of overlooked ingredients. Some items may remain unused when preparation details are missing, dietary restrictions apply or meals cannot be paired. An open slot requires a caregiver to arrange an alternative.

## Contents

- [Overview](#overview)
- [Features and scope](#features-and-scope)
- [Architecture](#architecture)
- [Agent orchestration](#agent-orchestration)
- [Retrieval-augmented generation](#retrieval-augmented-generation)
- [Model Context Protocol](#model-context-protocol)
- [Memory and feedback](#memory-and-feedback)
- [Weekly scheduling](#weekly-scheduling)
- [Persistence and data model](#persistence-and-data-model)
- [Technology stack](#technology-stack)
- [Getting started](#getting-started)
- [API reference](#api-reference)
- [Repository structure](#repository-structure)
- [Testing and evaluation](#testing-and-evaluation)
- [Troubleshooting](#troubleshooting)
- [Security and limitations](#security-and-limitations)
- [Roadmap](#roadmap)
- [Technical references](#technical-references)

## Overview

Caregivers must balance available groceries, dietary preferences, preparation effort and meal variety. A general-purpose LLM can produce plausible recipes, but it may invent ingredients, repeat meals, combine incompatible foods or recommend inappropriate preparation methods.

CookPlate addresses this by separating **reasoning from enforcement**. AI workers adapt recognizable recipe templates; software controls inventory binding, persistence, validation and scheduling. An independent review stage and bounded correction loop provide additional checks before recipes reach the weekly plan.

The intended workflow is:

1. Photograph groceries or manually enter available foods.
2. Confirm recognition results and save the kitchen inventory.
3. Specify servings and non-identifying dietary preferences or restrictions.
4. Retrieve compatible culinary templates and generate candidate recipes.
5. Validate, review and revise candidates before scheduling them.
6. Review the seven-day plan, preparation instructions and future grocery suggestions.
7. Rate recipes to inform later planning runs.

The system targets five daily slots: breakfast, morning snack, lunch, afternoon snack and dinner (35 weekly slots). Missing slots are explicitly flagged rather than filled with fabricated ingredients or unreviewed recipes.

## Features and scope

| Capability | Implementation |
| --- | --- |
| Grocery recognition | Vision model; caregiver confirmation required |
| Persistent inventory | Neon PostgreSQL; quantities optional, availability tracked |
| Recipe grounding | 72 original culinary templates, semantic ranking and exact role binding |
| Multi-agent workflow | LangGraph nodes with three concurrent category workers |
| Structured generation | Pydantic schemas and LangChain structured outputs |
| Review and correction | Deterministic checks, independent LLM review, two regular rounds and one optional inventory pass |
| Weekly scheduling | Greedy scoring for diversity, preferences and stovetop budget |
| MCP | Private stdio server and client using the Python SDK |
| Memory | Graph checkpoints, recipe embeddings, historical plans and ratings |
| Grocery suggestions | Separate future-purchase recommendations |
| Resident records / clinical monitoring | Not implemented |
| Automated cooking / robotics | Not implemented |

## Architecture

```mermaid
flowchart TD
    UI[Next.js caregiver workspace] --> Proxy[Next.js API proxy]
    Proxy --> API[FastAPI]
    API --> Vision[Food recognition]
    API --> DB[(Neon PostgreSQL)]
    API --> R
    subgraph Graph[LangGraph planning workflow]
      R[Retrieval agent] --> C[Recipe agent]
      C --> B[Breakfast worker]
      C --> S[Snack worker]
      C --> M[Main meal worker]
      B --> V[Deterministic validation]
      S --> V
      M --> V
      V --> E[Independent review]
      E --> D{Revision needed and budget left?}
      D -->|Yes| C
      D -->|No| O[Weekly optimizer]
      O --> I{Inventory coverage}
      I -->|Target missing foods once| C
      I -->|Finish| G[Grocery agent]
    end
    R --> MCP[MCP client / private stdio server]
    MCP --> DB
    Graph -. checkpoints .-> DB
    G --> API
```

The three category workers are concurrent coroutines inside the recipe node, not separately deployed services or autonomous agents with unrestricted tool access. The graph controls the sequence and revision budget. The API owns writes to inventory, plans and feedback; the MCP tools expose read-oriented kitchen context, with recipe retrieval also updating missing embeddings internally.

## Agent orchestration

| Component | Inputs | Outputs / responsibility |
| --- | --- | --- |
| Food recognition service | 1–6 grocery images | Proposed food names and quantities |
| `retrieval_agent` | Inventory snapshot | Bound candidates, retrieval mode, caregiver ratings |
| `recipe_agent` | Candidates, servings, restrictions, review feedback | Structured recipes from breakfast, snack and main-meal workers |
| `review_agent` | Proposals and inventory | Accepted recipes, rejection feedback, revision count |
| `weekly_optimizer` | Accepted recipes and ratings | Seven days of meal slots |
| `inventory_coverage` | Scheduled ingredients and inventory | Unused foods and targeted recipe requests |
| `grocery_agent` | Inventory, restrictions, scheduled meals | Future grocery suggestions |

### Execution and review

- A unique plan ID is used as the LangGraph thread ID.
- Retrieval loads recipe candidates and preference memory concurrently through MCP.
- Each category worker receives up to 12 candidates per regular round in concurrent batches of up to six. Only unanswered keys get one smaller retry within the same 100-second worker deadline. Explicit skips are preserved. Flattened recipe fields still require full validation. Batch selection favors foods not already covered. The chef is asked to return a recipe or a skip code per candidate. Missing answers are recorded as unreported, separately from explicit skips and provider failures.
- After scheduling, the coverage agent compares scheduled ingredient IDs against available inventory. With time remaining, one extra pass requests up to eight candidates for categories with open slots, even when all inventory items were used, or six for other categories with unused foods. All new recipes pass the same validators and independent review. The previous schedule wins unless the revision fills more slots or covers more items at equal slot count. Explicit chef skips are excluded from retries. Coverage is a preference, not a guarantee that every product can be safely used.
- Deterministic checks enforce candidate identity, exact ingredient-ID sets, nonempty amounts, expected category and existing meal/dietary validators.
- An independent LLM reviewer evaluates candidates in batches of up to eight. Missing or negative verdicts do not qualify a candidate for scheduling.
- Accepted candidates survive revision. The graph may perform a second generation/review round when a category has fewer distinct approved names than weekly slots and unused or rejected candidates remain. Previously unseen candidates take priority.
- The optimizer schedules accepted candidates only; missing slots remain explicit.
- The grocery agent cannot modify the scheduled recipes.

```mermaid
stateDiagram-v2
    [*] --> Retrieve
    Retrieve --> Generate
    Generate --> ValidateAndReview
    ValidateAndReview --> Generate: feedback / insufficient candidates; round budget left
    ValidateAndReview --> Schedule: revision complete
    Schedule --> Coverage
    Coverage --> Generate: one optional targeted pass
    Coverage --> Groceries: done
    Groceries --> [*]
```

This is a controlled evaluator–optimizer workflow. Transformer **self-attention** belongs to the hosted model; CookPlate does not implement a new attention layer or train model weights. Application-level self-review is implemented through structured evaluator feedback.

## Retrieval-augmented generation

The recipe catalog is a small, original culinary knowledge base, not a collection of clinically approved recipes. Each template has an ID, category, title, required ingredient roles and suggested appliance. Example templates include scrambled eggs, waffles and yogurt, fruit snacks, chicken and vegetables, and beans and rice.

### Retrieval pipeline

1. Read catalog records from `cp_recipes`.
2. Generate missing 1,536-dimensional embeddings with `text-embedding-3-small`.
3. Embed an inventory-based query and rank recipes by pgvector cosine distance (`<=>`).
4. Match each required ingredient role to confirmed stock using alias patterns.
5. Produce up to eight distinct-ID bindings per template; exclude templates without a complete binding.
6. Pass bounded, category-specific candidate sets to the recipe workers.
7. Validate generated ingredient IDs against the exact selected binding.

If embedding generation or vector ranking fails, retrieval falls back to catalog matching. The current catalog is small and ranking is exhaustive; no approximate-nearest-neighbor index or external recipe ingestion pipeline is implemented.

Example: eggs and waffles in stock can support a scrambled egg template, but eggs and toast cannot be bound without bread. Semantic similarity does not authorize missing ingredients. Potable water is allowed by the recipe prompt for preparation. Grocery suggestions do not become inventory automatically.

**Extending the catalog:** add stable template IDs and appropriate role aliases in `backend/app/data/catalog.py`. Startup inserts new IDs without overwriting existing rows. Updating an existing template requires an explicit database update and embedding invalidation/rebuild; no migration or catalog versioning CLI is provided.

## Model Context Protocol

MCP standardizes access to kitchen context independently of graph orchestration. The application starts a private Python subprocess (`python -m app.mcp_server`) through the SDK's stdio transport, initializes a `ClientSession` and invokes tools with `call_tool`. No separate HTTP MCP server is required.

| Tool | Arguments | Result |
| --- | --- | --- |
| `inventory` | None | Persisted inventory rows |
| `recipe_search` | `stock: list[dict]` | Bound candidates and retrieval mode |
| `preference_memory` | None | Recent caregiver meal ratings |

The retrieval node invokes `recipe_search` and `preference_memory`; `inventory` is exposed but not invoked by that node because the API supplies the run snapshot. Each tool call currently opens its own subprocess/session and database pool. This is straightforward for local development but adds overhead. MCP is not a replacement for LangGraph and is not a public or authenticated service in this version.

## Memory and feedback

| Memory type | Storage | Use |
| --- | --- | --- |
| Working memory | LangGraph state | Inventory, candidates, proposals, verdicts and revision state |
| Execution memory | PostgreSQL checkpoint tables | Persist graph state by thread ID |
| Semantic memory | `cp_recipes.embedding` | Recipe retrieval |
| Historical memory | `cp_plans` JSONB | Store generated plans and inventory snapshots |
| Preference memory | `cp_feedback` | Retrieve up to 200 ratings ordered by plan creation time |

The recipe dialog supports like/dislike feedback. The API verifies that the named draft meal exists in the referenced plan and upserts a rating keyed by plan ID and meal name. The scheduler currently penalizes recipe names appearing in negative feedback; positive ratings are stored but do not receive an explicit score bonus. Conflicting ratings are not resolved by recency or resident identity.

This is preference adaptation, not model retraining. Historical plans are stored but are not retrieved as prior-week variety context by the graph. Checkpoints are persisted, but interrupted jobs are not automatically resumed. Feedback cannot override failed recipe validation.

## Weekly scheduling

Retrieval checks up to 30 recent saved plans for draft mains matching a current template and the exact available ingredient names. Matching recipes are rebound to current inventory and must pass validation and independent review for the requested servings and dietary restrictions before scheduling.

The scheduler selects breakfast and jointly chooses each day's snack and main pairs. It prioritizes coverage and caregiver preferences, avoids within-day duplicates, balances meal use and tracks unordered pairs across the week. Swapping lunch and dinner does not count as a new pairing. It also considers yesterday's meals, template and ingredient use, and slot rotation. Before scheduling, lunch and dinner pairs are checked for shared inventory foods, recognized proteins, dish names and common sides such as potatoes, rice or peas. The second recipe round prioritizes complementary mains. Snack selection prefers different ingredients from breakfast and the other snack when available. Protein matching uses ingredient names, meal names and catalog roles. If a saved dinner conflicts with lunch, the displayed dinner needs an alternative. Both lunch and dinner exclude the previous day’s main dishes, recognized proteins, sides and shared inventory foods. The planner computes how many slots can be filled across the remaining week before scoring variety. It can repeat approved meals after a day off and looks for two alternating pairs during recipe selection. The same exclusion applies when displaying saved plans. The weekly stovetop cap is five meals. Limited approved choices can still require repeats.

This is a greedy heuristic, not a global constraint solver. It does not guarantee five unique breakfasts, nutritional balance, adequate inventory quantities or all 35 slots. Repetition is permitted when the candidate pool is small. Lunch and dinner share the main-meal pool; both snacks share the snack pool.

## Persistence and data model

Neon PostgreSQL is the application source of truth. Psycopg uses an async connection pool (1–5 connections per application pool); LangGraph uses `AsyncPostgresSaver` with the direct connection URL. Startup creates tables and enables pgvector. Use a fresh database for this prototype.

```mermaid
erDiagram
    CP_INVENTORY {
      text id PK
      text name
      text quantity
      boolean available
    }
    CP_RECIPES {
      text id PK
      text category
      text title
      jsonb roles
      text appliance
      vector embedding
    }
    CP_PLANS {
      text id PK
      timestamptz created_at
      jsonb inventory
      jsonb plan
    }
    CP_FEEDBACK {
      text plan_id PK,FK
      text meal_name PK
      boolean liked
    }
    CP_PLANS ||--o{ CP_FEEDBACK : receives
```

Inventory IDs are deterministic UUIDs derived from normalized food names. Inventory replacement marks existing rows unavailable and upserts submitted items inside a transaction protected by an advisory lock. Explicit zero/out-of-stock markers exclude items; unknown or blank quantities are accepted. There is no stock depletion. The latest-plan endpoint matches the current available inventory snapshot, not the current dietary settings or serving count. LangGraph manages its own checkpoint tables, omitted from the ER diagram.

## Technology stack

| Layer | Technology |
| --- | --- |
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS 4, Lucide |
| API | FastAPI, Uvicorn, Pydantic 2 |
| AI | LangChain, LangGraph, OpenAI chat and vision |
| Embeddings | OpenAI `text-embedding-3-small` |
| Tools | MCP Python SDK v1 (`>=1.12,<2`) |
| Database | Neon PostgreSQL, pgvector, Psycopg 3 |
| Checkpoints | `langgraph-checkpoint-postgres` |
| Tooling | uv, npm, pytest |

## Getting started

### Prerequisites

- Python 3.11+ and [uv](https://docs.astral.sh/uv/).
- Node.js 20.9+ (a supported LTS release recommended) and npm.
- A [Neon](https://console.neon.tech/) project with pooled and direct connection URLs.
- An OpenAI API key with access to the configured chat/vision model and embedding model.

### 1. Open the project

```bash
git clone https://github.com/Shelton-beep/cookplate-ai-v3-mcp.git
cd cookplate-ai-v3-mcp
```

For an existing checkout, keep your current environment file and restart the backend after updating. Startup adds missing recipe templates without replacing existing ones.

### 2. Configure the backend

```bash
cd backend
cp -n .env.example .env
```

Edit `backend/.env`:

```dotenv
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4.1-mini
DATABASE_URL=postgresql://USER:PASSWORD@HOST-pooler/DB?sslmode=require
DIRECT_DATABASE_URL=postgresql://USER:PASSWORD@HOST/DB?sslmode=require
```

Use the exact URLs from Neon Connect, including any required query parameters. Never commit `.env` or share actual credentials. The default model is configurable; verify that your project can access it.

### 3. Start the backend

```bash
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Startup initializes the database, catalog and checkpoint schema. Run from the backend directory so the MCP subprocess can import `app.mcp_server`.

```bash
curl http://127.0.0.1:8000/health
```

Expected response: `{"status":"ok","version":"3.0.0"}`. Interactive API documentation: <http://127.0.0.1:8000/docs>. Health is a basic process endpoint, not a comprehensive dependency probe.

### 4. Start the frontend

In a separate terminal from the repository root:

```bash
cd frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open <http://localhost:3000>. The Next.js API proxy defaults to `http://127.0.0.1:8000`. If necessary, set `BACKEND_URL` in `frontend/.env.local` and restart Next.js.

### 5. Generate a plan

Scan or enter foods, confirm and save inventory, enter servings and generic dietary restrictions, then generate. Review recipes and rate them in the recipe dialog. The UI loads saved inventory and the latest matching plan on startup.

## API reference

Base URL: `http://127.0.0.1:8000`. JSON requests use `Content-Type: application/json` unless noted.

| Method | Route | Description |
| --- | --- | --- |
| GET | `/`, `/health` | Basic health/version |
| POST | `/scan` | Multipart `files` (1–6 images, max 8 MiB each) |
| GET | `/inventory` | All persisted inventory rows, including unavailable items |
| PUT | `/inventory` | Replace available inventory with submitted food list (max 100) |
| POST | `/plan` | Run once or join an identical active request. Add `?background=true` for a 202 response with job and matches fields. Different input during an active run returns 202 with matches=false and is not queued. |
| GET | `/plan/status` | Discover active work. Add `?job=…` to retrieve the latest snapshot, including the final result until the next run. |
| GET | `/plan/events?job=…` | Server-sent snapshots of planning stages, followed by the final caregiver view or a failure code. |
| GET | `/plans/latest` | Latest plan matching available inventory, or `null` |
| POST | `/feedback` | Upsert a like/dislike for an existing draft meal |

### Accounts and kitchens

Open http://localhost:3000 in a passkey-capable browser. Choose **Try the demo** for an interactive sample week. Demo changes stay in the browser and the demo has no access to private kitchens or AI generation.

Register a handle with a passkey to get a private kitchen. In **Account & team**, add a backup passkey on a second device within ten minutes of signing in. Losing every passkey can permanently lock you out. There is no email reset. Sessions expire after 30 minutes of inactivity or 12 hours total.

Create an organization to become its owner. Each member registers their own account and shares their account ID privately. Verify their identity independently before sending an invitation. Handles and organization names are self-selected. The recipient can accept or decline in **Account & team** within 48 hours. Use the kitchen switcher to change context.

- Viewers can read the shared kitchen.
- Caregivers can also edit inventory, scan, plan and give feedback.
- Admins can also manage caregivers and viewers.
- Owners can also manage admins.

Kitchen API requests require a session cookie and `?space=<workspace UUID>`. The browser proxy forwards same-origin writes with `X-CookPlate: 1`. Use the signed-in UI for writes. Missing sessions return 401 and insufficient permissions return 403.

### Bringing back an existing kitchen

Startup adds access tables and workspace columns. Older inventory and plans remain unassigned and hidden until a trusted database operator assigns them. Feedback follows its plan. Back up the database and verify that all unassigned records belong to one kitchen. Register the intended owner and keep their personal kitchen empty until the transfer completes. From the backend directory, replace both placeholders and review the counts before confirming.

```bash
uv run python -m app.assign_legacy ACCOUNT_UUID HANDLE
uv run python -m app.assign_legacy ACCOUNT_UUID HANDLE --confirm
```

The `quantity` field is a required string in the current API schema but its value may be empty. Planning requires 1–100 foods, 1–12 servings and at most 1,000 characters of restrictions.

Both new and saved plans return `id` for feedback, `status`, `days` and `groceries`. A complete week has 35 meals. A partial week marks missing meals as `unplanned` so caregivers can arrange alternatives. A failed plan returns empty lists. Recipe instructions and safety guidance remain visible. Retrieval details and review counts stay in backend logs.

GitHub Actions runs backend tests and a production frontend build on pull requests to main and after merges. The backend job starts disposable PostgreSQL 16 to test workspace boundaries, role enforcement and legacy transfers. CI requires no Neon or model credentials.

Common errors: 400 invalid scan; 404 unknown feedback meal; 423 inventory locked during planning; 413 oversized image; 422 invalid input or no available stock; 502 planning/provider failure; 504 planning deadline exceeded. The frontend proxy can return 503 if the backend is unreachable or times out.

## Repository structure

```text
backend/
├── app/
│   ├── agents/
│   │   ├── graph.py          # orchestration, workers and review
│   │   ├── coverage.py       # batch selection and weekly inventory review
│   │   ├── history.py        # saved recipes matched to current stock
│   │   ├── proteins.py       # protein-source recognition
│   │   ├── variety.py        # lunch and dinner compatibility
│   │   ├── matching.py       # role-to-inventory binding
│   │   ├── retrieval.py      # embeddings and ranking
│   │   └── scheduler.py      # deterministic weekly scheduling
│   ├── data/catalog.py       # original recipe templates and aliases
│   ├── prompts/              # scan and legacy planning prompts
│   ├── schemas/              # Pydantic contracts
│   ├── services/             # provider, vision, rendering and helpers
│   ├── validators/           # deterministic checks
│   ├── db.py                 # schema and persistence
│   ├── mcp_client.py          # protocol client
│   ├── mcp_server.py          # private stdio tools
│   └── main.py               # API and lifecycle
├── tests/
├── .env.example
└── pyproject.toml
frontend/
├── app/
│   ├── api/[...path]/route.ts # allowlisted backend proxy
│   ├── page.tsx              # caregiver workspace
│   └── layout.tsx
├── components/              # reusable screens, pagination and progress
├── hooks/useKitchen.ts      # kitchen state, live events and reconnects
├── public/harvest.svg       # dashboard illustration
└── package.json
README.md
```

The active V3 graph uses prompts embedded in `agents/graph.py`. Some V2 helpers and prompts remain in the repository and are not on the active planning path.

## Testing and evaluation

```bash
cd backend
uv sync
uv run python -m pytest -q
uv run python -m compileall -q app
```

```bash
cd ../frontend
npm run build
```

[CookPlate CI](https://github.com/Shelton-beep/cookplate-ai-v3-mcp/actions/workflows/ci.yml) runs on pull requests to `main`, pushes to `main` and manual dispatch. It runs pytest with Python 3.12 and the production Next.js build with Node.js 24. Both jobs use committed lockfiles.

The suite covers inventory matching, recipe validation, approval, daily variety, unused foods, reconnects and saved plans. The automated checks use simulated providers and database responses. Live model generation and Neon connectivity require separate integration checks with a test kitchen.

### Recommended integration checks

| Scenario | Expected outcome |
| --- | --- |
| Inventory save and restart | Available foods persist |
| Missing required ingredient | Template cannot bind |
| Out-of-stock product | Excluded from run snapshot |
| Recipe introduces extra inventory ID | Rejected |
| Reviewer rejects a candidate | Not scheduled unless corrected and reviewed again |
| Embedding service unavailable | Catalog fallback when possible |
| Limited eligible recipes | Repetition or explicit unplanned slots |
| Concurrent plan request | Second request rejected within the same API process |
| Feedback submission | Rating persists and negative preference influences scheduling |

### Proposed evaluation metrics (not measured yet)

Track inventory-grounding accuracy, inappropriate meal-category rate, reviewer rejection rate, correction success, slot coverage, unique recipes per category, consecutive ingredient overlap, caregiver acceptance, latency (p50/p95), token usage and cost per plan. Use a versioned synthetic test dataset with known inventory and expected outcomes. Include sparse inventories, ambiguous package names, allergy exclusions and provider failures. Human review is essential; automated scores are not clinical validation.

## Troubleshooting

| Symptom | Checks / action |
| --- | --- |
| Backend fails at startup | Verify Neon URLs, TLS, credentials, network and schema permissions |
| `403` from OpenAI | Check API project model access and billing configuration |
| MCP tool failure | Start from `backend/`, verify `uv sync`, inspect backend logs and subprocess import errors |
| Embedding fallback | Check embedding model access; catalog matching can still operate |
| `423` | Save inventory edits after the active plan finishes. |
| `502` / `504` | Inspect backend logs; provider or graph deadline may have failed |
| No meals in a category | Check catalog coverage, inventory role aliases, restrictions and review failures |
| Repeated meals | Candidate pool may be small; expand appropriate catalog coverage |
| Frontend cannot connect | Verify both local servers, ports and `BACKEND_URL` |
| Old inventory missing | V2 local browser data requires manual re-entry |

The chat model timeout is 85 seconds with no SDK retries configured; graph-level structured calls have a 100-second limit. The planning endpoint has a 480-second global deadline and the proxy a 500-second timeout. These are upper bounds, not expected latency. Use a single API worker. The active job lives in memory and survives browser disconnects, but a backend restart interrupts it. The page reconnects after refresh and falls back to polling if streaming stalls.

## Security and limitations

- For deployment set `COOKPLATE_ORIGIN` to the same exact HTTPS origin on both services before building and running, without a trailing slash. Passkeys are domain-bound. Keep FastAPI private behind Next.js. Use one API worker while job state is in memory.
- Rate-limit public traffic per client at a trusted edge, especially registration and AI routes. Registration is open. Protect session cookies from logs and caches. Review access audit events and restrict database privileges.
- To exercise the integration test, set `COOKPLATE_TEST_DSN` to a disposable local PostgreSQL database with schema creation privileges and run `uv run pytest` from backend. The test uses a temporary schema.
- Do not enter PHI, resident identifiers or actual clinical records. Inventory images and planning inputs may be sent to the configured model provider; checkpoints and plans persist in Neon.
- Protect credentials, database access and logs. Add appropriate ignore rules before publishing source; never commit `.env`, `.venv`, `node_modules` or generated build directories.
- Prompt instructions and keyword checks are imperfect defenses against prompt injection, ambiguous food names and invented free-text ingredients.
- No verified nutrient database, macro calculation, allergy certification, texture validation or clinical approval workflow exists. The LLM reviewer is fallible.
- Package directions, actual stock, safe temperatures, portion sizes and individual dietary requirements must be verified by caregivers and the care team.
- The 72 templates are not a comprehensive recipe corpus. Role aliases can match ambiguous products, and template appliance hints are not authoritative manufacturer instructions.
- No durable job queue, automatic checkpoint resume, production migration strategy, audit policy, retention/deletion workflow or distributed lock is implemented.
- No license file is included in the supplied source; select an appropriate license before public distribution.

## Roadmap

| Phase | Proposed work |
| --- | --- |
| V3 hardening | Live integration tests, structured tracing, dependency locks, catalog coverage and regression evaluation |
| Recipe intelligence | Reviewed recipe corpus, nutrition sources, stronger product classification and hybrid retrieval |
| Scheduling | Constraint optimization, cross-week diversity, batch cooking and explicit caregiver preferences |
| Secure multi-home platform | Independent authorization review, managed migrations, audit retention and data governance |
| Resident-aware planning | Clinician-approved dietary requirements, shared meal planning and human approval gates |
| Dynamic adaptation | Care-team-approved responses to observations; no autonomous medical decisions |
| Kitchen integration | Controlled smart appliance/MCP integrations with human confirmation and physical safety controls |

## Technical references

- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) — graph state and checkpoints.
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) — client/server protocol; this project deliberately uses the v1 API.
- [Neon connection pooling](https://neon.com/docs/connect/connection-pooling) — pooled versus direct database connections.
- [pgvector](https://github.com/pgvector/pgvector) — vector storage and similarity operators.
- [OpenAI Agents SDK MCP documentation](https://openai.github.io/openai-agents-python/mcp/) — additional architectural reference; CookPlate does not depend on that SDK.
- [FastAPI documentation](https://fastapi.tiangolo.com/) and [Next.js documentation](https://nextjs.org/docs).

---

**CookPlate AI** — a research foundation for grounded, feedback-driven kitchen planning. Human oversight remains essential.
