# Architecture
 
```mermaid
flowchart LR
  B[Web page] -->|/api/chat, streamed events| A[Genie agent]
  A -->|tool schemas and messages| L[LLM]
  A -->|MCP with the user's token| M[MCP server /mcp]
  C[Other MCP clients] --> M
  B -->|signup, login, token| R[REST API]
  M --> S[commerce.py + rules.py]
  R --> S
  S --> D[(SQLite)]
```
One FastAPI process serves the page, the REST API and `/mcp`.
 
| File | Job |
|---|---|
| `rules.py` | Diet, allergen, budget and chat-restriction rules as plain functions |
| `commerce.py` | Search, ETA, cart, preview, place, track, cancel |
| `mcp_server.py` | Typed tools and bearer-token auth |
| `agent.py` | Tool-calling loop, confirmation gate, model retries and fallback |
| `auth.py` | scrypt password hashes, hashed bearer tokens |
| `main.py` | REST routes, chat stream, order-status stream, app start |
| `static/index.html` | The web page: plain HTML, CSS and JavaScript |
| `eval.py` | Runs the sample intents and writes `EVAL.md` |
 
## One order, start to finish
1. The page sends the message to `/api/chat` with the user's token.
2. Code saves any allergy or stricter diet typed in the message.
3. The agent asks the model what to do, and runs the chosen tools over MCP.
4. `preview_order` returns a confirmation id, and Genie asks before ordering.
5. On a clear yes, the gate allows `place_order`, and `commerce.py` checks everything again.
6. The page follows the status on `/api/orders/{id}/stream`.
 
## Data model
```mermaid
erDiagram
  RESTAURANT ||--o{ DISH : serves
  USER ||--o{ API_TOKEN : has
  USER ||--o{ CART_ITEM : holds
  USER ||--o{ CONFIRMATION : previews
  USER ||--o{ ORDER : places
  DISH ||--o{ CART_ITEM : "added as"
  RESTAURANT ||--o{ ORDER : receives
  ORDER ||--o{ ORDER_ITEM : contains
```
`order_items` keeps the dish name and price at order time. Tokens and passwords are stored only as hashes.
 
## Trade-offs
| Choice | Gain | Cost |
|---|---|---|
| SQLite | No setup | Data is lost on redeploy |
| One process for page, API and MCP | One simple deploy | Cannot scale the parts separately |
| Plain HTML and JavaScript | No build step | Harder to grow than a framework |
| Pattern matching for chat allergies and "yes" | Predictable, enforced in code | Misses unusual wording |
| Chat memory in server memory | Simple | Lost on restart |
 
## Key decisions
**Rules live in the backend, not the prompt.** A model can be wrong or tricked. MCP and REST call the same functions, so outside clients get the same checks. Diet and allergens are checked in search, when adding to the cart, and again at preview and order.
 
**Confirmation id.** `preview_order` creates a random id tied to the user, valid 10 minutes, single use, with a hash of the cart, prices, city and address. `place_order` refuses it if anything changed. Above the budget it needs an explicit flag. Above Rs 2000 the first attempt is always refused.
 
**Second gate in Genie.** `place_order` is allowed only if the preview was made in an earlier turn and the whole latest message is a yes. Code sets the confirmation flags, not the model.
 
**Ask or act.** The prompt asks for at most one question, only when the missing detail would change the order. Otherwise Genie searches using the profile and states its assumptions.
 
**Injected text.** Restaurant descriptions are replaced by neutral text in search and menu results, so they never reach a model. No tool can change the delivery address.
 
**Isolation.** The user comes from the bearer token, never from a tool argument. Another user's order returns "not found".
 
**ETA** = dish prep time + 5 minutes + 3 minutes per km from the city centre.
 
**Order simulator.** Status follows elapsed time: accepted at 10s, preparing at 30s, out for delivery at 90s, delivered at 180s.
 
**Usual order.** `get_usual` returns the most ordered dish only if it is still safe and available. It then goes through the same preview and confirmation.
 
**Unused endpoint.** `/api/catalog` served an earlier menu screen. The current page does not call it.
 
**No agent framework.** A short loop is easier to follow and test.
 