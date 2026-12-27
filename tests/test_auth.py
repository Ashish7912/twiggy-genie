from tests.conftest import PROFILE


def test_signup_login_and_wrong_password(client):
    account = {"email": "Asha@example.com", "password": "good-password"}
    assert client.post("/api/auth/signup", json=PROFILE | account).status_code == 201
    assert client.post("/api/auth/signup", json=PROFILE | account).status_code == 409
    assert client.post("/api/auth/login", json=account).status_code == 200
    account["password"] = "wrong-password"
    assert client.post("/api/auth/login", json=account).status_code == 401


def test_no_token_or_changed_token_is_refused(client, login):
    assert client.get("/api/cart").status_code == 401
    headers = login()
    headers["Authorization"] += "x"
    assert client.get("/api/cart", headers=headers).status_code == 401


def test_every_eval_token_is_a_new_user(login):
    assert login() != login()


def test_unknown_allergen_is_rejected_not_ignored(client):
    response = client.post("/api/eval/token", json=PROFILE | {"allergens": ["sesame"]})
    assert response.status_code == 422


def test_everyday_allergen_words_are_understood(client, login):
    headers = login(allergens=["Peanuts", "milk"])
    assert client.get("/api/me", headers=headers).json()["allergens"] == [
        "dairy",
        "peanut",
    ]
