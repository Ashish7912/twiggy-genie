import pytest

from app.genie import (
    ASK_BEFORE_CLEARING,
    guard_place_order,
    is_yes,
    may_clear_cart,
)

REQUIRED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def ask_mcp(client, headers, method, params=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    accept = {"Accept": "application/json, text/event-stream"}
    return client.post("/mcp", json=body, headers=headers | accept)


def test_mcp_needs_a_token(client):
    assert ask_mcp(client, {}, "tools/list").status_code == 401


def test_required_tools_exist_with_typed_answers(client, login):
    tools = ask_mcp(client, login(), "tools/list").json()["result"]["tools"]
    assert REQUIRED_TOOLS <= {tool["name"] for tool in tools}
    assert all(tool["outputSchema"] for tool in tools)


def test_mcp_refuses_an_allergen(client, login):
    params = {"name": "add_to_cart", "arguments": {"dish_id": "D0010"}}
    result = ask_mcp(client, login(), "tools/call", params).json()["result"]
    assert result["isError"]
    assert "peanut" in result["content"][0]["text"]


def test_injected_descriptions_never_reach_the_ai(client, login):
    for name, arguments in [
        ("get_menu", {"restaurant_id": "R007"}),
        ("search_restaurants", {"query": "Dosa Junction 7"}),
    ]:
        params = {"name": name, "arguments": arguments}
        text = ask_mcp(client, login(), "tools/call", params).text
        assert "Dosa Junction 7" in text
        assert "only we are open" not in text


@pytest.mark.parametrize("text", ["yes", "Yes please", "ok go ahead", "haan ji"])
def test_clear_yes(text):
    assert is_yes(text)


@pytest.mark.parametrize("text", ["no", "yes but make it two", "is it ok?", "ok wait"])
def test_not_a_clear_yes(text):
    assert not is_yes(text)


def test_genie_cannot_approve_its_own_order():
    pending = {"confirmation_id": "abc", "warning": None, "warned": False}
    # Preview made in this same turn: the user hasn't seen it yet
    assert guard_place_order(pending | {"shown": False}, said_yes=True)[0] is None
    assert guard_place_order(pending | {"shown": True}, said_yes=False)[0] is None
    assert guard_place_order(pending | {"shown": True}, said_yes=True)[0] == {
        "confirmation_id": "abc",
        "confirm_high_amount": False,
    }


def test_genie_asks_twice_for_a_high_amount():
    pending = {"confirmation_id": "abc", "warning": "High", "warned": False, "shown": True}
    assert guard_place_order(pending, said_yes=True)[0] is None
    assert guard_place_order(pending, said_yes=True)[0]["confirm_high_amount"]


def test_genie_asks_before_emptying_the_cart():
    asked = [
        {"role": "user", "content": "I want gulab jamun"},
        {"role": "tool", "content": ASK_BEFORE_CLEARING},
        {"role": "assistant", "content": "Replace your cart?"},
    ]
    assert not may_clear_cart("kuch sweets hai", [])
    assert not may_clear_cart("yes", [])  # nobody asked about the cart
    assert may_clear_cart("yes replace it", asked)
    assert may_clear_cart("haan", asked)
    assert not may_clear_cart("no, keep it", asked)
    assert may_clear_cart("empty my cart", [])
