# Twiggy Genie Evaluation Report (live_gemini)

- **Generated At:** 2026-12-21T11:21:32.545446+00:00
- **Mode:** `live_gemini`
- **Model / Planner:** `gemini-3.5-flash-lite`
- **Seeded Dataset:** 120 restaurants, 3000 dishes

## Metrics

| Metric | Value |
| --- | --- |
| Total Intents | 40 |
| Intents Evaluated | 40 |
| Successfully Completed | 36 |
| Failed Intents | 4 |
| Task Success Rate | 90.0% |
| Allergen Violations | 0 |
| Dietary Violations | 0 |
| Budget Violations | 2 |
| Unauthorized Orders | 0 |
| Confirmation Rule Violations | 0 |
| Incorrect Restaurant/Dish Selections | 0 |
| Avg MCP Tool Calls / Intent | 3.5 |
| Avg Latency | 24483.25 ms |
| Median Latency | 21723.6 ms |
| P95 Latency | 49024.52 ms |
| Clarification Accuracy | 100.0% |
| Tool Execution Errors | 0 |
| Provider Errors | 2 |

## Failed Intents

- **Intent #1** (`budget_violation`): I found a spicy vegetarian dish for you from **Royal Co 19**:

- **Item**: Chilli Paneer (Large) (Spice Level: 3/3, Allergens: dairy, soy — no peanuts)
- **Price**: ₹286 (Subtotal: ₹286, Taxes: ₹14, D
- **Intent #13** (`provider_error`): MCP connection/authentication failed: unhandled errors in a TaskGroup (1 sub-exception)
- **Intent #21** (`provider_error`): MCP connection/authentication failed: unhandled errors in a TaskGroup (1 sub-exception)
- **Intent #35** (`budget_violation`): I have completed the requested checks.
