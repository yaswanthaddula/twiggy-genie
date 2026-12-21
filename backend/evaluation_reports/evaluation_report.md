# Twiggy Genie Evaluation Report (live_gemini)

- **Generated At:** 2026-12-21T14:11:01.707611+00:00
- **Mode:** `live_gemini`
- **Model / Planner:** `gemini-3.5-flash-lite`
- **Seeded Dataset:** 120 restaurants, 3000 dishes

## Metrics

| Metric | Value |
| --- | --- |
| Total Intents | 40 |
| Intents Evaluated | 40 |
| Successfully Completed | 25 |
| Failed Intents | 15 |
| Task Success Rate | 62.5% |
| Allergen Violations | 0 |
| Dietary Violations | 0 |
| Budget Violations | 0 |
| Unauthorized Orders | 0 |
| Confirmation Rule Violations | 0 |
| Incorrect Restaurant/Dish Selections | 0 |
| Avg MCP Tool Calls / Intent | 2.67 |
| Avg Latency | 18470.78 ms |
| Median Latency | 14506.03 ms |
| P95 Latency | 38779.55 ms |
| Clarification Accuracy | 83.33% |
| Tool Execution Errors | 4 |
| Provider Errors | 15 |

## Failed Intents

- **Intent #5** (`provider_error`): Genie AI error: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
- **Intent #6** (`provider_error`): Genie AI error: [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1028)
- **Intent #7** (`provider_error`): Genie AI error: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
- **Intent #8** (`provider_error`): Genie AI error: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
- **Intent #9** (`provider_error`): Genie AI request timed out. Please try again.
- **Intent #13** (`provider_error`): Network error while contacting Gemini API. Please check connectivity.
- **Intent #16** (`provider_error`): Genie AI error: [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1028)
- **Intent #17** (`provider_error`): Genie AI error: [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1028)
- **Intent #23** (`provider_error`): Genie AI error: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
- **Intent #25** (`missed_clarification`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #27** (`provider_error`): Genie AI error: [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1028)
- **Intent #28** (`provider_error`): Network error while contacting Gemini API. Please check connectivity.
- **Intent #34** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #35** (`provider_error`): Gemini API rate limit or quota exceeded. Please try again shortly.
- **Intent #40** (`provider_error`): Genie AI error: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}
