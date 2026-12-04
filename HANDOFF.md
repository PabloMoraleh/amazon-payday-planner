# HANDOFF: Amazon Payday Planner

Repository: https://github.com/PabloMoraleh/amazon-payday-planner

## Product decisions

- This is a wishlist and budgeting planner. It never purchases products or stores payment details or shop credentials.
- Users can make accounts with email and password. Supabase Auth handles passwords.
- The interface supports English, Spanish, French and German.
- Payday reminders are postponed. Do not require a user to disclose their payday just to use the app.
- The owner is learning software development and wants to understand the code. Conversation is in Spanish; source code, comments, branch names, commits and docs are in English.
- Stay on the existing no-cost Supabase project for now. Consider separate hosted environments after Amazon Associates acceptance and when there is a clear need.

## Current implementation state

PRs #7 through #15 are merged into `main`.

- Flask email/password sign-up, sign-in and sign-out, CSRF protection, secure server-side sessions and language selection.
- Wishlist listing and add, edit, remove and mark-as-bought actions.
- Supabase-backed user data with row-level security for wishes, budgets, price history and reminder settings.
- Monthly opt-in browser push reminders, scheduled during the first seven days of each month. Push endpoint validation and restricted database grants are included.
- English, Spanish, French and German strings for the current account and wishlist screens.
- Jenkinsfile includes dependency setup, translation compilation, tests and a scheduled reminder stage. Jenkins itself is not connected or configured yet.
- Product links are entered manually. Amazon product search and images are not implemented; wait for Amazon Associates acceptance and approved Amazon Creators API access.

## Hosted Supabase status

The existing project is on the Free plan. In the Supabase dashboard its `main` branch is labelled `PRODUCTION`. It is currently the only hosted project; no separate development or test projects have been created.

On 2026-12-04 the public schema had no tables. The first three checked-in migrations were applied together in the Supabase SQL Editor:

- `20261126000000_monthly_browser_notifications.sql`
- `20261126184457_add_user_owned_wishes.sql`
- `20261126210000_restrict_public_api_grants.sql`

The project now has `wishes`, `budgets`, `price_history`, `notification_preferences` and `push_subscriptions`. RLS is enabled, with 14 policies scoped to authenticated users. The timestamp trigger for wishes is present. The dashboard event trigger is captured in the checked-in migration. On 2026-12-04 the three migrations applied through the SQL Editor were registered with the CLI, and the CLI applied the fourth migration. The migration list command confirmed that all four local and remote timestamps match.

The SQL Editor reported success, and the Tables and Policies pages showed the new schema and policies. No SQLite records were imported as part of this setup. The Flask app has not yet been verified against this hosted project, and the real sign-up, email confirmation and sign-in flow still need to be checked.

The Supabase CLI migration history is synchronized for the current hosted project. Apply all checked-in migrations to any future development or test project before using it.

Do not put a Supabase service-role key or database password in the web app. The Flask app should use only `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` for its Supabase client.

## Important files

- `app.py`: Flask app, account routes, locale selection, wishlist and reminder routes.
- `db.py`: Supabase-backed wishlist and reminder data operations.
- `supabase/config.jsonc`: local Supabase CLI configuration.
- `supabase/migrations/`: versioned database schema and security grants.
- `supabase/tests/database/security_rls_test.sql`: database permission and row-isolation checks.
- `scripts/send_monthly_notifications.py`: monthly browser reminder worker.
- `templates/`: account and wishlist screens.
- `translations/`: gettext catalogs for Spanish, French and German; English is the source language.
- `tests/`: automated application tests using a fake Supabase client.
- `Jenkinsfile`: CI checks and the scheduled reminder stage.
- `.env.example`: local variable names with placeholders only.

## Environments, secrets and deployment

The code supports local development, tests and production configuration, but the hosted environments and deployments are not separated yet.

