# Publishing the app

This guide works with any host that can build a `Dockerfile`, serves HTTPS and can
reach a Redis server.

## 1. Choose a host

Check the current free plan of each candidate before signing up: limits, sleeping
when idle, whether a custom domain is allowed and whether Redis is included.

## 2. Create a Redis store

Sessions are stored in Redis in production. Use the host's Redis service or an
external one, and copy its connection URL (`redis://` or `rediss://`).

## 3. Set the variables in the host's secret settings

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | A new random value, at least 32 characters |
| `SUPABASE_URL` | The project URL |
| `SUPABASE_PUBLISHABLE_KEY` | The publishable key, never the service-role key |
| `SESSION_REDIS_URL` | The Redis connection URL |

Generate the secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The image already sets `APP_ENV=production` and `TRUSTED_PROXY_COUNT=1`. Raise the
second only if requests pass through more than one proxy. The app must not be
reachable except through the proxy. `VAPID_PUBLIC_KEY` is optional and only needed
for browser reminders.

## 4. Deploy

Connect the host to the GitHub repository and deploy the `main` branch. Set the
health check path to `/healthz`. The app listens on `PORT`, or 8000 if unset.

## 5. Point Supabase Auth at the new address

In the Supabase dashboard, under Authentication, URL Configuration, set the Site
URL to the new HTTPS address and add it to the redirect URLs. Confirmation emails
use this address.

## 6. Check the published site

- `https://<address>/healthz` returns `{"status":"ok"}`.
- Sign up with a disposable account, confirm the email and sign in.
- Add a product, save a budget and sign out.
- Change the language.

The hosted Supabase project is shared and labelled `PRODUCTION`, so use disposable
accounts while testing.
