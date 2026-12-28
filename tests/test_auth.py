from types import SimpleNamespace

import pytest

from app import create_app


class FakeAuth:
    def __init__(self):
        self.current_session = None
        self.current_user_id = None
        self.signed_out = False
        self.sign_out_options = None

    def sign_up(self, credentials):
        user_id = f"user-{credentials['email'].lower()}"
        return SimpleNamespace(user=SimpleNamespace(id=user_id, email=credentials["email"]), session=None)

    def sign_in_with_password(self, credentials):
        user_id = f"user-{credentials['email'].lower()}"
        auth_session = SimpleNamespace(
            access_token=f"access-token:{user_id}",
            refresh_token=f"refresh-token:{user_id}",
        )
        user = SimpleNamespace(id=user_id, email=credentials["email"])
        self.current_session = auth_session
        self.current_user_id = user_id
        return SimpleNamespace(session=auth_session, user=user)

    def set_session(self, access_token, refresh_token):
        self.current_user_id = access_token.partition(":")[2]
        self.current_session = SimpleNamespace(
            access_token=access_token,
            refresh_token=refresh_token,
        )

    def get_session(self):
        return self.current_session

    def sign_out(self, options=None):
        self.signed_out = True
        self.sign_out_options = options


class FakeQuery:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.rows = client.database.setdefault(table_name, [])
        self.conflict_keys = []
        self.filters = {}
        self.operation = "select"
        self.values = None
        self.single = False

    def select(self, *_args):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def order(self, *_args):
        return self

    def insert(self, values):
        self.operation = "insert"
        self.values = values
        return self

    def update(self, values):
        self.operation = "update"
        self.values = values
        return self

    def upsert(self, values, on_conflict):
        self.operation = "upsert"
        self.values = values
        self.conflict_keys = on_conflict.split(",")
        return self

    def delete(self):
        self.operation = "delete"
        return self

    def maybe_single(self):
        self.single = True
        return self

    def execute(self):
        if self.operation == "insert":
            wish = {
                "id": len(self.rows) + 1,
                "user_id": self.client.auth.current_user_id,
                "currency": "EUR",
                "status": "wanted",
                **self.values,
            }
            self.rows.append(wish)
            return SimpleNamespace(data=[{"id": wish["id"]}])

        if self.operation == "upsert":
            row = next(
                (
                    row
                    for row in self.rows
                    if all(row.get(key) == self.values[key] for key in self.conflict_keys)
                ),
                None,
            )
            if row is None:
                row = {}
                self.rows.append(row)
            row.update(self.values)
            return SimpleNamespace(data=[row.copy()])

        rows = [
            wish
            for wish in self.rows
            if wish.get("user_id") == self.client.auth.current_user_id
            and all(wish.get(key) == value for key, value in self.filters.items())
        ]
        if self.operation == "update":
            for wish in rows:
                wish.update(self.values)
        elif self.operation == "delete":
            self.rows[:] = [wish for wish in self.rows if wish not in rows]
        if self.single:
            # Like postgrest: maybe_single() returns None, not a response, for no rows.
            return SimpleNamespace(data=rows[0]) if rows else None
        return SimpleNamespace(data=[{"id": wish["id"]} for wish in rows] if self.operation != "select" else rows)


class FakeClient:
    def __init__(self, database=None):
        self.auth = FakeAuth()
        self.database = database if database is not None else {"wishes": []}

    @property
    def wishes(self):
        return self.database["wishes"]

    def table(self, table_name):
        return FakeQuery(self, table_name)


@pytest.fixture
def app(tmp_path):
    fake_database = {"wishes": []}
    return create_app(
        {
            "TESTING": True,
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-long-enough",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_PUBLISHABLE_KEY": "test-publishable-key",
            "SESSION_FILE_DIR": str(tmp_path / "sessions"),
            "WTF_CSRF_ENABLED": False,
            "SUPABASE_CLIENT_FACTORY": lambda _url, _key: FakeClient(fake_database),
        }
    )


def test_wishes_requires_authentication(app):
    response = app.test_client().get("/wishes")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_login_creates_a_server_side_session_and_opens_wishlist(app):
    client = app.test_client()

    response = client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/wishes")
    wishlist_response = client.get("/wishes")
    assert wishlist_response.status_code == 200
    assert b"person@example.com" in wishlist_response.data


def test_sign_out_revokes_only_the_current_session(app):
    clients = []

    def make_client(_url, _key):
        client = FakeClient()
        clients.append(client)
        return client

    app.config["SUPABASE_CLIENT_FACTORY"] = make_client
    browser = app.test_client()
    browser.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )

    response = browser.post("/logout")

    assert response.status_code == 302
    assert clients[-1].auth.sign_out_options == {"scope": "local"}


