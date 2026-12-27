# AI Usage Log

## How I Used AI
I used Claude to accelerate development—mainly for initial scaffolding, boilerplate across the backend/frontend/MCP server, and drafting initial docs. I owned the architecture choices, product scope, safety checks, testing, and deployment, and stepped in directly for config fixes, UI tweaks, and debugging.

---

## Product & UX Decisions
* **Chat-first ordering:** Rejected a menu/food-picking page that Claude added during a redesign so all ordering stays strictly inside Genie.
* **UI & onboarding:** Replaced the initial bare-bones layout with a cleaner front end, kept food cards strictly as the login background, and moved food preference collection directly into the sign-up flow.
* **Visibility:** Caught that the time-of-day suggestion was buried as a plain chip and updated `index.html` so it is explicitly labeled and easy to spot.

---

## Bugs Caught & Fixes
I ran every build locally and on Railway, inspected runtime traces, and fixed issues directly or paired with Claude on larger logic changes.

| Issue | What Happened | Fix |
| :--- | :--- | :--- |
| `open_hours` missing from model | Seed script crashed on startup. | Added the missing column to the schema. |
| `Field` used on a query param | Server failed to boot locally. | Replaced it with a plain default parameter. |
| `max_spice` missing in search | Tool call failed during live chat testing. | Wired `max_spice` through the search layer. |
| Fallback model undefined | Browser threw a runtime error. | Added the missing fallback model config directly. |
| `"veg biryani"` missed `"Veg Dum Biryani"` | Valid search returned empty results; triggered a wider logic audit. | Updated search to match individual words (with Claude). |
| Cross-city ordering loophole | Found during the audit after the search bug. | Enforced city validation on cart add and order placement (with Claude). |
| False "added to cart" reply | Traced an `empty_cart` failure where the LLM hallucinated a cart add. | Added a deterministic code guard before asking to confirm, rather than relying on prompts (with Claude). |
| Unrequested menu page | Appeared after a UI redesign pass. | Removed the page to keep scope aligned with the prompt. |
| Missing time-of-day suggestion | Audited the live UI against the README and noticed it wasn't obvious. | Restored and labeled the meal-time prompt in `index.html`. |

### Reliability & Safety
* **Order traps:** Explicitly required coverage for the organizer-hinted edge cases (allergens, budget caps, and prompt-injected dish descriptions).
* **Provider resilience:** Moved to Groq with a fallback model after hitting rate limits/overloads on earlier LLMs, and added retries for malformed tool-call JSON.
* **Deployment:** Fixed Railway build failures directly by moving `requirements.txt` to the repository root.

---

## Where AI Was Not Used
* **Setup, Config & Ops:** Local environment setup, LLM account provisioning, keeping API keys and secrets out of Git, Railway deployment fixes, and all Git operations.
* **Direct Tweaks & Patching:** Small config fixes, `requirements.txt` restructuring, and targeted UI/copy updates in `index.html`.
* **Testing & Verification:** Running the eval suite, testing full user flows in fresh incognito sessions (sign-up, preferences, chat ordering, confirmation, tracking), and reading traces to catch silent agent failures.
* **Final Sign-off:** Reviewing every change against the problem statement, cutting scope creep, and verifying the live app before pushing.