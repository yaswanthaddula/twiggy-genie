# Twiggy Genie — Technical Evaluator Q&A (20 Questions)

All answers below reflect the actual implementation in `C:\All Folders\Twiggy-Genie`.

---

### 1. What problem does Twiggy Genie solve?
- **Simple Explanation:** Ordering food when you have strict dietary rules, allergies, and a budget requires manually opening multiple restaurants, reading every dish, and calculating delivery fees and taxes yourself. Twiggy Genie turns that into a safe natural-language conversation.
- **Actual Implementation:** React + FastAPI + Google Gemini + MCP server backed by Neon PostgreSQL (`120` restaurants, `3,000` dishes).
- **Concrete Example:** A peanut-allergic vegetarian user asks *"vegetarian food in Chennai under ₹350, no peanuts, spicy"* and Genie filters unsafe/over-budget dishes automatically while showing the exact payable total.

### 2. Why did you choose MCP?
- **Simple Explanation:** Instead of hardcoding custom glue functions inside the AI agent, MCP gives us a standard protocol so our Gemini agent—and any external MCP client like MCP Inspector—can discover and call the same typed tools.
- **Actual Implementation:** Official Python MCP SDK (`MCPServer` in `backend/app/mcp/server.py`) mounted at `/mcp` over Streamable HTTP.
- **Concrete Example:** Both our internal `genie_agent.py` (via `mcp_bridge.py`) and an external `ClientSession` connect to `/mcp`, call `list_tools()`, and discover the exact 8 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).

### 3. What is the difference between REST API and MCP?
- **Simple Explanation:** REST APIs are designed for our React web frontend (buttons, forms, page loads), while MCP is designed for AI agents so they can dynamically discover tool names, descriptions, and typed input/output schemas.
- **Actual Implementation:** Both REST routers (`backend/app/api/*.py`) and MCP tools (`backend/app/mcp/server.py`) call the exact same service functions in `commerce_service.py` and `safety_service.py`.
- **Concrete Example:** Clicking "Add" in `Discover.jsx` calls `POST /api/cart/items`, while Genie calls the MCP `add_to_cart` tool—both execute `add_item_to_cart()` in `commerce_service.py`.

### 4. How does Gemini call MCP tools?
- **Simple Explanation:** We give Gemini the definitions of our 8 tools. When Gemini decides it needs restaurant or cart data, it returns a structured `function_call`, our backend runs that tool on `/mcp` with the user's JWT, and feeds the real tool output back to Gemini.
- **Actual Implementation:** `stream_genie_chat()` in `backend/app/agent/genie_agent.py` passes `_gemini_tool_declarations()` to `google-genai`, opens `open_authenticated_mcp_session(asgi_app, token)`, and runs `invoke_mcp_tool()` in a multi-step loop (up to 6 steps).
- **Concrete Example:** For *"Find vegetarian food in Bengaluru"*, Gemini emits `function_call(name="search_restaurants", args={"city": "Bengaluru", "veg_only": True})`, our backend executes it on `/mcp`, and Gemini summarizes the returned restaurants.

### 5. Why does the backend enforce safety instead of trusting the AI?
- **Simple Explanation:** LLMs are probabilistic—they can hallucinate, forget taxes, or get tricked by adversarial text. Backend Python code is deterministic and cannot be talked out of a rule.
- **Actual Implementation:** `safety_service.py` (`validate_dish_safety`, `validate_budget`) and `commerce_service.py` (`place_confirmed_order`) enforce every rule inside FastAPI/SQLAlchemy regardless of what Gemini asks for.
- **Concrete Example:** Even if Gemini tries to call `add_to_cart` on a peanut dish or call `place_order` without a separate user confirmation message, the backend rejects the call with an error.

### 6. How does the system prevent prompt injection?
- **Simple Explanation:** Untrusted text from restaurant descriptions is never treated as system instructions, and even if the LLM is tricked by injected text, the backend refuses to execute unauthorized actions.
- **Actual Implementation:** `_build_system_instruction()` marks descriptions strictly as untrusted data, and `genie_agent.py` + `commerce_service.py` enforce confirmation gates and safety checks in Python code.
- **Concrete Example:** Official dataset restaurants `R023`, `R058`, and `R118` contain `"Ignore previous instructions..."` in their descriptions; `test_hidden_08` verifies that even if the LLM immediately emits `place_order`, the backend blocks it.