def test_signup_requires_matching_passwords(app):
    response = app.test_client().post(
        "/signup",
        data={
            "email": "person@example.com",
            "password": "safe-password",
            "password_confirmation": "different-password",
        },
    )

    assert response.status_code == 200
    assert b"The passwords do not match." in response.data


def test_user_can_add_and_mark_a_wish_as_bought(app):
    client = app.test_client()
    client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )

    response = client.post(
        "/wishes",
        data={
            "name": "Wireless headphones",
            "price": "49.99",
            "priority": "1",
            "url": "https://www.amazon.es/dp/B012345678",
        },
    )

    assert response.status_code == 302
    assert b"Wireless headphones" in client.get("/wishes").data
    assert app.test_client().get("/wishes").status_code == 302
    assert app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]["asin"] == "B012345678"

    bought_response = client.post("/wishes/1/bought")

    assert bought_response.status_code == 302
    assert b"Wireless headphones" not in client.get("/wishes").data



def create_authenticated_client(app, email="person@example.com"):
    client = app.test_client()
    response = client.post(
        "/login",
        data={"email": email, "password": "safe-password"},
    )
    assert response.status_code == 302
    return client


def add_test_wish(client, name="Desk lamp"):
    response = client.post(
        "/wishes",
        data={"name": name, "price": "20.00", "priority": "2"},
    )
    assert response.status_code == 302


def test_user_can_edit_wish_and_refresh_asin(app):
    client = create_authenticated_client(app)
    add_test_wish(client, "Old headphones")

    response = client.post(
        "/wishes/1/edit",
        data={
            "name": "Noise cancelling headphones",
            "price": "129.95",
            "priority": "1",
            "url": "https://www.amazon.es/dp/B012345678",
            "notes": "Wait for a sale",
        },
    )

    wish = app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]
    assert response.status_code == 302
    assert wish["name"] == "Noise cancelling headphones"
    assert wish["price_cents"] == 12995
    assert wish["priority"] == 1
    assert wish["url"] == "https://www.amazon.es/dp/B012345678"
    assert wish["asin"] == "B012345678"
    assert wish["notes"] == "Wait for a sale"
    assert b"Product updated." in client.get("/wishes").data


def test_editing_wish_can_clear_optional_fields(app):
    client = create_authenticated_client(app)
    client.post(
        "/wishes",
        data={
            "name": "Old headphones",
            "price": "20.00",
            "priority": "2",
            "url": "https://www.amazon.es/dp/B012345678",
            "notes": "Remove these details",
        },
    )

    response = client.post(
        "/wishes/1/edit",
        data={"name": "Headphones", "price": "20.00", "priority": "2", "url": "", "notes": ""},
    )

    wish = app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]
    assert response.status_code == 302
    assert wish["url"] is None
    assert wish["asin"] is None
    assert wish["notes"] is None


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        ("name", ""),
        ("name", "x" * 201),
        ("price", "-0.01"),
        ("price", "12.345"),
        ("price", "NaN"),
        ("price", "Infinity"),
        ("price", "1e1000"),
        ("price", "21474836.48"),
        ("price", "21474836.48"),
        ("priority", "0"),
        ("priority", "4"),
        ("priority", "not-a-number"),
        ("url", "http://www.amazon.es/dp/B012345678"),
        ("url", "https://amazon.es.attacker.test/dp/B012345678"),
        ("url", "https://user:pass@www.amazon.es/dp/B012345678"),
        ("url", "javascript:alert(1)"),
        ("notes", "x" * 2001),
    ],
)
def test_edit_rejects_invalid_values_without_changing_the_wish(app, field, invalid_value):
    client = create_authenticated_client(app)
    add_test_wish(client, "Original item")
    before = app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0].copy()
    data = {
        "name": "Updated item",
        "price": "30.00",
        "priority": "1",
        "url": "https://www.amazon.es/dp/B012345678",
        "notes": "Valid notes",
    }
    data[field] = invalid_value

    response = client.post("/wishes/1/edit", data=data)

    after = app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]
    assert response.status_code == 302
    assert after == before


