# Instructions for AI assistants

Read this file first, then [HANDOFF.md](HANDOFF.md), which holds the current
state, product decisions and next work.

## The project

Amazon Payday Planner is a wishlist and monthly budget planner built with Flask
and Supabase. It never buys anything and never stores payment details or shop
credentials. It is not affiliated with Amazon.

## Working with the owner

- The owner is learning software development. Talk to them in Spanish, explain
  each step in plain words and say why.
- Write code, comments, branch names, commit messages and docs in English.
- Work on a new branch and propose a pull request. Do not push to `main`.
- Ask before anything that costs money or changes the hosted Supabase project.
- Say what you tested and what you did not.

## Setup and tests

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

Tests use a fake Supabase client and need no credentials. To run the app, copy
`.env.example` to `.env`, fill it in and run `flask run`.

## Where things are

| Path | Contents |
| --- | --- |
| `app.py` | Routes, sessions, input validation, language selection |
| `db.py` | All Supabase queries |
| `budget.py` | Which wishes fit in the monthly budget |
| `templates/` | The two pages: `auth.html` and `wishes.html` |
| `translations/` | Spanish, French and German text; English is the source |
| `supabase/` | Database migrations, security rules and their SQL tests |
| `tests/` | Application tests; the fake client is in `tests/test_auth.py` |
| `scripts/` | Reminder worker and hosted setup verification |
| `Dockerfile`, `DEPLOYMENT.md` | Publishing the app |

## Rules

- Money is stored as integer cents. Priority is 1 (highest) to 3.
- Never put the Supabase service-role key or a database password in the web app.
  Never commit secrets.
- The hosted Supabase project is labelled `PRODUCTION`. Use disposable accounts
  and never run destructive tests or `db reset` against it.
- Change the database only by adding a new file in `supabase/migrations/`, with
  row-level security for user data.
- Every form needs a CSRF token.
- New interface text goes through `_()` and needs all three translations:

```bash
pybabel extract -F babel.cfg -o messages.pot .
pybabel update -i messages.pot -d translations
pybabel compile -d translations
```

- `maybe_single().execute()` returns `None` when no row matches. Keep the fake
  client faithful to the real library, or tests will pass while the app fails.

## Before you finish

Run the tests and update `HANDOFF.md` with what changed and what comes next.
