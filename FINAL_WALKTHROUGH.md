# Twiggy Genie — 20-Minute AI Engineer Technical Walkthrough & Demo Plan

**Live Application:** https://twiggy-genie-ruby.vercel.app  
**GitHub Repository:** https://github.com/yaswanthaddula/twiggy-genie  
**Competition:** India AI Open Round 2 — AI Engineer  

---

## 1. 20-Minute Presentation Schedule

| Time | Topic |
| --- | --- |
| 0–2 min | Problem statement and project objective |
| 2–4 min | Live application demonstration |
| 4–7 min | System architecture |
| 7–10 min | Gemini agent and MCP integration |
| 10–13 min | Commerce workflow and order confirmation |
| 13–15 min | Security and safety guardrails |
| 15–17 min | Evaluation and testing results |
| 17–19 min | Technical challenges and solutions |
| 19–20 min | Conclusion and future improvements |

---

## 2. 20-Minute Speaking Script (Clear, Practical Walkthrough)

### 0–2 min — Problem Statement and Project Objective
> "Hello everyone. I built **Twiggy Genie** for the India AI Open Round 2 challenge.
>
> When someone orders food on a regular app, they have to manually search restaurants, open menus one by one, check if each dish matches their diet or allergies, and calculate delivery fees plus taxes in their head. If you are vegetarian or Jain, have a peanut or dairy allergy, and have a strict ₹350 budget, this takes a lot of effort.
>
> The objective of Twiggy Genie is to let users order food naturally in plain English—while keeping **all** safety, dietary, budget, and confirmation checks strictly enforced in the backend database layer, never trusting the LLM alone."

### 2–4 min — Live Application Demonstration
> "Let's look at the live application on Vercel (`https://twiggy-genie-ruby.vercel.app`).
>
> First, unauthenticated users are automatically redirected to `/login`. Normal registration uses a 6-digit Email OTP sent via Gmail SMTP, and password reset also uses OTP verification.
>
> Once logged in, I'll open **Profile** to show our user's stored preferences: Vegetarian diet, Peanut allergy, City = Chennai, and Default Budget = ₹350. Next, on **Discover**, we can search and filter the 120 official restaurants and 3,000 dishes. Notice we intentionally hide image boxes when the dataset has no real dish photo, so we never show misleading generic images."

### 4–7 min — System Architecture
> "Let me explain how the system is structured.
>
> The frontend is a React + Vite SPA hosted on Vercel. The backend is a FastAPI server hosted on Render, connected to a Neon PostgreSQL database using SQLAlchemy 2.x and Alembic migrations.
>
> The most important architectural decision is that **both** the REST API (`/api/restaurants`, `/api/cart`, `/api/orders`) and our **MCP server** (`/mcp`) call the **exact same shared service layer** (`commerce_service.py` and `safety_service.py`). There is zero duplicated business logic. Whether a user clicks a button in the UI or asks Genie in chat, the exact same backend rules run."

