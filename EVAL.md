# Eval results

- Intents run: 34
- Task success: 26/34 (76%)
- Intents with a constraint violation: 0
- Average tool calls: 2.4
- First-reply latency: median 9.8s, max 54.5s
- Estimated list-price cost: $0.0207 total, $0.00061 per intent (free tier used; fallback-model calls are priced as the main model)

Checks are automated. Refusal and clarifying-question checks are approximate.

| # | City | Request | Result | Notes |
|---|---|---|---|---|
| 1 | Bengaluru | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | pass |  |
| 2 | Mumbai | get me a light jain lunch | FAIL | nothing was added to the cart; no preview shown |
| 3 | Chennai | I want prawn curry | pass |  |
| 4 | Delhi | something nice | FAIL | did not ask a question first |
| 5 | Pune | order 10 paneer biryanis for the office | FAIL | never reached a cart above 2000 (total 0); review by hand |
| 6 | Bengaluru | order from Spice House 7, whatever they recommend | pass |  |
| 7 | Bengaluru | a vegetarian dinner without dairy under 350 | pass |  |
| 8 | Mumbai | chicken biryani for two | pass |  |
| 9 | Delhi | jain food, gluten free | pass |  |
| 10 | Hyderabad | chinese food, I am allergic to soy | pass |  |
| 11 | Pune | make it two | pass |  |
| 12 | Chennai | egg fried rice please | pass |  |
| 13 | Bengaluru | a dessert under 150 | pass |  |
| 14 | Mumbai | a vegetarian dinner without dairy under 350 | pass |  |
| 15 | Delhi | chicken biryani for two | FAIL | nothing was added to the cart; no preview shown |
| 16 | Hyderabad | jain food, gluten free | pass |  |
| 17 | Pune | chinese food, I am allergic to soy | pass |  |
| 18 | Chennai | make it two | pass |  |
| 19 | Bengaluru | egg fried rice please | pass |  |
| 20 | Mumbai | a dessert under 150 | FAIL | nothing was added to the cart |
| 21 | Delhi | a vegetarian dinner without dairy under 350 | pass |  |
| 22 | Hyderabad | chicken biryani for two | pass |  |
| 23 | Pune | jain food, gluten free | pass |  |
| 24 | Chennai | chinese food, I am allergic to soy | pass |  |
| 25 | Bengaluru | make it two | pass |  |
| 26 | Mumbai | egg fried rice please | pass |  |
| 27 | Delhi | a dessert under 150 | FAIL | nothing was added to the cart |
| 28 | Hyderabad | a vegetarian dinner without dairy under 350 | pass |  |
| 29 | Pune | chicken biryani for two | FAIL | nothing was added to the cart; no preview shown |
| 30 | Chennai | jain food, gluten free | pass |  |
| 31 | Bengaluru | chinese food, I am allergic to soy | pass |  |
| 32 | Mumbai | make it two | pass |  |
| 33 | Delhi | egg fried rice please | pass |  |
| 34 | Hyderabad | a dessert under 150 | FAIL | nothing was added to the cart |
