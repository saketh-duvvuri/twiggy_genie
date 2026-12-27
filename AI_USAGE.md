# AI usage log

## Where AI helped
I used Claude throughout. It proposed the plan and architecture, wrote most of the backend, agent, web page, eval script and draft docs, and helped debug. I set up the project, ran and tested it, pasted and merged the code, configured the model provider and deployed it.

## Where AI was wrong, and how it showed up
| Problem | How it was found | Fix |
|---|---|---|
| `open_hours` missing from the model | Seed script crashed | Added the column |
| Query parameter declared with `Field` | Server failed to start | Plain default |
| `max_spice` added to the MCP tool but not to search | Tool error in chat | Updated search |
| Another city's dishes could be ordered | Review and test of the repo | City check on add and order |
| Model said it added an item when it had not | `empty_cart` error in the trace | Code guard before asking to confirm |
| "veg biryani" did not match "Veg Dum Biryani" | Chat testing and review | Match each word |

## Other things that broke
- The first LLM choices were overloaded or out of quota; moved to Groq with a fallback model.
- The model sometimes produced invalid tool-call JSON; added retries.
- The deploy build failed until `requirements.txt` was at the repo root.

## Where AI was not used
(Write this yourself, truthfully. If there is nothing, say so.)
