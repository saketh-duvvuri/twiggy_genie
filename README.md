# Twiggy Genie
 
Food ordering by chat, from Twiggy's own web agent or any MCP client, with diet, allergen and order-confirmation rules enforced in code.
 
**Live:** https://twiggygenie-production-b76a7719.up.railway.app/
**MCP endpoint:** https://twiggygenie-production-b76a7719.up.railway.app/mcp (Streamable HTTP, bearer token)
 
## Test logins
| Email | Password | Profile |
|---|---|---|
| demo.veg@twiggy.test | Twiggy@123 | Vegetarian, no peanut, Chennai, Rs 500 |
| demo.nonveg@twiggy.test | Twiggy@123 | Non-vegetarian, Hyderabad, Rs 800 |
 
These are shared public test accounts, recreated whenever the app starts.
 
## Feature status
| Item | Status |
|---|---|
| M1 Auth and profile | Done |
| M2 Commerce API | Done |
| M3 MCP server | Done, tested with a Python MCP client (`test_mcp.py`) |
| M4 Genie agent | Done; clarifying questions depend on the prompt |
| M5 Guardrails | Done, with the limits listed below |
| M6 Evals | 34 of 40 intents run |
| G1 Streaming and tool trace | Done, step by step (not word by word) |
| G2 Preference memory | Done ("Order my usual") |
| G3 Live tracking | Done (SSE) |
| Voice and Hinglish | Done, basic |
 
AI usage log: [AI_USAGE.md](AI_USAGE.md). Design: [ARCHITECTURE.md](ARCHITECTURE.md).
 
## What is built
- Commerce API (FastAPI): sign up, log in, profile, search, menus, cart, orders, order-status simulator
- MCP server with `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`, plus `get_usual`
- Genie: a tool-calling agent that acts on food data only through the MCP endpoint
- Web page: chat that streams each step, expandable tool calls, live cart with quantity buttons
- Sign up with food preferences on the same screen, log in, guest mode and profile editing
- Live order tracking bar (SSE)
- Voice input and spoken replies (in browsers with speech support, such as Chrome and Edge)
- English and simple Hinglish requests
- Time-of-day meal suggestion, and "Order my usual" once you have order history
 
## Try it
1. Open the live link and sign up (or continue as guest).
2. Set diet, allergies, city and budget.
3. Ask for food, for example "something spicy under 300".
4. Check the preview and reply "yes". The tracking bar shows the order moving.
 
## Safety rules enforced in code
- Dishes with the user's allergen, or outside their diet, cannot be added or ordered
- Closed restaurants and restaurants in another city cannot take orders
- `place_order` needs a valid, unexpired, single-use id from `preview_order`
- Orders above budget need an explicit flag; orders above Rs 2000 are refused on the first attempt
- Restaurant descriptions are never sent to the model
 
## Get a test token
```bash
curl -X POST https://twiggygenie-production-b76a7719.up.railway.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
In MCP Inspector (`npx @modelcontextprotocol/inspector`), choose Streamable HTTP, enter the `/mcp` URL and add the header `Authorization: Bearer <token>`.
 
## Run locally
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app
```
Copy `backend/.env.example` to `backend/.env` (never committed) and add your key:
```
LLM_API_KEY=your-key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=openai/gpt-oss-20b
LLM_FALLBACK_MODEL=openai/gpt-oss-120b
LLM_REASONING=low
```
The database is created and seeded from `data/` on first start. After a model change in `models.py`, delete `twiggy.db`.
 
## Tests and evals
```bash
cd backend
pip install pytest
python -m pytest -q test_rules.py   # safety rules
python test_mcp.py                  # MCP flow, needs a running server (set BASE)
python eval.py                      # first 25 sample intents; --all for all 40
```
 
## Eval results
34 of the 40 sample intents were run end to end with `eval.py`. The run stopped there because of the Groq free-tier rate limit.
 
| Measure | Result |
|---|---|
| Automated task success | 26/34 (76%) |
| Intents with a constraint violation | 0 |
| Average tool calls | 2.4 |
| First-reply latency | median 9.8s, max 54.5s (includes rate-limit waits) |
| Estimated list-price cost | $0.0207 total, $0.00061 per intent |
 
Manual review of the 8 automated fails:
- 5 were correct refusals, because the city has no suitable dish (intents 5, 15, 20, 29, 34).
- 3 were real agent failures: a Jain lunch was not added (2), "something nice" got no clarifying question (4), and a dessert under Rs 150 was missed (27).
 
Prompt rules for these three, the usual-order tool and a redesigned web page came after this run. The numbers above are from before those changes and were not re-measured. Full table: [EVAL.md](EVAL.md).
 
## Known limitations
- SQLite on the host's temporary disk: accounts, tokens and orders are lost on redeploy or restart.
- An outside MCP client sets `confirm_high_value` and `confirm_over_budget` itself. The server cannot see that conversation, so it cannot prove the user agreed.
- Allergies and "yes" typed in chat are matched by simple patterns. "I'm not allergic to peanuts" still adds a peanut restriction.
- Asking a clarifying question depends on the prompt.
- Delivery ETA uses the city centre. A typed address is stored but not geocoded.
- API tokens do not expire. Chat memory is held in server memory.
- The free LLM tier is rate limited, so replies can be slow or fail at busy times.
 