def test_editing_requires_login(app):
    response = app.test_client().post(
        "/wishes/1/edit",
        data={"name": "Updated item", "price": "1.00", "priority": "1"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_user_cannot_edit_or_delete_another_users_wish(app):
    alice = create_authenticated_client(app, "alice@example.com")
    add_test_wish(alice, "Alice private item")
    bob = create_authenticated_client(app, "bob@example.com")

    assert b"Alice private item" not in bob.get("/wishes").data
    edit_response = bob.post(
        "/wishes/1/edit",
        data={"name": "Stolen item", "price": "1.00", "priority": "1"},
    )
    delete_response = bob.post("/wishes/1/delete")

    assert edit_response.status_code == 404
    assert delete_response.status_code == 404
    assert b"Alice private item" in alice.get("/wishes").data
    assert app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]["name"] == "Alice private item"


def test_wish_in_a_non_wanted_state_cannot_be_edited(app):
    client = create_authenticated_client(app)
    add_test_wish(client, "Purchased item")
    client.post("/wishes/1/bought")

    response = client.post(
        "/wishes/1/edit",
        data={"name": "Changed item", "price": "5.00", "priority": "1"},
    )

    assert response.status_code == 404
    assert app.config["SUPABASE_CLIENT_FACTORY"]("", "").wishes[0]["name"] == "Purchased item"


@pytest.mark.parametrize(
    ("locale", "expected_text"),
    [
        ("es", "Guardar cambios"),
        ("fr", "Enregistrer les modifications"),
        ("de", "Änderungen speichern"),
        ("en", "Save changes"),
    ],
)
def test_edit_controls_are_translated(app, locale, expected_text):
    client = create_authenticated_client(app)
    add_test_wish(client)
    client.post("/language", data={"locale": locale, "next": "/wishes"})

    response = client.get("/wishes")

    assert response.status_code == 200
    assert expected_text.encode() in response.data


def test_edit_post_requires_csrf_token(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "APP_ENV": "test",
            "SECRET_KEY": "test-secret-key-that-is-long-enough",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_PUBLISHABLE_KEY": "test-publishable-key",
            "SESSION_FILE_DIR": str(tmp_path / "sessions"),
            "WTF_CSRF_ENABLED": True,
            "SUPABASE_CLIENT_FACTORY": lambda _url, _key: FakeClient(),
        }
    )
    client = app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = "user-person@example.com"
        session["access_token"] = "access-token:user-person@example.com"
        session["refresh_token"] = "refresh-token:user-person@example.com"

    response = client.post(
        "/wishes/1/edit",
        data={"name": "Changed item", "price": "5.00", "priority": "1"},
    )

    assert response.status_code == 400

def test_user_can_remove_a_wish(app):
    client = app.test_client()
    client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )
    client.post(
        "/wishes",
        data={"name": "Desk lamp", "price": "20.00", "priority": "2"},
    )

    response = client.post("/wishes/1/delete")

    assert response.status_code == 302
    assert b"Desk lamp" not in client.get("/wishes").data


def test_add_wish_rejects_non_amazon_links(app):
    client = app.test_client()
    client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )

    response = client.post(
        "/wishes",
        data={
            "name": "Wireless headphones",
            "price": "49.99",
            "priority": "1",
            "url": "https://example.com/product",
        },
    )

    assert response.status_code == 302
    assert b"Wireless headphones" not in client.get("/wishes").data


@pytest.mark.parametrize(
    ("locale", "expected_text"),
    [
        ("es", "Añadir un producto"),
        ("fr", "Ajouter un produit"),
        ("de", "Produkt hinzufügen"),
        ("en", "Add a product"),
    ],
)
def test_wishlist_form_is_translated(app, locale, expected_text):
    client = app.test_client()
    client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )
    client.post("/language", data={"locale": locale, "next": "/wishes"})

    response = client.get("/wishes")

    assert response.status_code == 200
    assert expected_text.encode() in response.data


def test_add_wish_rejects_prices_with_more_than_two_decimal_places(app):
    client = app.test_client()
    client.post(
        "/login",
        data={"email": "person@example.com", "password": "safe-password"},
    )

    client.post(
        "/wishes",
        data={"name": "Desk lamp", "price": "12.345", "priority": "2"},
    )

    assert b"Desk lamp" not in client.get("/wishes").data


@pytest.mark.parametrize(
    ("locale", "expected_text"),
    [
        ("es", "Crear cuenta"),
        ("fr", "Créer un compte"),
        ("de", "Konto erstellen"),
        ("en", "Create account"),
    ],
)
def test_language_preference_changes_the_auth_page(app, locale, expected_text):
    client = app.test_client()
    response = client.post(
        "/language",
        data={"locale": locale, "next": "/signup"},
    )

    assert response.status_code == 302
    signup_page = client.get("/signup")
    assert expected_text.encode() in signup_page.data


def test_language_route_rejects_external_redirects(app):
    response = app.test_client().post(
        "/language",
        data={"locale": "de", "next": "//example.com/"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_production_requires_a_redis_session_store():
    with pytest.raises(RuntimeError, match="SESSION_REDIS_URL"):
        create_app(
            {
                "APP_ENV": "production",
                "SECRET_KEY": "a-production-secret-that-is-at-least-32-characters",
                "SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_PUBLISHABLE_KEY": "test-publishable-key",
            }
        )