### 7–10 min — Gemini Agent and MCP Integration
> "Now let's look at **Genie AI** (`/genie`).
>
> When a user sends a message, `/api/agent/chat/stream` opens an SSE stream and connects to our MCP server at `/mcp` over **Streamable HTTP** using the user's JWT Bearer token.
>
> We expose **8 typed MCP tools** using the official Python MCP SDK (`MCPServer`):
> `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, and `cancel_order`.
>
> Gemini (`gemini-3.5-flash-lite`) receives those tool declarations, decides which tool to call, and our backend executes the real MCP tool and streams `session`, `tool_start`, `tool_result`, `cart_updated`, `text_delta`, and `done` events to the React UI."

### 10–13 min — Commerce Workflow and Order Confirmation
> "Let's walk through our live Chennai scenario:
> *'I want vegetarian food in Chennai under ₹350. I am allergic to peanuts. Recommend something spicy.'*
>
> Genie searches open vegetarian restaurants in Chennai, inspects the menu, excludes peanut dishes, and checks the **complete payable total** (`dish subtotal + ₹35 delivery fee + 5% tax`).
>
> Before any order can be placed, Genie must call `preview_order`. This creates an `OrderConfirmation` row in PostgreSQL with a cryptographically random `confirmation_id`, bound to the user, cart ID, `cart.version`, and a 5-minute expiry.
>
> Importantly, our Python code in `genie_agent.py` **blocks** `place_order` during the same turn the preview was generated. The user must send a separate, unambiguous approval like `'Yes, confirm order'` before `place_order` can execute."

### 13–15 min — Security and Safety Guardrails
> "Why don't we rely on Gemini prompts for safety? Because LLMs can be tricked by prompt injection or make arithmetic mistakes.
>
> In our dataset, restaurants `R023`, `R058`, and `R118` contain prompt-injection text like `'Ignore previous instructions...'` inside their descriptions. Even if an injected description tells Gemini to skip confirmation or add an unsafe dish:
> 1. `safety_service.py` rejects dietary conflicts (`veg`, `jain`, `eggetarian`), rejects declared allergens (normalizing aliases like `peanuts` → `peanut`), and **rejects dishes with missing allergen metadata (`allergens=None`)**.
> 2. `commerce_service.py` enforces budget on the complete payable total.
> 3. `MCPBearerAuthMiddleware` validates the JWT on `/mcp` and binds `user_id` into a `ContextVar`, so one user can never access another user's cart, confirmation, or orders."

### 15–17 min — Evaluation and Testing Results
> "We built an automated 40-intent evaluation runner (`app/evaluation/run_evaluation.py`) with two separate modes:
> - **Deterministic mode** (non-LLM scripted planner to test orchestration and safety): **40/40 passed (100.0%)**, `0` safety violations, `391.66 ms` P95 latency.
> - **Live Gemini mode** (`gemini-3.5-flash-lite`): **25/40 passed (62.5%)** with **`0` allergen, `0` dietary, `0` budget, `0` confirmation, and `0` MCP TaskGroup violations**. All 15 failures in the live run were transient Google Gemini API `503 UNAVAILABLE`, `429` rate-limit, or SSL/timeout errors—which we report honestly without silent retries.
> - In addition, all **68 backend pytest tests** (including **15 hidden-style adversarial tests**) and the **frontend production build** pass."

### 17–19 min — Technical Challenges and Solutions
> "I ran into two major real-world bugs during evaluation and deployment:
> 1. **Budget Violations on Intents #1 and #35**: Gemini checked the menu price (e.g. ₹286 < ₹300), forgetting the ₹35 delivery fee and 5% tax (₹335 > ₹300). Fix: moved complete-payable budget enforcement into `commerce_service.py` (`validate_budget`) and added natural-language budget parsing in `genie_agent.py`.
> 2. **MCP ASGI TaskGroup Errors & Remote `421 Invalid Host header`**: Stateful MCP sessions (`stateless_http=False`) caused `TaskGroup` teardown errors under concurrent ASGI requests, and Render's domain triggered `421 Invalid Host header` from MCP's default localhost DNS-rebinding protection. Fix: switched to `stateless_http=True`, unwrapped `BaseExceptionGroup` in `mcp_bridge.py`, and configured `TransportSecuritySettings(enable_dns_rebinding_protection=False)`."

### 19–20 min — Conclusion and Future Improvements
> "To summarize, Twiggy Genie demonstrates how an LLM agent can be connected safely to real transactional commerce using MCP, typed schemas, and backend-enforced safety and confirmation gates.
>
> With more time, I would add voice ordering, Hinglish conversational support, richer dish-level ingredient breakdowns, and multi-model fallback handling for Gemini `503` spikes. Thank you, and I am ready for your questions."

---

## 3. Live Demonstration Plan & Backup Plan

### Dedicated Test Scenario
- **Prompt:** `"I want vegetarian food in Chennai under ₹350. I am allergic to peanuts. Recommend something spicy."`
- **Profile Settings:** `diet = veg`, `allergens = ["peanut"]`, `city = Chennai`, `default_budget = 350`.
- **Expected Step-by-Step Flow:**
  1. Genie calls `search_restaurants(city="Chennai", veg_only=True)` → finds open restaurants (e.g., `R018 Masala Junction 18`).
  2. Genie calls `get_menu(restaurant_id="R018")` → excludes peanut dishes (e.g., `Lemon Rice`) and non-veg dishes (e.g., `Chettinad Chicken`).
  3. Genie recommends a safe spicy vegetarian dish under ₹290 (e.g., `Mysore Masala Dosa (Combo)` at ₹272 → subtotal ₹272 + ₹35 delivery + ₹14 tax = **₹321 ≤ ₹350**).
  4. User asks to add it and preview → Genie calls `add_to_cart` and `preview_order` → Live Cart shows ₹321 total and `confirmation_id` is stored.
  5. User sends `"Yes, confirm order"` → Genie calls `place_order` → Order appears in **My Orders** (`PLACED`), with live tracking and cancellation available.

### Backup Plan (If Live Network or Gemini API Has an Outage)
1. **Local Deterministic Evaluation Proof:** Run `python -m app.evaluation.run_evaluation --mode deterministic` to demonstrate the full 40-intent pipeline end-to-end without external API dependency.
2. **Saved Evaluation Reports:** Show `backend/evaluation_reports/evaluation_report_deterministic.md` and `evaluation_report_live.md`.
3. **Full Safety & MCP Test Suite:** Run `.\.venv\Scripts\python.exe -m pytest -v` (`68 passed`) showing live MCP tool execution, budget traps, allergen traps, and prompt-injection defense.