- Development uses filesystem-backed sessions by default. Configure `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and a strong `SECRET_KEY` in the Codespace secret store before testing against the hosted project.
- Tests use a fake Supabase client and should not contact the hosted project.
- Production requires `APP_ENV=production`, `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SESSION_REDIS_URL`.
- The current Supabase project is labelled `PRODUCTION` in its dashboard. Treat it as the only shared hosted environment until the environment plan is deliberately changed. Use disposable test accounts only; do not load real users or run destructive tests against it.
- Set Supabase Auth site and redirect URLs only after the app has a stable HTTPS address.
- Do not expose `.env`, session files, database files, service-role keys, database passwords or VAPID private keys.

Jenkins currently has only a repository `Jenkinsfile`; the Jenkins service, Multibranch Pipeline, webhook and credentials have not been configured. Deployment stages and separate test/production projects are postponed to avoid added costs until there is a reason to create them.

## Next work

1. Review and merge the wishlist editing change on branch feature/edit-wishes.
2. Add Amazon product search and images only after approved Amazon Creators API access.
3. Configure the Codespace with the hosted project's SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and a strong SECRET_KEY. Never use the service-role key in Flask.
4. Run the app and verify sign-up, email confirmation, sign-in and sign-out against hosted Supabase. Then verify that two test users cannot read or change each other's wishes.
5. Continue with the monthly budget feature and its tests.
6. Publish a stable HTTPS preview and submit the active site for Amazon Associates review.
7. Configure Jenkins only when requested. Before enabling the monthly reminder job, set its protected credentials in Jenkins and verify the worker against a non-production setup.
8. Revisit separate development, test and production projects after Amazon Associates acceptance or when deployment needs justify the additional environment setup.

## Development notes1. After this PR is merged, sync the Codespace with `main`. Inspect the remote history with `supabase migration list --remote=pxnisvelafvnycxvisoi`. Mark only the three migrations already run in SQL Editor as applied using `supabase migration repair <version> --status applied --remote=pxnisvelafvnycxvisoi`, once per version. Then run `supabase db push --remote=pxnisvelafvnycxvisoi` to apply and record `20261204190000_enable_rls_on_new_public_tables.sql`; verify with `supabase migration list --remote=pxnisvelafvnycxvisoi`. The CLI may ask for the database password: type it in the Codespace terminal prompt only, never into chat or source files.
2. Configure the Codespace with the hosted project's `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and a strong `SECRET_KEY`. Never use the service-role key in Flask.
3. Run the app and verify sign-up, email confirmation, sign-in and sign-out against hosted Supabase. Then verify that two test users cannot read or change each other's wishes.
4. Continue wishlist work with editing existing wishes, then implement and test the budget plan.
5. Publish a stable HTTPS preview and submit the active site for Amazon Associates review. Add product search and images only after approved Amazon Creators API access.
6. Configure Jenkins only when requested. Before enabling the monthly reminder job, set its protected credentials in Jenkins and verify the worker against a non-production setup.
7. Revisit separate development, test and production projects after Amazon Associates acceptance or when deployment needs justify the additional environment setup.

## Development notes

- Money is stored as integer cents; priorities are 1 (highest) through 3.
- The old SQLite database is local-only and is not migrated automatically. Import existing sample data only through a deliberate, reviewed migration.
- Never point destructive tests at the hosted project. Use a local Supabase stack or a dedicated test project.
- Use Supabase CLI v3 with an explicit `--remote=pxnisvelafvnycxvisoi` target for this hosted project. The migration repair command updates only migration history; it does not rerun SQL. Never use `db reset` against this hosted project.
- To extract and compile translations, use `pybabel extract`, `pybabel update` and `pybabel compile` with `babel.cfg` from the repository root.
- Run automated tests with `.venv/bin/python -m pytest -q` (or `python -m pytest -q` in the Codespace virtual environment).

## Monthly browser reminders

- Users can opt in to one browser push reminder each month while they have pending wishes.
- The preferred reminder day is configurable from the 1st through the 5th; the scheduled job runs during the first seven calendar days to account for time-zone differences.
- The reminder text is generic and does not expose product names on the lock screen. It stops after the user marks or removes all pending wishes.
- The browser app needs `VAPID_PUBLIC_KEY`. Keep the VAPID private key and Supabase service-role key out of the web app; store them as protected Jenkins credentials if and when Jenkins is configured.
- The Jenkins reminder stage references credential IDs `prod-supabase-url`, `prod-supabase-service-role-key`, `vapid-private-key` and `vapid-subject`. Do not enable that stage until those credentials and the intended environment are verified.
- Apply and track the reminder migration in each future Supabase environment before enabling reminders there. Browser push requires HTTPS.
