# Twiggy Genie — System Architecture

## Live Production Topology

- **Frontend (Vercel):** `https://twiggy-genie-ruby.vercel.app` (React + Vite SPA with `frontend/vercel.json` rewrites)
- **Backend + MCP + Genie Agent (Render):** `https://twiggy-genie-q7dw.onrender.com` (FastAPI + `stateless_http=True` Streamable HTTP `/mcp` + Gemini SSE streaming)
- **Database (Neon PostgreSQL):** Serverless PostgreSQL (`psycopg` 3 + Alembic `0005_agent_sessions`, 120 restaurants, 3,000 dishes)

## High-Level Architecture

```text
+-------------------------------------------------------------------+
|                        Frontend (React + Vite)                    |
|  Discover | Restaurant Menu | Live Cart | Orders | Profile | Auth |
+---------------------------------+---------------------------------+
                                  | HTTPS / REST (Bearer JWT)
                                  v
+-------------------------------------------------------------------+
|                    FastAPI Application (app/main.py)              |
|                                                                   |
|  +-------------------------+       +---------------------------+  |
|  |   Commerce REST API     |       |   Streamable HTTP MCP     |  |
|  |  /api/auth/*            |       |   Server (/mcp)           |  |
|  |  /api/eval/token        |       |   MCPBearerAuthMiddleware |  |
|  |  /api/restaurants/*     |       |   8 Typed Tools           |  |
|  |  /api/cart/*            |       +-------------+-------------+  |
|  |  /api/orders/*          |                     |                |
|  +------------+------------+                     |                |
|               |                                  |                |
|               +----------------+-----------------+                |
|                                |                                  |
|                                v                                  |
|  +-------------------------------------------------------------+  |
|  |                Shared Commerce & Safety Layer               |  |
|  |  commerce_service.py  |  safety_service.py  |  auth_service |  |
|  +-------------------------------------------------------------+  |
+--------------------------------+----------------------------------+
                                 | SQLAlchemy 2.x + Alembic
                                 v
+-------------------------------------------------------------------+
|              PostgreSQL (Production) / SQLite (Local)             |
|  users | user_profiles | email_otps | restaurants | dishes        |
|  carts | cart_items | order_confirmations | orders | order_items  |
|  order_events                                                     |
+-------------------------------------------------------------------+
```

---

## Authentication Flow

1. **Normal Users:** Register (`POST /api/auth/register`) -> 6-digit Email OTP (`POST /api/auth/verify-email`) -> Login (`POST /api/auth/login`) -> Bearer JWT (`ver` claim tied to `users.token_version`).
2. **Evaluation Users:** `POST /api/eval/token` creates a fresh verified evaluation user (`is_eval=True`, `is_verified=True`) and returns a Bearer JWT.
3. **MCP Requests (`/mcp`):** `MCPBearerAuthMiddleware` validates the `Authorization: Bearer <token>` header against `decode_access_token` and the database (`is_active`, `is_verified`/`is_eval`, `token_version`) before setting `_current_mcp_user_id` for the request context. Client-supplied user IDs are never accepted.

---

## Genie AI Agent Flow (Phase 5)

1. **SSE Streaming (`POST /api/agent/chat/stream`):** Authenticated user sends a message (plus optional `session_id` and coordinates).
2. **Persistent Memory (`agent_sessions`, `agent_messages`):** Loads conversation history, current restaurant context, and pending confirmation state.
3. **Gemini Function Calling (`google-genai`):** Passes conversation context + user dietary/allergen profile + MCP tool declarations to Gemini.
4. **Authenticated MCP Execution:** Tool calls are routed over Streamable HTTP (`/mcp`) using the user's own Bearer JWT token (`open_authenticated_mcp_session`).
5. **Code-Enforced Confirmation Gate:** `place_order` is blocked in Python unless `pending_confirmation_id` exists, the user's message is an unambiguous approval (`is_explicit_approval`), and orders above ₹2,000 receive an additional explicit approval.
6. **Real-Time SSE Events:** Emits `session`, `tool_start`, `tool_result`, `cart_updated`, `text_delta`, `done`, and `error` events to `Genie.jsx`.

---

## Confirmation & Evaluation Hardening (Phase 6)

- **Separate Post-Preview Approval:** `preview_generated_this_turn` prevents `place_order` from succeeding in the same turn that generated `preview_order`, even if the user's initial prompt was `"Place order"`.
- **Transaction Rollback Safety:** `place_confirmed_order` validates all constraints before claiming `OrderConfirmation.is_used = True` and rolls back on commit errors so failed order creation does not consume the confirmation.
- **40-Intent Evaluation Runner (`app/evaluation/run_evaluation.py`):** Seeds a temporary SQLite DB with all `120` restaurants and `3,000` dishes, creates an isolated evaluation user per intent via `/api/eval/token`, runs `POST /api/agent/chat/stream`, and verifies DB state against `intents.json` expectations.

1. `preview_order` validates the cart, restaurant status, and user diet/allergen safety, then creates an `OrderConfirmation` row with a `secrets.token_urlsafe(32)` ID, `cart_version` snapshot, and `expires_at` (`ORDER_CONFIRMATION_TTL_SECONDS`).
2. Any cart modification (`add`, `update`, `remove`, `clear`) increments `carts.version` and marks prior unused confirmations as `is_used = True`.
3. `place_order` requires `confirmation_id`, verifies ownership, expiry, unused state, matching `cart_version`, open restaurant, and dish safety, then atomically marks `is_used = True` (`UPDATE ... WHERE is_used = False`) before creating the `Order`.
