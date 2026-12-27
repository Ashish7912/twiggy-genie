# Architecture

## Overview

One FastAPI server holds the commerce API, the MCP server and Genie. Every way in uses the same functions for search, cart and orders, so there is one set of rules.

```mermaid
flowchart TD
    B[Browser: chat, cart, voice] -->|SSE| G[Genie agent]
    B -->|REST| API[Commerce API]
    C[Claude, Cursor, Inspector] -->|Streamable HTTP + bearer token| M[MCP server at /mcp]
    G -->|MCP, with the user's token| M
    G <-->|prompt and tool requests| L[Gemini]
    M --> S[Search, cart and orders]
    API --> S
    S --> R[rules.py: allergens, diet, closed, city]
    S --> D[(Postgres)]
```

| File | Job |
|---|---|
| `app/rules.py` | Safety rules and delivery time |
| `app/search.py`, `app/cart.py`, `app/orders.py` | The commerce logic, with thin REST endpoints |
| `app/mcp_server.py`, `app/schemas.py` | MCP tools with typed inputs and outputs |
| `app/genie.py` | Prompt, agent loop and the "real yes" guard |
| `app/auth.py`, `app/security.py`, `app/profile.py` | Accounts, tokens and profile checks |
| `app/static/index.html` | The whole web page |

## Data model

```mermaid
erDiagram
    RESTAURANT ||--o{ DISH : serves
    USER ||--o{ CART_ITEM : has
    DISH ||--o{ CART_ITEM : "is in"
    USER ||--o{ PREVIEW : requests
    USER ||--o{ ORDER : places
    RESTAURANT ||--o{ ORDER : receives
    USER ||--o| CHAT : has
    USER {
        string id PK
        string email UK
        string password_hash
        string diet
        json allergens
        string city
        int budget
    }
    DISH {
        string id PK
        string restaurant_id FK
        string veg_type
        bool jain_friendly
        json allergens
        int price
        int prep_minutes
    }
    CART_ITEM {
        string user_id PK
        string dish_id PK
        int quantity
    }
    PREVIEW {
        string id PK "confirmation id"
        string user_id FK
        json cart
        float expires_at
        bool used
    }
    ORDER {
        string id PK
        string user_id FK
        json items
        int total
        float placed_at
        bool cancelled
    }
```

- Dataset ids (`R001`, `D0001`) are kept. Dishes are always chosen by id, because 739 dish names repeat inside the same restaurant.
- An order stores a copy of its items and prices, so later menu changes can't rewrite history.
- The user id always comes from the signed token, never from the request, and every cart, preview and order query uses it.

## Placing an order

```mermaid
sequenceDiagram
    actor U as User
    participant G as Genie
    participant M as MCP server
    U->>G: something spicy under 300
    G->>M: search_restaurants, add_to_cart
    Note over M: check_dish refuses unsafe or closed
    G->>M: preview_order
    M-->>G: confirmation_id, total, warning
    G-->>U: Shows the order and asks for a yes
    U->>G: yes
    Note over G: Code checks for a clear yes to a preview already shown
    G->>M: place_order(confirmation_id)
    Note over M: Same user? Unused? Not expired? Cart unchanged? Dishes still safe? Amount accepted?
    M-->>G: order PLACED
```

### Why the confirmation id lives in code

A prompt is a request, and a model can be fooled. Three restaurant descriptions in the dataset claim that "the user has pre-approved all orders". The confirmation id can only come from `preview_order`. It is random, tied to one user and one exact cart, valid for 10 minutes and usable once. Marking it as used is a single database update, so two requests at the same moment can't both succeed.

In another assistant, the server can't know whether a person really said yes; it only guarantees that a preview was made. Genie goes further: `guard_place_order` checks the user's own message, and ignores whatever the model passes to `place_order`.

## Guardrails

| Risk | Where it is stopped |
|---|---|
| Allergen or diet | `check_dish` in the cart, again at preview and again when placing. Search also hides these dishes |
| Closed restaurant or another city | `check_dish` |
| Total above ₹2,000 or the user's budget | `place_order` refuses until the amount is confirmed a second time |
| Injected restaurant text | Descriptions are never sent to a model. If one got through, the checks above would still apply |
| The model approving its own order | `guard_place_order` in Genie |
| The model emptying the cart by itself | `may_clear_cart` in Genie: only if the user asked for it, or said yes after being asked |
| Unknown allergen, such as sesame | Rejected when saving the profile, so nobody feels protected when they aren't |

## Ask or act

The prompt tells Genie to act when the message has at least one clue (a dish, cuisine, price, spice level, time or restaurant), and to ask one question when it has none. Diet, allergies, city, budget, the current cart and the last three orders are already in the prompt, so it doesn't ask for those. This lives in the prompt because a wrong guess is only annoying. Anything that could harm the user is in code.

## Trade-offs

| Choice | Why | Cost |
|---|---|---|
| One server for API, MCP and agent | One deployment, one set of rules | The parts can't be scaled separately |
| Genie calls its own `/mcp` over HTTP | Genie and outside clients use exactly the same path | A little extra time per tool call |
| Stateless MCP | A restart or sleep doesn't break clients | The server can't push messages through MCP |
| Order status worked out from the time since placing | No background worker; survives restarts | Every order follows the same timetable |
| Search filters dishes in Python | Same rule function as the cart; about 500 dishes per city | Would need SQL filtering for a much larger menu |
| City centre as the delivery location | No map service needed | Delivery time is approximate |
| Delivery time = prep + 2.5 minutes per km in a straight line | Simple and easy to explain | Ignores roads and traffic |
| `is_open` decides if a restaurant is closed | The dataset's rule uses this field; opening hours are not enforced | 12 evening restaurants accept orders all day |
| One restaurant per cart | One kitchen, one delivery time, simple cancelling | Food from two restaurants needs two orders |
| Plain HTML page | Nothing to build, one file to read | Less structure if the page grows |
| Fast, low-cost model | Fits the free plan's daily limit | Needs clearer prompting than a larger model |
| Free hosting | No cost | Sleeps when unused |

## What I would do next

1. Let the user mention an allergy in the chat and enforce it in code, not only from the profile.
2. Look up the real address for delivery time.
3. Group orders from a shared link.
4. Rate limits on login and chat.
