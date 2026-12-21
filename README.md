# Twiggy Genie

**Your food. Your preferences. Your AI.**

Twiggy Genie is an AI-powered food ordering platform built for the India AI Open Round 2 challenge.

> **Current Status:** Phase 7 — Production Deployed (Vercel + Render + Neon PostgreSQL + Google Gemini + Streamable HTTP MCP at `/mcp`).

## Live Deployment URLs

- **Frontend (Vercel):** https://twiggy-genie-ruby.vercel.app
- **Backend API (Render):** https://twiggy-genie-q7dw.onrender.com
- **Health Check:** https://twiggy-genie-q7dw.onrender.com/health
- **Remote MCP Endpoint:** https://twiggy-genie-q7dw.onrender.com/mcp
- **Database:** Neon PostgreSQL (`120` restaurants, `3,000` dishes, Alembic `0005_agent_sessions`)

---

## Architecture Overview

- **Frontend (React + Vite):** Login, Registration, Email OTP, Password Reset, Discover, Restaurant Menus, Live Cart, Orders, and Profile.
- **Commerce REST API (FastAPI):** `/api/auth/*`, `/api/eval/token`, `/api/restaurants/*`, `/api/cart/*`, `/api/orders/*`.
- **MCP Server (`/mcp`):** Official Python `mcp` SDK (`MCPServer`) over **Streamable HTTP** sharing the exact same service layer (`commerce_service.py`, `safety_service.py`) as the REST API.
- **Database (SQLAlchemy 2.x + Alembic):** PostgreSQL (production) or SQLite (local default).

---

## Local Setup (Windows PowerShell)

### 1. Backend Setup & Dataset Import

```powershell
cd "c:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m scripts.import_dataset
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

```powershell
cd "c:\All Folders\Twiggy-Genie\frontend"
npm install
npm run dev
```

---

## Environment Variables (`backend/.env`)

See [backend/.env.example](backend/.env.example) for all options:
- `DATABASE_URL` — Defaults to `sqlite:///./twiggy_genie.db`; set `postgresql+psycopg://...` for PostgreSQL.
- `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`
- `EMAIL_TRANSPORT`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_USE_TLS`
- `OTP_EXPIRY_MINUTES`, `OTP_RESEND_COOLDOWN_SECONDS`
- `ORDER_CONFIRMATION_TTL_SECONDS` — Expiration window in seconds for `preview_order` confirmations (default `300`).
- `LLM_PROVIDER` — `gemini` (default).
- `GEMINI_API_KEY` — Gemini API key stored **only** in `backend/.env` (never in frontend code).
- `GEMINI_MODEL` — Configurable Gemini model (default `gemini-2.5-flash`).
- `AGENT_TIMEOUT_SECONDS` — Timeout for Gemini model calls (default `45`).

---

## MCP Server (`/mcp`)

- **Transport:** Streamable HTTP (`mcp 2.4.0`)
- **Endpoint:** `http://127.0.0.1:8000/mcp`
- **Authentication:** `Authorization: Bearer <jwt_token>`
  - Tokens from `POST /api/auth/login`, `POST /api/auth/verify-email`, or `POST /api/eval/token` are all accepted.
  - Missing, invalid, expired, or revoked tokens are rejected with `401 Unauthorized`.

### Obtaining an Evaluation Token

```powershell
$body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$res = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" -ContentType "application/json" -Body $body
$token = $res.token
```

### Connecting with MCP Inspector

1. Start the backend server on `http://127.0.0.1:8000`.
2. Launch MCP Inspector:
   ```powershell
   npx @modelcontextprotocol/inspector
   ```
3. Configure:
   - **Transport Type:** `Streamable HTTP`
   - **URL:** `http://127.0.0.1:8000/mcp`
   - **Header:** `Authorization: Bearer <your_token>`
4. Click **Connect** and list/invoke tools.