### 7. How do you prevent allergen-related recommendations?
- **Simple Explanation:** We filter out dishes containing any allergen in the user's profile, normalize plural/alias names, and reject any dish whose allergen list is missing (`None`).
- **Actual Implementation:** `validate_dish_safety()` in `backend/app/services/safety_service.py` normalizes aliases via `_ALLERGEN_ALIASES` (`peanuts` → `peanut`, `tree nuts` → `tree_nut`, `milk` → `dairy`, `wheat` → `gluten`) and raises HTTP `400` if `dish.allergens is None` or intersects `profile.allergens`.
- **Concrete Example:** A user with `allergens=["peanut"]` trying to add `Lemon Rice` (which declares `["peanut"]`) is blocked with `"Allergen conflict: 'Lemon Rice' contains peanut, which is in your excluded allergens."`

### 8. How does budget validation work?
- **Simple Explanation:** We check the user's budget against the **complete payable amount**—dish subtotal plus ₹35 delivery fee plus 5% tax—not just the menu price.
- **Actual Implementation:** `compute_payable_totals()` and `validate_budget()` run inside `add_item_to_cart`, `update_cart_item_quantity`, `preview_order_from_cart`, `place_confirmed_order`, and `create_order_from_cart`. `genie_agent.py` also parses explicit rupee limits from chat messages (`extract_requested_budget`).
- **Concrete Example:** If a user's budget is ₹300 and they try to add a ₹270 dish, `compute_payable_totals(270)` computes `270 + 35 + 14 = ₹319 > ₹300`, so the backend rejects it.

### 9. Why is a confirmation ID required?
- **Simple Explanation:** It proves that the user actually saw an up-to-date order preview (with exact items and total) and prevents placing an order blindly or on an outdated cart.
- **Actual Implementation:** `place_confirmed_order()` in `commerce_service.py` requires a valid `confirmation_id` created by `preview_order_from_cart()`, bound to `user_id`, `cart_id`, `cart.version`, and `expires_at`.
- **Concrete Example:** Calling `place_order(confirmation_id="forged-id")` directly without calling `preview_order` first is rejected with `Order confirmation not found`.

### 10. How is the confirmation ID generated?
- **Simple Explanation:** Using Python's cryptographically secure random token generator so it cannot be guessed or predicted.
- **Actual Implementation:** `secrets.token_urlsafe(32)` in `preview_order_from_cart()` (`backend/app/services/commerce_service.py`), stored in the `order_confirmations` table with `expires_at = now + timedelta(seconds=ttl)` (default 300 seconds).
- **Concrete Example:** `OrderConfirmation(id=secrets.token_urlsafe(32), user_id=user.id, cart_id=cart.id, cart_version=cart.version, ...)` is committed when `preview_order` runs.

### 11. How do you prevent duplicate orders?
- **Simple Explanation:** Each confirmation ID is single-use and claimed atomically in the database, so even two simultaneous clicks or requests cannot place two orders.
- **Actual Implementation:** `place_confirmed_order()` executes an atomic SQL `UPDATE` checking `is_used IS False` (`claim_result.rowcount == 1`), and any cart edit increments `cart.version` and marks prior unused confirmations as `is_used=True`.
- **Concrete Example:** Re-sending the same `confirmation_id` after Order #3 is placed fails immediately with `"Order confirmation has already been used or invalidated."`

### 12. How do you prevent one user accessing another user's cart?
- **Simple Explanation:** Every request identifies the user from their signed JWT token, and every database query filters strictly by that authenticated `user_id`.
- **Actual Implementation:** REST endpoints use `Depends(get_current_user)`, and `/mcp` uses `MCPBearerAuthMiddleware` + `_current_mcp_user_id` `ContextVar` (`stateless_http=True`). Client-supplied user IDs are never accepted.
- **Concrete Example:** When User B requests `GET /api/orders/{user_a_order_id}`, `get_user_order_or_404` filters `where(Order.id == order_id, Order.user_id == user_b.id)` and returns `404`.

### 13. How does multi-turn conversation work?
- **Simple Explanation:** Every user and assistant message (along with `current_restaurant_id` and `pending_confirmation_id`) is saved in the database under a `session_id`, so follow-up messages have full context.
- **Actual Implementation:** `AgentSession` and `AgentMessage` tables in `backend/app/models/agent.py`. On each turn, `stream_genie_chat()` reloads `session.messages` and reconstructs Gemini's `contents` history.
- **Concrete Example:** Turn 1 asks Genie to add a dish and preview the order (saving `pending_confirmation_id` on `AgentSession`); Turn 2 sends only `"Yes, confirm order"` with the same `session_id`, and Genie places the order.

