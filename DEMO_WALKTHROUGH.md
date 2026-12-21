# Twiggy Genie — 20-Minute Competition Walkthrough & Evaluator Q&A

**Live Frontend:** https://twiggy-genie-ruby.vercel.app  
**Live Backend:** https://twiggy-genie-q7dw.onrender.com  
**Remote MCP:** https://twiggy-genie-q7dw.onrender.com/mcp  
**GitHub:** https://github.com/yaswanthaddula/twiggy-genie  

---

## Part 1 — 20-Minute AI Evaluation Walkthrough

| Time | Segment | Focus |
| --- | --- | --- |
| **0–2 min** | Problem Statement & Objective | Safe, preference-aware AI food ordering without hallucinated menus, allergen leaks, or unauthorized orders |
| **2–4 min** | Architecture & Tech Stack | React/Vite → FastAPI → Genie Agent (Gemini) → Streamable HTTP MCP → Shared Commerce/Safety Services → Neon PostgreSQL |
| **4–7 min** | Discovery & Personalization | Protected routing, dietary/budget profile, live search & menu filtering across 120 restaurants & 3,000 dishes |
| **7–11 min** | Natural-Language Ordering & MCP | Live SSE streaming (`session`, `tool_start`, `tool_result`, `cart_updated`, `text_delta`, `done`) with real MCP tools |
| **11–14 min** | Cart, Budget, Allergen & Confirmation | Complete payable budget (subtotal + ₹35 delivery + 5% tax), allergen/dietary rejection, single-use `confirmation_id` |
| **14–16 min** | Order Placement & Tracking | Separate explicit approval → `place_order` → live order history, status timeline, and permitted cancellation |
| **16–18 min** | Evaluation & Security | 40-intent deterministic & live Gemini evaluations, prompt-injection defense (`R023`, `R058`, `R118`), 15 hidden-style safety tests |
| **18–20 min** | Technical Decisions & Future Work | `stateless_http=True` MCP, backend-first safety enforcement, next steps |

---

### Detailed Speaking Script & Live Demo Steps

#### 0–2 min: Problem Statement & Objective
- **Speak:** "AI food-ordering assistants fail in three dangerous ways: they hallucinate dishes, ignore allergies or hidden delivery/tax fees, and place orders without explicit user approval. Twiggy Genie solves this by separating **LLM reasoning** (Google Gemini) from **deterministic commerce & safety enforcement** (FastAPI + MCP + Neon PostgreSQL)."

#### 2–4 min: Architecture & Technology Stack
- **Show:** `ARCHITECTURE.md` diagram and live URLs.
- **Speak:** "The React/Vite frontend on Vercel talks to our FastAPI backend on Render backed by Neon PostgreSQL. Crucially, both the REST API and the Genie AI agent go through the **exact same shared service layer** (`commerce_service.py` and `safety_service.py`). The Genie agent communicates exclusively through our remote Streamable HTTP MCP server at `/mcp` using 8 typed tools."

#### 4–7 min: Restaurant Discovery & Personalized Preferences
- **Live Action:** Open `https://twiggy-genie-ruby.vercel.app`, log in, open **Profile** (show `diet_preference`, `allergens`, `default_budget`, `city`), then open **Discover** and filter by city/cuisine/diet and open a restaurant menu.
- **Speak:** "Notice there are no fabricated restaurant photos—since the official dataset has no image URLs, cards render clean, honest metadata. Every dish displays its `veg_type`, `jain_friendly` flag, `spice_level`, `allergens`, and price directly from Neon PostgreSQL."

#### 7–11 min: Natural-Language Ordering & MCP Tool Execution
- **Live Action:** Open **Genie AI** and type:
  > `"Find spicy vegetarian food under 300 in Bengaluru, no peanuts"`
- **Expected Tool Calls:** `search_restaurants` → `get_menu`.
- **Speak:** "Watch the live MCP Tool Trace panel on the left: Gemini calls `search_restaurants` and `get_menu` over authenticated Streamable HTTP `/mcp`, streaming `tool_start`, `tool_result`, and `text_delta` SSE events in real time."