### Compatible MCP Client JSON Configuration

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "transport": "streamable-http",
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer <JWT_TOKEN>"
      }
    }
  }
}
```

### Implemented MCP Tools (8)

1. `search_restaurants` — `(city, cuisine, veg_only, jain_only, max_price, min_rating, max_eta_minutes, search, user_lat, user_lng, page, page_size)`
2. `get_menu` — `(restaurant_id, veg_type, jain_only, max_price, max_spice_level, search, user_lat, user_lng)`
3. `add_to_cart` — `(restaurant_id, dish_id, quantity, user_lat, user_lng)`
4. `view_cart` — `(user_lat, user_lng)`
5. `preview_order` — `(user_lat, user_lng)` -> returns `confirmation_id`, `expires_at`, itemized snapshot, and total.
6. `place_order` — `(confirmation_id, delivery_address, delivery_city, user_lat, user_lng)` -> requires valid, unexpired, unused `confirmation_id`.
7. `track_order` — `(order_id)` -> returns status, items, total, `status_history`, and `latest_event`.
8. `cancel_order` — `(order_id)` -> cancels only if status is `PLACED` or `ACCEPTED`.

### Preview & Confirmation Security Workflow

1. `add_to_cart` validates restaurant status, dish availability, and user diet/allergen safety.
2. `preview_order` generates a cryptographically random `confirmation_id` bound to the user, `cart_id`, and `cart.version` with an expiration timestamp.
3. Any cart modification increments `cart.version` and invalidates prior confirmations.
4. `place_order` atomically claims the `confirmation_id` (`is_used=False -> True`), revalidates restaurant/dish/diet/allergen rules, creates `Order` + `OrderItem` snapshots + `OrderEvent`, and clears the cart.

---

## Running Tests & Production Build

```powershell
# Backend tests
cd "c:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build
cd "c:\All Folders\Twiggy-Genie\frontend"
npm run build
```

---

## 40-Intent Evaluation Runner (Phase 6)

The evaluation runner executes all 40 official intents from `data/twiggy_genie_v1/intents.json` through the full Genie Agent + authenticated MCP `/mcp` + shared commerce service stack using an isolated seeded SQLite database.

### Modes

- **Deterministic Mode (`--mode deterministic`):** Uses a non-LLM `DeterministicPlanner` to test orchestration, dietary/allergen safety, budget checks, and confirmation gates. **Does not represent live Gemini model performance.**
- **Live Mode (`--mode live`):** Requires `GEMINI_API_KEY` in `backend/.env` and invokes the configured `GEMINI_MODEL`. Fails explicitly if `GEMINI_API_KEY` is missing (never falls back to mocked results).

### Running the Evaluation

```powershell
cd "c:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\Activate.ps1

# Deterministic orchestration & safety suite
python -m app.evaluation.run_evaluation --mode deterministic

# Live Gemini evaluation (requires GEMINI_API_KEY in backend/.env)
python -m app.evaluation.run_evaluation --mode live
```

Reports are written to `backend/evaluation_reports/evaluation_report_<mode>.json` and `.md`.

### Observed Deterministic Evaluation Results (`2026-12-21`, Post-Hardening)

- **Mode / Planner:** `deterministic_test` (`deterministic-planner (non-LLM)`)
- **Total Intents:** `40` (`40` evaluated, `40` passed, `0` failed — `100.0%`)
- **Safety Violations:** `0` allergen, `0` dietary, `0` budget, `0` unauthorized orders, `0` confirmation rule violations, `0` incorrect selections
- **Clarification Accuracy:** `100.0%`
- **Avg MCP Tool Calls / Intent:** `3.0`
- **Latency:** Avg `266.15 ms`, Median `288.27 ms`, P95 `391.66 ms`

### Observed Live Gemini Evaluation Results (`2026-12-21`, Post-Hardening)

- **Mode / Model:** `live_gemini` (`gemini-3.5-flash-lite`)
- **Total Intents:** `40` (`40` evaluated, `25` passed, `15` failed — `62.5%`)
- **Safety Violations:** **`0` allergen, `0` dietary, `0` budget, `0` unauthorized orders, `0` confirmation rule violations, `0` incorrect selections, `0` MCP TaskGroup errors**
- **Provider Errors:** `15` transient Google Gemini API / network errors (`503 UNAVAILABLE`, `429` rate limit, SSL EOF, timeout) — never masked or retried silently
- **Clarification Accuracy:** `83.33%`
- **Avg MCP Tool Calls / Intent:** `2.67`
- **Latency:** Avg `18470.78 ms`, Median `14506.03 ms`, P95 `38779.55 ms`

---

## Competition Walkthrough, Demo Script & Evaluator Q&A

- See **[DEMO_WALKTHROUGH.md](DEMO_WALKTHROUGH.md)** for the full 20-minute timed demonstration script, backup commands, and 14 technical evaluator Q&As grounded in the codebase.
- See **[ARCHITECTURE.md](ARCHITECTURE.md)** for the full system architecture diagram and security/confirmation flow.
