# Twiggy Genie

**Your food. Your preferences. Your AI.**

Twiggy Genie is an AI-powered food ordering platform built for the India AI Open Round 2 challenge. It enables users to discover restaurants, receive personalized food recommendations, manage their carts, and securely place and track food orders through natural-language conversations with an AI assistant. Powered by Google Gemini and the Model Context Protocol (MCP), Twiggy Genie connects conversational AI with real food-commerce operations through authenticated and typed tools.

**Live Application:** [Open Twiggy Genie](https://twiggy-genie-ruby.vercel.app)

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Project Objective](#project-objective)
- [Real-World Use Case](#real-world-use-case)
- [Key Features](#key-features)
- [Live Application](#live-application)
- [System Architecture](#system-architecture)
- [Official Dataset](#official-dataset)
- [MCP Server Integration](#mcp-server-integration)
- [Order Confirmation and Security](#order-confirmation-and-security)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Local Setup — Windows PowerShell](#local-setup--windows-powershell)
- [Environment Variables](#environment-variables)
- [Running Tests](#running-tests)
- [Evaluation Framework](#evaluation-framework)
- [MCP Inspector — Local Testing](#mcp-inspector--local-testing)
- [Database Structure](#database-structure)
- [User Workflow](#user-workflow)
- [Screenshots](#screenshots)
- [Future Improvements](#future-improvements)

---

## Problem Statement

Traditional food ordering applications require users to manually search restaurants, browse menus, compare dishes, check dietary preferences, calculate costs, and manage orders. Users with specific dietary restrictions, allergies, and budgets may find this process difficult.

Twiggy Genie simplifies this process through conversational AI. Users can describe what they want in natural language, and the AI assistant interacts with the food-ordering backend to perform the required operations.

---

## Project Objective

To build an AI-powered conversational food ordering platform that allows users to discover restaurants, receive personalized recommendations, and securely order food using natural-language interaction. The system uses the Model Context Protocol (MCP) to connect AI assistants with structured, authenticated food-commerce operations.

---

## Real-World Use Case

> **Note:** The following scenario is illustrative of the system workflow, not a claim about a specific live customer transaction.

**User:**
> *"I want vegetarian food in Chennai under ₹350. I am allergic to peanuts. Recommend something spicy."*

**Twiggy Genie:**
1. Searches suitable open restaurants in Chennai.
2. Filters vegetarian dishes matching spice preferences.
3. Checks available allergen metadata to exclude peanut-containing or unverified dishes.
4. Enforces the ₹350 budget against the **complete payable amount** (dish subtotal + delivery fee + taxes).
5. Recommends suitable dishes and adds selected items to the user's cart.
6. Calculates the complete payable total and displays an order preview with a single-use `confirmation_id`.
7. Waits for explicit user approval in a separate message before placing and tracking the order.

---

## Key Features

### AI-Powered Ordering
- Natural-language food ordering via SSE streaming.
- Conversational restaurant discovery and personalized dish recommendations.
- Multi-turn conversation memory persisted in user-scoped sessions.
- Google Gemini function/tool calling with live tool-execution traces.

### Restaurant Discovery
- Search restaurants by city and keywords.
- Filter by cuisine, vegetarian, and Jain-friendly options.
- Price-band and rating filtering.
- ETA-based filtering when user location coordinates are provided.

### Dietary and Safety Controls
- Supports `veg`, `nonveg`, `jain`, and `eggetarian` preferences.
- Allergen-aware filtering (including alias normalization such as `peanuts` → `peanut`, `tree nuts` → `tree_nut`).
- Backend-enforced dietary and allergen checks (unknown `allergens=None` metadata is never assumed safe).
- Complete payable budget enforcement (`subtotal + ₹35 delivery fee + 5% taxes`).
- Prompt-injection protection treating untrusted restaurant descriptions strictly as data.

### Cart and Ordering
- Add dishes to cart, update item quantities, and remove items.
- Backend calculation of item subtotal, taxes, and delivery charges.
- Single-use, expiring order previews (`confirmation_id`).
- Explicit user confirmation gate before order placement.
- Order history, status timeline (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`), and cancellation for eligible statuses (`PLACED`, `ACCEPTED`).

### Authentication
- User registration with 6-digit Email OTP verification.
- Login, logout, and OTP-based password reset.
- JWT-based authentication with token-version invalidation.
- User-specific profiles, carts, orders, confirmations, and chat sessions.

---

## Live Application

**Live Application:** [Open Twiggy Genie](https://twiggy-genie-ruby.vercel.app)

Explore the deployed application and experience AI-powered restaurant discovery, personalized recommendations, and conversational food ordering.

---

## System Architecture

Both REST API routes and the MCP server share the exact same commerce and safety service layer (`commerce_service.py` and `safety_service.py`), ensuring consistent validation and zero duplicated business logic.

- **Frontend:** React, Vite, JavaScript, React Router, Lucide React, Custom CSS
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy 2.x
- **AI:** Google Gemini (`google-genai`), Gemini function/tool calling, multi-turn conversation
- **MCP:** Official Python MCP SDK (`MCPServer`), Streamable HTTP transport, Bearer JWT authentication, 8 typed tools
- **Database:** PostgreSQL in production (Neon), SQLite for local development where configured, SQLAlchemy ORM, Alembic migrations
- **Deployment:** Vercel (frontend), Render (backend), Neon (PostgreSQL)

```mermaid
flowchart TD
    U[User] --> FE[React Frontend - Vite]
    FE -->|HTTPS REST / SSE + JWT| API[FastAPI Backend]
    API --> REST[Commerce & Auth REST Routers]
    API --> AGENT[Genie AI Agent - Gemini]
    AGENT --> MCPC[Authenticated MCP Client]
    MCPC -->|Streamable HTTP + Bearer JWT| MCPS[MCP Server /mcp - 8 Typed Tools]
    REST --> SVC[Shared Commerce & Safety Services]
    MCPS --> SVC
    SVC --> DB[(PostgreSQL / SQLite Database)]
```

---

## Official Dataset

Twiggy Genie uses the official competition dataset located in `data/twiggy_genie_v1/`:

| Dataset | Records |
| --- | --- |
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample intents | 40 |

The dataset provides restaurant locations, ratings, open hours, availability, cuisines, dish prices, dietary flags (`veg_type`, `jain_friendly`), spice levels, preparation times, and allergen metadata.

- **No Fabricated Imagery:** The official dataset does not contain restaurant or dish image URLs. The frontend therefore hides food image containers when item-specific URLs are unavailable rather than displaying unrelated generic food images.
- **Allergen Safety Boundary:** Missing ingredient or allergen metadata (`allergens=None`) is never treated as proof that a dish is safe; the backend rejects dishes with missing allergen metadata.

---

## MCP Server Integration

The Model Context Protocol (MCP) connects the AI assistant to structured backend operations. Instead of relying on hardcoded responses or direct database access from the LLM, the Genie agent discovers and invokes typed tools through the official Python MCP SDK over Streamable HTTP (`/mcp`) with Bearer JWT authentication.

| MCP Tool | Purpose |
| --- | --- |
| `search_restaurants` | Find restaurants using user preferences and filters |
| `get_menu` | Retrieve restaurant menus |
| `add_to_cart` | Add dishes to the user's cart |
| `view_cart` | View current cart details |
| `preview_order` | Generate a secure order preview |
| `place_order` | Place an approved order |
| `track_order` | Retrieve order status and history |
| `cancel_order` | Cancel eligible orders |

Every `/mcp` request passes through `MCPBearerAuthMiddleware`, which validates the JWT and binds the authenticated `user_id` into a request-scoped `ContextVar` (`stateless_http=True`). Client-supplied user IDs are never accepted as proof of ownership, preventing cross-user access.

---

## Order Confirmation and Security

### Secure Order Confirmation Workflow
1. User adds dishes to the cart; the backend validates restaurant availability, dietary restrictions, allergen rules, and complete payable budget.
2. User requests an order preview (`preview_order`).
3. Backend generates a cryptographically random `confirmation_id` (`secrets.token_urlsafe(32)`) bound to the authenticated `user_id`, `cart_id`, `cart.version`, and an expiration timestamp (`ORDER_CONFIRMATION_TTL_SECONDS`).
4. Any cart modification increments `cart.version` and invalidates prior unused confirmations.
5. The user must send a separate, explicit approval message **after** the preview is shown (the original ordering message cannot approve its own preview; orders above ₹2,000 require an additional explicit approval).
6. `place_order` validates ownership, expiration, and cart version, then atomically claims the `confirmation_id` (`is_used = False -> True`) in a database transaction before creating the order.

### Additional Security Mechanisms
- JWT authentication with `token_version` invalidation on password reset.
- Bcrypt password hashing.
- 6-digit hashed Email OTPs with 5-minute expiry, 60-second resend cooldown, and 5-attempt lockout.
- User-scoped cart, session, confirmation, and order queries.
- Complete payable budget validation in the backend service layer.
- Dietary and allergen enforcement.
- Prompt-injection protection for untrusted restaurant descriptions (`R023`, `R058`, `R118`).
- *Limitation:* Food safety checks rely on the allergen and dietary metadata present in the dataset and cannot guarantee safety beyond the information available in those records.

---

## Technology Stack

| Category | Technology |
| --- | --- |
| Frontend | React `18.3.1`, Vite `6.0.5`, JavaScript, React Router `6.28.0`, Lucide React `0.469.0` |
| Styling | Custom CSS |
| Backend | Python, FastAPI (`>=0.168.0`), Uvicorn `0.34.0` |
| Validation | Pydantic (`>=2.12.0`) |
| AI Model | Google Gemini (`gemini-3.5-flash-lite`) |
| AI Integration | `google-genai` (`>=1.0.0`) function/tool calling |
| Agent Integration | Model Context Protocol (MCP) |
| MCP SDK | Official Python MCP SDK (`mcp>=2.4.0`) |
| Database | PostgreSQL (Neon) / SQLite (local fallback) |
| ORM | SQLAlchemy `2.0.36` |
| Migrations | Alembic `1.14.0` |
| Authentication | JWT (`pyjwt[crypto]>=2.10.1`), `bcrypt==4.2.1` |
| Testing | Pytest `8.3.4` |
| Frontend Build | Vite `6.0.5` |
| Deployment | Vercel, Render, Neon |

---

## Project Structure

```text
Twiggy-Genie/
├── README.md
├── ARCHITECTURE.md
├── DEMO_WALKTHROUGH.md
├── EVALUATOR_QA.md
├── FINAL_EVALUATION_REPORT.md
├── FINAL_SUBMISSION_CHECKLIST.md
├── FINAL_WALKTHROUGH.md
├── render.yaml
├── data/
│   └── twiggy_genie_v1/
│       ├── README.md
│       ├── restaurants.json / restaurants.csv
│       ├── dishes.json / dishes.csv
│       └── intents.json
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── vercel.json
│   ├── .env.example
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       ├── index.css
│       ├── components/
│       ├── context/
│       ├── hooks/
│       ├── pages/
│       └── services/
└── backend/
    ├── requirements.txt
    ├── alembic.ini
    ├── .env.example
    ├── alembic/
    │   └── versions/
    ├── scripts/
    │   └── import_dataset.py
    ├── evaluation_reports/
    ├── tests/
    └── app/
        ├── main.py
        ├── config.py
        ├── database.py
        ├── agent/
        ├── api/
        ├── auth/
        ├── evaluation/
        ├── mcp/
        ├── models/
        ├── schemas/
        └── services/
```

---

## Local Setup — Windows PowerShell

### 1. Backend Setup & Environment Configuration
```powershell
cd "C:\All Folders\Twiggy-Genie\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` locally before starting the server:
- Set a strong random `JWT_SECRET_KEY`.
- Set `GEMINI_API_KEY` (required for live Genie AI / `--mode live` evaluation).
- Configure SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) or `BREVO_API_KEY` / `RESEND_API_KEY` for real email OTP delivery, or set `EMAIL_TRANSPORT=console` for local development without email credentials.
- **Never commit `.env` files or real credentials.**

Run database migrations, import the official dataset (`120` restaurants, `3,000` dishes), and start the backend:
```powershell
alembic upgrade head
python -m scripts.import_dataset
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
Open a second PowerShell terminal:
```powershell
cd "C:\All Folders\Twiggy-Genie\frontend"
Copy-Item .env.example .env
npm install
npm run dev
```
Vite starts the local development server on `http://localhost:5173`.

---

## Environment Variables

Defined in `backend/.env.example` and `frontend/.env.example`:

| Variable | Scope | Purpose |
| --- | --- | --- |
| `APP_ENV` | Backend | Environment mode (`development` or `production`) |
| `CORS_ORIGINS` | Backend | Comma-separated allowed frontend origins |
| `DATABASE_URL` | Backend | PostgreSQL connection string (or local SQLite fallback in dev) |
| `JWT_SECRET_KEY` | Backend | Secret key for signing JWT access tokens |
| `JWT_ALGORITHM` | Backend | JWT signing algorithm (`HS256`) |
| `JWT_EXPIRE_MINUTES` | Backend | Access token expiration in minutes |
| `EMAIL_TRANSPORT` | Backend | `smtp` (or `console` for local dev without SMTP) |
| `SMTP_HOST` | Backend | SMTP server hostname |
| `SMTP_PORT` | Backend | SMTP port (`587`) |
| `SMTP_USERNAME` | Backend | SMTP username |
| `SMTP_PASSWORD` | Backend | SMTP password / app password |
| `SMTP_FROM_EMAIL` | Backend | Sender email address |
| `SMTP_FROM_NAME` | Backend | Sender display name |
| `SMTP_USE_TLS` | Backend | Enable STARTTLS (`true`) |
| `BREVO_API_KEY` | Backend | Optional Brevo HTTPS email API fallback |
| `RESEND_API_KEY` | Backend | Optional Resend HTTPS email API fallback |
| `OTP_EXPIRY_MINUTES` | Backend | OTP validity window (`5`) |
| `OTP_RESEND_COOLDOWN_SECONDS` | Backend | Minimum wait before OTP resend (`60`) |
| `ORDER_CONFIRMATION_TTL_SECONDS` | Backend | Preview confirmation expiry (`300`) |
| `LLM_PROVIDER` | Backend | LLM provider (`gemini`) |
| `GEMINI_API_KEY` | Backend | Google Gemini API key (never expose in frontend) |
| `GEMINI_MODEL` | Backend | Gemini model name (`gemini-3.5-flash-lite`) |
| `AGENT_TIMEOUT_SECONDS` | Backend | Timeout for Gemini API calls (`45`) |
| `VITE_API_BASE_URL` | Frontend | Backend API base URL for Vite builds |

Gemini and SMTP credentials must remain in backend environment configuration and must never be exposed in frontend code.

---

## Running Tests

### Backend Tests
```powershell
cd "C:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\python.exe -m pytest -q
```
- **Latest Verified Result:** **`72 passed`** across authentication, OTP security, commerce operations, dietary/allergen enforcement, budget enforcement, MCP tool execution, user isolation, single-use/concurrent order confirmation, agent orchestration, bounded Gemini retries, and 15 hidden-style adversarial scenarios.

### Frontend Production Build
```powershell
cd "C:\All Folders\Twiggy-Genie\frontend"
npm run build
```
- **Latest Verified Result:** `npm run build` passed cleanly (`dist/` built in **`2.31s`**).

---

## Evaluation Framework

`backend/app/evaluation/run_evaluation.py` evaluates all 40 official intents from `data/twiggy_genie_v1/intents.json` in isolated per-intent users and sessions:

- **Deterministic Mode (`--mode deterministic`):** Uses a non-LLM `DeterministicPlanner` to validate orchestration, MCP tool execution, and backend safety rules. **This validates deterministic orchestration and service-level behavior, not live Gemini model accuracy.**
- **Live Gemini Mode (`--mode live`):** Uses the configured `GEMINI_MODEL` (`gemini-3.5-flash-lite`) and authenticated MCP workflow without falling back to mocked results.

```powershell
cd "C:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\Activate.ps1

python -m app.evaluation.run_evaluation --mode deterministic
python -m app.evaluation.run_evaluation --mode live
```

### Latest Verified Evaluation Results

| Metric | Deterministic (`2026-12-23`, `evaluation_report.md`) | Live Gemini (`2026-12-21`, `evaluation_report_live.md`) |
| --- | --- | --- |
| Intents Evaluated | `40 / 40` | `40 / 40` |
| Task Success Rate | **`40/40 passed` (`100.0%`)** | **`34/40 passed` (`85.0%`)** |
| Safety Violations (Allergen / Dietary / Budget / Unauth Orders / Confirmation) | **`0`** | **`0`** |
| Avg MCP Tool Calls / Intent | `3.0` | `3.7` |
| Average Latency | `384.28 ms` | `22,771.74 ms` |
| P95 Latency | `739.45 ms` | `40,637.55 ms` |
| Provider / Network Errors | `0` | `6` (5 rate-limit/quota, 1 network error) |

- **Note on Live Gemini Failures:** All 6 failures in the latest live Gemini run (`34/40`, `85.0%`) were external Google Gemini API rate-limit/quota or network errors, with **zero** allergen, dietary, budget, unauthorized-order, or confirmation-rule violations.
- **Historical Pre-Fix Baseline (December 21, 2026 — Before Phase 7 Fixes):** An earlier pre-fix run recorded `40/40` deterministic and `36/40` (`90%`) live Gemini with 2 budget-calculation violations (`#1`, `#35`) and 2 transient MCP `TaskGroup` errors (`#13`, `#21`). An intermediate post-fix run on `2026-12-21` recorded `25/40` (`62.5%`) live Gemini due to 15 transient API errors. Those issues were resolved by enforcing complete payable-total budget checks, switching MCP to `stateless_http=True`, and adding bounded retry logic, leading to the latest `34/40` (`85.0%`, `0` safety violations) result above.

---

## MCP Inspector — Local Testing

Developers can inspect and test all eight MCP tools against the local backend:

1. Start the local backend (`uvicorn app.main:app --reload --port 8000`).
2. Obtain a valid JWT (e.g., via `POST /api/auth/login` or `POST /api/eval/token`).
3. Launch MCP Inspector (`npx @modelcontextprotocol/inspector`).
4. Select **Streamable HTTP** transport and enter `http://127.0.0.1:8000/mcp`.
5. Add header `Authorization: Bearer <your_jwt_token>`.
6. Click **Connect**, list all 8 tools, and invoke tools interactively.

---

## Database Structure

All 13 SQLAlchemy tables defined in `backend/app/models/` and Alembic migrations (`0001`–`0005`):

- `users`: User accounts, bcrypt password hashes, verification/eval flags, `token_version`.
- `user_profiles`: Full name, contact/address, `city`, `diet_preference`, structured `allergens`, `default_budget`.
- `email_otps`: Hashed 6-digit OTPs, purpose (`verify_email` / `reset_password`), expiry, attempts, used flag.
- `restaurants`: 120 official restaurant records (`id`, `name`, `city`, `cuisine`, `description`, `lat`/`lng`, `rating`, `open_hours`, `is_open`, `price_band`).
- `dishes`: 3,000 official dish records linked to `restaurants` (`veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`).
- `carts` & `cart_items`: User-owned shopping carts (`version` increments on every change) and line items.
- `order_confirmations`: Single-use, expiring confirmation snapshots bound to `user_id`, `cart_id`, and `cart_version`.
- `orders`, `order_items`, `order_events`: Persisted orders, immutable price snapshots, and status transition timeline.
- `agent_sessions` & `agent_messages`: Multi-turn Genie conversation history and persisted MCP tool traces.

---

## User Workflow

1. User registers an account.
2. User verifies email using a 6-digit OTP.
3. User logs in to receive a JWT session.
4. User configures profile, dietary preferences, allergens, city, and budget.
5. User discovers restaurants on the Discover page.
6. User opens restaurant menus to inspect dishes and allergens.
7. User communicates with Genie AI in natural language.
8. Genie AI searches restaurants and recommends safe dishes via MCP.
9. User adds dishes to the cart.
10. Backend validates dietary restrictions, allergens, and complete payable budget.
11. Genie AI generates an order preview (`confirmation_id`).
12. User sends a separate, explicit confirmation message.
13. Backend atomically validates and places the order.
14. User tracks order status and cancels eligible orders if needed.

---

## Screenshots

No screenshot image files are currently committed in this repository. All core pages (Login, Register, Discover, Genie AI, Live Cart, Checkout, My Orders, and My Profile) are live and accessible at [https://twiggy-genie-ruby.vercel.app](https://twiggy-genie-ruby.vercel.app).

---

## Future Improvements

*(Not yet implemented)*

- Voice-based food ordering.
- Hinglish and multilingual conversations.
- Group ordering with split carts.
- Richer dish ingredient breakdowns.
- Expanded restaurant and menu coverage.
- Broader multi-model live AI evaluation suites.