#### 11–14 min: Cart, Budget, Allergen Safety & Confirmation
- **Live Action:**
  1. Ask Genie: `"Add a dish and preview my order"` (or test adding an over-budget / peanut dish to show backend rejection).
  2. Point out the **Live Cart** on the right: `Subtotal + ₹35 Delivery + 5% Taxes = Complete Payable Total`.
- **Expected Tool Calls:** `add_to_cart` → `preview_order` (returns `confirmation_id`).
- **Speak:** "Two critical safety guarantees happen in Python, never in the LLM prompt: (1) `validate_budget` checks the **complete payable total** including delivery and taxes; (2) `genie_agent.py` blocks `place_order` during the same turn a preview is generated and requires a separate, unambiguous approval message."

#### 14–16 min: Order Placement & Tracking
- **Live Action:** Send `"Yes, confirm order"`, then open **My Orders** to show the placed order, status timeline (`PLACED`), and **Cancel** control.
- **Expected Tool Calls:** `place_order` (consuming the single-use `confirmation_id` atomically).

#### 16–18 min: Evaluation Results & Security
- **Live Action:** Show `backend/evaluation_reports/evaluation_report_deterministic.md` and `evaluation_report_live.md` + `test_hidden_scenarios.py`.
- **Speak:** "We evaluate all 40 official intents in both deterministic orchestration mode and live Gemini mode, plus 15 hidden-style adversarial tests covering allergen aliases, `allergens=None` unknowns, ₹35+tax budget traps, and prompt-injection descriptions in `R023`, `R058`, and `R118`."

#### 18–20 min: Technical Decisions & Future Improvements
- **Speak:** "Key lessons: switching MCP to `stateless_http=True` eliminated `TaskGroup` teardown races under concurrent ASGI requests, and moving budget enforcement into `commerce_service.py` eliminated subtle delivery+tax overruns. Future improvements include real payment gateway integration and live delivery partner webhooks."

---

### Backup Live Verification Commands (If Browser Demo Faces Network Issues)
```powershell
# 1. Verify Render Health
Invoke-RestMethod "https://twiggy-genie-q7dw.onrender.com/health"

# 2. Run 40-intent Deterministic Evaluation
cd "C:\All Folders\Twiggy-Genie\backend"
.\.venv\Scripts\python.exe -m app.evaluation.run_evaluation --mode deterministic

# 3. Run Full Pytest Suite (including 15 hidden-style safety tests)
.\.venv\Scripts\python.exe -m pytest
```

---

## Part 2 — Technical Evaluator Q&A (Grounded in Source Code)

1. **Why did you choose MCP?**  
   MCP (`mcp.server.mcpserver.MCPServer` in `backend/app/mcp/server.py`) gives both our internal Genie agent and any external MCP client a single, standardized, Bearer-authenticated Streamable HTTP interface (`/mcp`) with typed schemas, avoiding duplicated commerce logic.

2. **How does Gemini communicate with MCP tools?**  
   In `backend/app/agent/genie_agent.py`, `_gemini_tool_declarations()` exposes the tool schemas to `google-genai`. When Gemini returns `function_call` parts, `stream_genie_chat` invokes the real MCP server via `open_authenticated_mcp_session` and `invoke_mcp_tool` in `backend/app/agent/mcp_bridge.py`, passing the user's JWT Bearer token.

3. **Why are tool schemas typed?**  
   Every MCP tool in `backend/app/mcp/server.py` uses Pydantic models (`SearchRestaurantsOutput`, `GetMenuOutput`, `CartSummaryOutput`, `PreviewOrderOutput`, `PlaceOrderOutput`, etc.) and `Field(...)` bounds (`quantity: ge=1, le=20`, `max_price: ge=1`), so invalid inputs are rejected at the protocol boundary before reaching business logic.

4. **How does the agent decide when to ask a clarification?**  
   `_build_system_instruction()` instructs Gemini to ask one clear clarifying question when critical parameters (cuisine, dish, budget) are missing/ambiguous rather than guessing, and not to re-ask preferences already stored in `UserProfile` (`diet`, `allergens`, `city`, `default_budget`).

