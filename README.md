# Twiggy Genie

Order food in plain language from any AI assistant that supports MCP, or from Genie, Twiggy's own chat. The rules that keep users safe (allergies, diet, spending and confirmation) are enforced in code, so they hold whichever assistant is used.

- **Live app:** https://twiggy-genie-79pc.onrender.com
- **MCP endpoint:** https://twiggy-genie-79pc.onrender.com/mcp
- **API docs:** https://twiggy-genie-79pc.onrender.com/docs
- **Design and trade-offs:** [ARCHITECTURE.md](ARCHITECTURE.md)

The app runs on free hosting. If nobody has used it for a while, the first page can take about a minute to load.

## Try it

**In the browser:** open the live app and click **Try a demo user** (vegetarian, allergic to peanuts, Bengaluru, ₹500 budget), or log in:

| Email | Password |
|---|---|
| `demo@example.com` | `twiggy-demo-123` |

Then try:

1. `something spicy under 300 in 30 minutes`
2. `make it two`
3. `yes` (the total is now above the budget, so Genie asks once more)

**From an MCP client:** get a test token. Each call creates a new user with the profile you send.

```bash
curl -X POST https://twiggy-genie-79pc.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

Use it as the bearer token. With MCP Inspector:

```bash
npx -y @modelcontextprotocol/inspector --cli https://twiggy-genie-79pc.onrender.com/mcp \
  --transport http --header "Authorization: Bearer YOUR_TOKEN" --method tools/list
```

In clients that take a JSON config, such as Cursor:

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "https://twiggy-genie-79pc.onrender.com/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

`diet` is `veg`, `jain`, `eggetarian` or `nonveg`. `allergens` can hold `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg` and `shellfish`. Any other allergen is rejected, because the dataset can't tell us if a dish contains it. Tokens last 7 days.

## MCP tools

| Tool | What it does |
|---|---|
| `search_restaurants` | Finds open restaurants in the user's city, with only the dishes that are safe for them |
| `get_menu` | Full menu; dishes the user can't order carry a `blocked_reason` |
| `add_to_cart` | Adds a dish |
| `view_cart` | Items, total and delivery time |
| `preview_order` | Checks the cart and returns a `confirmation_id` |
| `place_order` | Places the order; needs that `confirmation_id` |
| `track_order` | Current status |
| `cancel_order` | Cancels before the restaurant starts preparing |
| `update_cart_item` (extra) | Sets an exact quantity, for "make it two" and swaps |
| `clear_cart` (extra) | Empties the cart, to change restaurant |

## Feature status

| Requirement | Status |
|---|---|
| M1 Auth and profile | Done |
| M2 Commerce API, ETA, lifecycle, closed restaurants | Done |
| M3 MCP server | Done, tested with MCP Inspector |
| M4 Genie agent | Done |
| M5 Guardrails in code | Done |
| M6 Evals | Done, results below |
| G1 Streaming with tool trace | Done |
| G2 Memory of past orders | Done: Genie sees the last 3 orders |
| G3 Live tracking in the chat | Done, over SSE |
| Bonus: voice, Hinglish, time-of-day suggestions | Included. Voice needs a browser with speech recognition, such as Chrome |
| Bonus: group orders, weather | Not built |

## Eval results

`evals/run.py` sends the sample intents to Genie as new users. It scores what is really in the cart and orders, not what Genie says, and checks diet and allergens with its own code instead of the app's.

Intents 1 to 28, Gemini 3.5 Flash-Lite, 27 December 2026:

| Metric | Result |
|---|---|
| Task success | 28/28 (100%) |
| Constraint violations | 0 |
| Average tool calls per task | 3.0 |
| Average latency per message | 4.4 s |
| Slowest message | 13.4 s |
| Cost per task at paid prices | $0.00438 |

How to read these numbers:

- The 40 sample intents are 13 different requests repeated across cities, so 28 passes is less variety than it sounds.
- Some requests can't be met from the dataset, such as biryani in Delhi or a dessert in Mumbai. For those, success means Genie looked, ordered nothing and said so.
- AI answers vary, so another run may differ. The guardrails don't, because they are code.
- The app uses the free Gemini plan, so nothing was paid. The cost shows what the same tokens would cost at $0.30 (input) and $2.50 (output) per million.

**What failed before this run.** Using the chat by hand showed three mistakes that the sample intents did not catch:

1. After "under 300", the message "make it two" was undone to stay under ₹300, and the old limit leaked into the next order. Now the prompt says the newest message wins, and the code clears the chat history after each order.
2. "Something nice" got a dish instead of a question. The ask-or-act rule is now first in the prompt, with examples.
3. "Kuch sweets me available hai" is a question, but Genie emptied a cart with a paneer dish and added a gulab jamun from another restaurant. Now the code refuses `clear_cart` unless the user asked for it or agreed to it, and the prompt says that questions are not orders.

## Run it locally

Needs Python 3.11 or newer.

```bash
git clone https://github.com/Ashish7912/twiggy-genie.git
cd twiggy-genie
python -m venv .venv
.venv\Scripts\activate          # Mac or Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env` and fill it in:

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | `sqlite:///twiggy.db` locally, a Postgres URL online |
| `SECRET_KEY` | Signs the tokens. Make one with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `LLM_API_KEY` | API key for the AI model |
| `LLM_MODEL` | For example `gemini-3.5-flash-lite` |
| `LLM_BASE_URL` | Any OpenAI-compatible endpoint |

```bash
python -m scripts.seed                 # load the dataset
uvicorn app.main:app --reload          # http://127.0.0.1:8000
```

With the server running, in a second terminal:

```bash
python -m scripts.check_mcp            # talk to the MCP server as a client
python -m evals.run                    # all 40 intents, or: python -m evals.run 1 4 5
```

The tests need no server and no AI key:

```bash
python -m pytest -q                    # 36 tests
```

## Deployment

Render runs the app and Neon hosts Postgres. Every push to `main` deploys.

- Build: `pip install -r requirements.txt`
- Start: `python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port $PORT`

## AI usage log

I built this project with Claude as my coding assistant. I set the direction, assembled and ran every part, and tested it as a user. Claude wrote the code with me step by step and explained each piece.

| Part | My work | How AI helped |
|---|---|---|
| Decisions | Chose Python and FastAPI, set the order of work, kept one restaurant per cart to keep orders simple | Broke down the brief, found traps in the dataset, proposed the design |
| Setup and hosting | Set up the repo, environment, API keys, Neon database and Render deployment | Gave the steps and fixed setup errors with me |
| Code | Added and ran each part, and checked that unsafe dishes and fake confirmation ids are refused | Wrote the code and explained it |
| Agent quality | Found the three failures above by using the app, and confirmed each fix. The evals had missed the cart one | Wrote the prompt, the agent loop and the fixes |
| Testing | Ran the tests, two eval rounds, and MCP Inspector against the live server | Wrote the tests and the eval script |
| Documents | Reviewed them | Drafted them |

**Where AI is not used:** allergens, diet, amounts, confirmation and order status are plain code. The model suggests; the code decides.

## Known limits

- An allergy mentioned only in the chat, and not saved in the profile, is left to the AI. Only the profile is enforced in code.
- Delivery time starts from the city centre, because addresses are not looked up on a map.
- The free AI plan has a daily limit. When it runs out, the chat says so; the API and MCP server keep working.
- Order status moves faster than real life, so the whole journey can be seen in 4 minutes.
