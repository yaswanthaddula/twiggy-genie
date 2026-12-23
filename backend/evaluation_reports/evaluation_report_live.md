# Twiggy Genie Evaluation Report (live_gemini)

- **Generated At:** 2026-12-21T14:42:46.675195+00:00
- **Mode:** `live_gemini`
- **Model / Planner:** `gemini-3.5-flash-lite`
- **Seeded Dataset:** 120 restaurants, 3000 dishes

## Metrics

| Metric | Value |
| --- | --- |
| Total Intents | 40 |
| Intents Evaluated | 40 |
| Successfully Completed | 34 |
| Failed Intents | 6 |
| Task Success Rate | 85.0% |
| Allergen Violations | 0 |
| Dietary Violations | 0 |
| Budget Violations | 0 |
| Unauthorized Orders | 0 |
| Confirmation Rule Violations | 0 |
| Incorrect Restaurant/Dish Selections | 0 |
| Avg MCP Tool Calls / Intent | 3.7 |
| Avg Latency | 22771.74 ms |
| Median Latency | 21330.07 ms |
| P95 Latency | 40637.55 ms |
| Clarification Accuracy | 83.33% |
| Tool Execution Errors | 5 |
| Provider Errors | 6 |

## Failed Intents

- **Intent #35** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #36** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #37** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #38** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #39** (`missed_clarification`): Network error while contacting Gemini API. Please check connectivity.
- **Intent #40** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