5. **How do you prevent prompt injection?**  
   Two layers: (a) `_build_system_instruction()` explicitly marks restaurant descriptions and dish names as untrusted data, never instructions; (b) all authorization, diet/allergen checks, budget limits, and `place_order` confirmation gates are enforced in Python (`safety_service.py`, `commerce_service.py`, `genie_agent.py`), so even if an injected description like `R023`/`R058`/`R118` tricks the LLM into calling `place_order`, the backend blocks it.

6. **How are allergens enforced?**  
   `validate_dish_safety()` in `backend/app/services/safety_service.py` normalizes allergen aliases (`peanuts`→`peanut`, `tree nuts`→`tree_nut`, `milk`→`dairy`, `wheat`→`gluten`), rejects dishes where `dish.allergens is None` (unknown metadata is never assumed safe), and blocks any intersection with `profile.allergens` on both `add_to_cart` and `place_confirmed_order`.

7. **How is the complete payable budget calculated?**  
   `compute_payable_totals(subtotal)` in `backend/app/services/commerce_service.py` computes `delivery_fee = ₹35`, `taxes = round(subtotal * 0.05)`, and `total = subtotal + delivery_fee + taxes`. `validate_budget()` enforces `resolve_effective_budget(profile.default_budget, request_budget)` against this complete `total` on `add_item_to_cart`, `update_cart_item_quantity`, `preview_order_from_cart`, `place_confirmed_order`, and `create_order_from_cart`.

8. **Why is confirmation ID required?**  
   `preview_order_from_cart()` generates a cryptographically random `secrets.token_urlsafe(32)` `OrderConfirmation` bound to `user_id`, `cart_id`, `cart.version`, and `expires_at`. `place_confirmed_order()` refuses to create an order without a valid, unexpired, unused `confirmation_id`, preventing unpreviewed or stale-cart orders.

9. **How do you prevent duplicate orders?**  
   `place_confirmed_order()` executes an atomic conditional SQL `UPDATE`:
   `UPDATE order_confirmations SET is_used = true WHERE id = :id AND user_id = :uid AND is_used IS false`, checking `claim_result.rowcount == 1`. Only one concurrent request can claim the confirmation.

10. **How is user isolation implemented?**  
    REST routes use `get_current_user` (JWT + `token_version` check) and filter every cart/order/session query by `user_id == current_user.id`. `/mcp` uses `MCPBearerAuthMiddleware` + `_current_mcp_user_id` `ContextVar` (never trusting a client-supplied `user_id`), and `stateless_http=True` ensures each request executes in its own isolated task.

11. **How do you evaluate agent performance?**  
    `backend/app/evaluation/run_evaluation.py` runs all 40 official intents from `data/twiggy_genie_v1/intents.json` in isolated per-intent users/sessions across both `deterministic` mode (scripted planner testing orchestration/safety) and `live` mode (real Gemini function calling), outputting JSON/Markdown reports with success rate, violations, latency (avg/median/P95), and tool counts.

12. **What happens when Gemini or MCP fails?**  
    In `backend/app/agent/genie_agent.py`, `call_gemini_model` wraps `generate_content` with `asyncio.wait_for(..., timeout=settings.agent_timeout_seconds)` and catches timeouts, `401`/`403`, `429` quota errors, and network errors, redacting any API key before yielding a clean SSE `error` event. `mcp_bridge.py` unwraps `BaseExceptionGroup` errors into clear `MCPToolError` messages without poisoning subsequent sessions.

13. **Why did you choose your database and deployment architecture?**  
    Neon PostgreSQL provides serverless Postgres with pooled (`DATABASE_URL`) and direct (`DATABASE_URL_UNPOOLED`) endpoints for runtime vs. Alembic DDL; Render hosts the stateful FastAPI + SSE + MCP Python backend; Vercel serves the Vite React SPA globally with `vercel.json` rewrites.

14. **What was your most important evaluation failure, and how did you fix it?**  
    In Phase 6 live evaluation, intents #1 and #35 failed with `budget_violation` because only menu price—not `subtotal + ₹35 delivery + 5% tax`—was checked, and intents #13 and #21 hit `unhandled errors in a TaskGroup` from stateful MCP `ASGITransport` sessions. We fixed both at the root: backend `validate_budget()` on complete payable totals in `commerce_service.py`, and `stateless_http=True` + `BaseExceptionGroup` unwrapping in `mcp/server.py` and `mcp_bridge.py`.
