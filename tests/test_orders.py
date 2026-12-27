import pytest

from app import orders

DISH = "D1815"  # Kadai Paneer (Regular), ₹272, safe for the default test user


def put(client, headers, quantity=1, dish=DISH):
    body = {"dish_id": dish, "quantity": quantity}
    return client.put("/api/cart/items", json=body, headers=headers)


def preview(client, headers):
    return client.post("/api/orders/preview", headers=headers).json()


def place(client, headers, confirmation_id, high=False):
    body = {"confirmation_id": confirmation_id, "confirm_high_amount": high}
    return client.post("/api/orders", json=body, headers=headers)


@pytest.mark.parametrize(
    "dish, profile, reason",
    [
        ("D0010", {}, "peanut"),
        ("D0002", {}, "non-vegetarian"),
        ("D0001", {"diet": "jain"}, "Jain"),
        ("D0301", {"diet": "nonveg", "allergens": []}, "closed"),
        ("D0026", {}, "does not deliver"),
        ("D9999", {}, "no dish"),
    ],
)
def test_unsafe_or_impossible_dishes_are_refused(client, login, dish, profile, reason):
    response = put(client, login(**profile), dish=dish)
    assert response.status_code == 400
    assert reason in response.json()["detail"]


def test_search_only_shows_safe_dishes_within_limits(client, login):
    filters = {"min_spice": 4, "max_price": 300, "max_eta": 30}
    found = client.get("/api/restaurants", params=filters, headers=login()).json()
    assert found
    for restaurant in found:
        for dish in restaurant["dishes"]:
            assert dish["price"] <= 300
            assert dish["eta_minutes"] <= 30
            assert dish["spice_level"] >= 4


def test_order_needs_a_valid_confirmation_id(client, login):
    headers = login()
    put(client, headers)
    assert place(client, headers, "made-up").status_code == 400


def test_confirmation_id_works_once_and_only_for_its_user(client, login):
    headers = login()
    put(client, headers)
    confirmation_id = preview(client, headers)["confirmation_id"]
    assert place(client, login(), confirmation_id).status_code == 400
    assert place(client, headers, confirmation_id).status_code == 200
    assert "already used" in place(client, headers, confirmation_id).json()["detail"]


def test_changing_the_cart_cancels_the_preview(client, login):
    headers = login(budget=2000)
    put(client, headers)
    confirmation_id = preview(client, headers)["confirmation_id"]
    put(client, headers, quantity=2)
    assert "changed" in place(client, headers, confirmation_id).json()["detail"]


def test_confirmation_id_expires(client, login, monkeypatch):
    headers = login()
    put(client, headers)
    confirmation_id = preview(client, headers)["confirmation_id"]
    later = orders.time.time() + orders.PREVIEW_SECONDS + 1
    monkeypatch.setattr(orders.time, "time", lambda: later)
    assert "expired" in place(client, headers, confirmation_id).json()["detail"]


def test_new_allergy_after_preview_stops_the_order(client, login):
    headers = login()
    put(client, headers)
    confirmation_id = preview(client, headers)["confirmation_id"]
    profile = {"diet": "veg", "allergens": ["dairy"], "city": "Bengaluru"}
    client.put("/api/me", json=profile, headers=headers)
    assert "dairy" in place(client, headers, confirmation_id).json()["detail"]


@pytest.mark.parametrize("quantity, budget", [(2, 500), (8, 5000)])
def test_high_amounts_need_a_second_yes(client, login, quantity, budget):
    headers = login(budget=budget)
    put(client, headers, quantity)
    ready = preview(client, headers)
    assert ready["needs_second_confirmation"]
    assert place(client, headers, ready["confirmation_id"]).status_code == 400
    assert place(client, headers, ready["confirmation_id"], high=True).status_code == 200


def test_order_moves_forward_and_cancel_closes(client, login, monkeypatch):
    headers = login()
    put(client, headers)
    order = place(client, headers, preview(client, headers)["confirmation_id"]).json()
    url = f"/api/orders/{order['order_id']}"
    start = orders.time.time()
    for name, seconds in orders.TIMELINE:
        monkeypatch.setattr(orders.time, "time", lambda s=seconds: start + s + 1)
        assert client.get(url, headers=headers).json()["status"] == name
    assert client.post(f"{url}/cancel", headers=headers).status_code == 400


def test_users_cannot_see_each_others_orders(client, login):
    headers = login()
    put(client, headers)
    order = place(client, headers, preview(client, headers)["confirmation_id"]).json()
    url = f"/api/orders/{order['order_id']}"
    assert client.get(url, headers=login()).status_code == 400
