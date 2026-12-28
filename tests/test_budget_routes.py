import pytest

from test_auth import add_test_wish, app, create_authenticated_client  # noqa: F401


def database(app):
    return app.config["SUPABASE_CLIENT_FACTORY"]("", "").database


def test_new_user_without_a_budget_can_open_the_wishlist(app):
    client = create_authenticated_client(app)

    response = client.get("/wishes")

    assert response.status_code == 200
    assert b"Set a monthly budget" in response.data


def test_saving_a_budget_shows_the_spending_plan(app):
    client = create_authenticated_client(app)
    add_test_wish(client, "Desk lamp")

    response = client.post("/budget", data={"month": "2026-03", "amount": "50,25"})

    assert response.headers["Location"].endswith("/wishes?month=2026-03")
    page = client.get("/wishes?month=2026-03").data
    assert b"These items fit the budget" in page
    assert "\u20ac30.25".encode() in page


def test_saving_twice_updates_the_same_month(app):
    client = create_authenticated_client(app)

    client.post("/budget", data={"month": "2026-03", "amount": "50"})
    client.post("/budget", data={"month": "2026-03", "amount": "75"})

    assert [row["amount_cents"] for row in database(app)["budgets"]] == [7500]


def test_budget_is_private_to_each_user(app):
    alice = create_authenticated_client(app, "alice@example.com")
    alice.post("/budget", data={"month": "2026-03", "amount": "50"})
    bob = create_authenticated_client(app, "bob@example.com")

    assert b"Set a monthly budget" in bob.get("/wishes?month=2026-03").data


@pytest.mark.parametrize("amount", ["", "abc", "-1", "1.234", "NaN", "Infinity", "21474836.48"])
def test_invalid_amounts_are_not_saved(app, amount):
    client = create_authenticated_client(app)

    response = client.post("/budget", data={"month": "2026-03", "amount": amount})

    assert response.status_code == 302
    assert database(app).get("budgets", []) == []


@pytest.mark.parametrize("month", ["", "2026-13", "March"])
def test_invalid_months_are_rejected(app, month):
    client = create_authenticated_client(app)

    client.post("/budget", data={"month": month, "amount": "10"})

    assert database(app).get("budgets", []) == []


def test_missing_wish_returns_not_found(app):
    client = create_authenticated_client(app)

    assert client.post("/wishes/99/bought").status_code == 404