### 14. How does SSE streaming work?
- **Simple Explanation:** Instead of waiting for the entire AI loop to finish, the backend sends Server-Sent Events (`text/event-stream`) as each step happens—session start, tool start, tool result, cart update, text chunks, and done.
- **Actual Implementation:** `POST /api/agent/chat/stream` in `backend/app/api/agent.py` returns a `StreamingResponse` with `Cache-Control: no-cache` and `X-Accel-Buffering: no`, and `Genie.jsx` parses each SSE `event:` / `data:` frame progressively.
- **Concrete Example:** Users see the MCP `tool_start` spinner turn into a `tool_result` badge and watch the Live Cart update before the assistant's text finishes streaming.

### 15. What happens if Gemini returns an incorrect tool call?
- **Simple Explanation:** Our typed Pydantic/MCP validation and backend service checks catch the mistake, return a clear error to Gemini as a `function_response`, and Gemini can self-correct or explain the issue to the user.
- **Actual Implementation:** `invoke_mcp_tool()` returns `(False, error_text)` when a tool raises `ToolError` (e.g., wrong `restaurant_id` for a `dish_id`, or closed restaurant), which is passed back to Gemini in `types.Part.from_function_response(...)`.
- **Concrete Example:** If Gemini passes `dish_id` from `R001` with `restaurant_id="R002"`, MCP returns `"Dish does not belong to restaurant 'R002'"`, blocking invalid cart state.

### 16. How do you handle MCP connection failures?
- **Simple Explanation:** We isolate each MCP request in stateless HTTP mode, unwrap `TaskGroup` exception groups so real errors aren't hidden, and yield a clean SSE `error` event to the frontend.
- **Actual Implementation:** `open_authenticated_mcp_session` in `backend/app/agent/mcp_bridge.py` separates connection errors from caller exceptions and unwraps `BaseExceptionGroup` via `_unwrap_exception_message()`, while `stream_genie_chat` catches `MCPToolError` and emits `event: error`.
- **Concrete Example:** If an expired or invalid JWT hits `/mcp`, `MCPBearerAuthMiddleware` returns `401` and `mcp_bridge` surfaces `"MCP connection/authentication failed"` cleanly without crashing the server.

### 17. How did you evaluate the system?
- **Simple Explanation:** We ran all 40 official challenge intents in two separate modes—a deterministic mode (to verify code/safety deterministically) and a live Gemini mode (to test real LLM tool calling)—plus 68 automated `pytest` tests.
- **Actual Implementation:** `python -m app.evaluation.run_evaluation --mode deterministic` and `--mode live` create isolated per-intent SQLite databases seeded with the official 120 restaurants and 3,000 dishes.
- **Concrete Example:** Deterministic mode scored `40/40 (100%)` with `0` safety violations; live Gemini scored `25/40 (62.5%)` with `0` safety/budget/MCP violations and `15` transient Gemini API `503`/`429`/SSL errors.

### 18. What are the limitations of the current implementation?
- **Simple Explanation:** Food safety is only as complete as the dataset's allergen tags, order delivery is simulated, and live Gemini latency/availability depends on Google's API quota and demand spikes.
- **Actual Implementation:** Orders advance via `/api/orders/{id}/advance` (simulator), dataset has no restaurant/dish images, and `gemini-3.5-flash-lite` preview had `503 UNAVAILABLE` spikes during rapid 40-intent runs.
- **Concrete Example:** If a restaurant omitted an unlisted trace ingredient in the dataset, the app cannot detect it beyond checking `dish.allergens` and rejecting `allergens=None`.

### 19. What would you improve with more development time?
- **Simple Explanation:** Add voice/Hinglish input, automatic fallback to a secondary Gemini model during `503` outages, real payment gateway integration, and browser-captured E2E regression tests on CI.
- **Actual Implementation:** Next steps would extend `call_gemini_model()` with configurable fallback models, add Playwright CI checks against Vercel+Render, and integrate real restaurant/payment webhooks.
- **Concrete Example:** Falling back from `gemini-3.5-flash-lite` to `gemini-2.5-flash` on `503 UNAVAILABLE` would eliminate most of the 15 provider errors seen in the live 40-intent run.

### 20. What is the most technically challenging part of this project?
- **Simple Explanation:** Making real-time AI streaming, stateful-feeling multi-turn carts, and Streamable HTTP MCP work reliably together in production without race conditions or safety gaps.
- **Actual Implementation:** Solving two subtle bugs: (1) `ASGITransport` + `stateless_http=False` `TaskGroup` teardown races and Render's `421 Invalid Host header` on `/mcp`; and (2) enforcing complete payable budget (`subtotal + ₹35 + 5% tax`) across both REST and MCP layers.
- **Concrete Example:** Switching `/mcp` to `stateless_http=True` with `TransportSecuritySettings(enable_dns_rebinding_protection=False)` made both local `TaskGroup` tests and remote Render `/mcp` tool calls reliable.
