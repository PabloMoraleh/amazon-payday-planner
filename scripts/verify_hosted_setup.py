"""Check sign-in, sign-out and per-user data isolation against a real project.

Uses two disposable, already confirmed test accounts and the publishable key
only. It creates one temporary wish and one budget for the unused month 1000-01,
and removes both before finishing.

    python scripts/verify_hosted_setup.py
"""

import os
import sys
from getpass import getpass

from dotenv import load_dotenv
from supabase import create_client


def check(description, passed):
    print(f"{'PASS' if passed else 'FAIL'}  {description}")
    return passed


def sign_in(url, key, label):
    email = input(f"Email of test user {label}: ").strip()
    password = getpass(f"Password of test user {label}: ")
    client = create_client(url, key)
    user = client.auth.sign_in_with_password({"email": email, "password": password}).user
    return client, user.id


def verify_isolation(owner, owner_id, other):
    wish_id = (
        owner.table("wishes")
        .insert({"name": "Temporary isolation check", "price_cents": 100})
        .execute()
        .data[0]["id"]
    )
    budget = {"user_id": owner_id, "month": "1000-01", "amount_cents": 100}
    try:
        owner.table("budgets").upsert(budget, on_conflict="user_id,month").execute()

        def budgets(client):
            query = client.table("budgets").select("id").eq("user_id", owner_id)
            return query.eq("month", budget["month"]).execute().data

        def rows(query):
            return query.eq("id", wish_id).execute().data

        results = [
            check("The owner can read their wish", bool(rows(owner.table("wishes").select("id")))),
            check("Another user cannot read it", not rows(other.table("wishes").select("id"))),
            check(
                "Another user cannot change it",
                not rows(other.table("wishes").update({"name": "Changed"})),
            ),
            check("Another user cannot delete it", not rows(other.table("wishes").delete())),
            check("The owner can read their budget", bool(budgets(owner))),
            check("Another user cannot read it", not budgets(other)),
        ]
    finally:
        owner.table("wishes").delete().eq("id", wish_id).execute()
        owner.table("budgets").delete().eq("user_id", owner_id).eq("month", budget["month"]).execute()
    return all(results)


def main():
    load_dotenv()
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    if not url or not key:
        sys.exit("Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY first.")

    owner, owner_id = sign_in(url, key, "A")
    other, other_id = sign_in(url, key, "B")
    if owner_id == other_id:
        sys.exit("Use two different test users.")

    passed = verify_isolation(owner, owner_id, other)
    for client in (owner, other):
        client.auth.sign_out({"scope": "local"})
    passed = check("Both users are signed out", not owner.auth.get_session() and not other.auth.get_session()) and passed
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
