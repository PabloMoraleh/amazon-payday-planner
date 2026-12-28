from flask import request

from app import create_app
from test_auth import app  # noqa: F401


def test_health_check_needs_no_login_or_supabase(app):
    app.config["SUPABASE_CLIENT_FACTORY"] = None

    response = app.test_client().get("/healthz")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def scheme_seen_by(tmp_path, proxy_count):
    flask_app = create_app(
        {"SESSION_FILE_DIR": str(tmp_path), "TRUSTED_PROXY_COUNT": proxy_count}
    )
    flask_app.add_url_rule("/scheme", view_func=lambda: request.scheme)
    return flask_app.test_client().get("/scheme", headers={"X-Forwarded-Proto": "https"}).data


def test_forwarded_scheme_is_ignored_by_default(tmp_path):
    assert scheme_seen_by(tmp_path, 0) == b"http"


def test_forwarded_scheme_is_used_behind_a_trusted_proxy(tmp_path):
    assert scheme_seen_by(tmp_path, 1) == b"https"
