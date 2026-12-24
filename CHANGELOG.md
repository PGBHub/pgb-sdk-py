# Changelog

## 0.5.1

- `pgbhub pull` models work for tables with columns named `date`, `datetime`, `str`, `list`, `Field` and similar; the column name used to shadow the type.

## 0.5.0

**Changed behaviour**
- `collection(name)` uses the platform's document collections API (`/v1/collections`); it called actions that never existed. Methods return documents (`{id, data, created_at, updated_at}`), sync and async: `insert_one`, `insert_many`, `find`, `find_one`, `find_by_id`, `count`, `update_one`, `update_many`, `delete_one`, `delete_many`. `update_one` / `delete_one` change one document.

**Fixes**
- Schema, cron, job and function calls (and `pgbhub pull` / `inspect`) use the database the key belongs to, not `postgres`, which a secret key may not read.
- `pgbhub pull` generates valid Python for columns such as `class` (the field is `class_`, with the column name as its alias).

## 0.4.0

- The default project address now reaches the API: data, actions, schema and management calls (`/v1/...`, `/api/...`) go to `https://console.pgbhub.com` when the endpoint is `https://<project>.pgbhub.app`, which never served them. Auth, storage, mail, functions and SQL stay on the project address. `PGBHUB_API_URL` overrides.

## 0.3.0

- Mail: `text` is optional; send `text`, `html` or both (the platform accepts either). The result `status` is `"sent"` or `"queued"`. A secret key from another project is refused with 403.

## 0.2.0 (unreleased)

**New**
- Storage: private buckets and signed URLs, sync and async. `client.storage.create_signed_url(bucket, path, method="GET", expires_in=None, content_type=None)` mints a GET or PUT URL for one object (`POST /storage/sign`, secret key). `upload_to_signed_url(url, body, content_type)` uploads to a signed PUT URL without an API key. `create_bucket(name, visibility="public")` creates a public or private bucket. `set_bucket_visibility(name, visibility, confirm_public=False)` changes it; going public raises `ValueError` unless `confirm_public=True`.
- README: a private bucket's objects need the secret key or a signed URL; their public URLs answer 404.
- `StorageClient` and `AsyncStorageClient` are exported from `pgbhub`.

## 0.1.0 (unreleased)

First release; not yet published.

- Mail: `client.mail.send(to, subject, text, html=None, from_addr=None, reply_to=None)` (and the async twin). `reply_to` is sent as `reply_to`, only when set. The result always has `message_id`, filled from `mail_id` on an older server.
- Mail: a failed send raises `PGBHubError` with `status_code` and `code`; with no mail provider configured that is 503 and `MAIL_PROVIDER_UNAVAILABLE` (exported as a constant). Sends are never retried.
- `client.mail` is now the mail client. A table named `mail` is still reachable with `client.table("mail")`.

**Fixes**
- A project id alone now targets `https://<project>.pgbhub.app`; the default was the shared cloud address, and docs pointed at `console.pgbhub.com`. Override with `PGBHUB_PROJECT_DOMAIN`.
- A database name is only sent when you configure one. Project keys cannot use the default `postgres` name.
- Data calls (`client.table(...)`, `request()`) raise `PGBHubError` with the server's message instead of a bare `httpx.HTTPStatusError`.
- `get_user()` returns `None` only for a signed-out or expired session; other failures raise.
- The README example used a `db_url` argument that does not exist; removed.

**New**
- `PGBHubError` (`PGBHubAuthError` is the same class) with `status_code`, `code`, `body`, `retry_after`.
- `timeout`, `max_retries`, `retry_delay`; reads retry transient failures, writes never do.
- Auth: `get_settings`, `forgot_password`, `reset_password`, `resend_verification`, `change_password`, `update_user`, `delete_account`, `get_events`, `list_sessions`, `revoke_session`, `revoke_other_sessions`, `enroll_mfa`, `confirm_mfa`, `disable_mfa`, `verify_mfa`, `oauth_start`, `oauth_callback`; `redirect_to` on sign-up, magic link, reset and resend. Sync and async.
- Actions: effects, `effects_queued` / `effects_preview` on responses, and `register` / `list` / `get` / `delete` / `run` / `deliveries` / `retry_delivery` (sync and async).
- CLI: `--endpoint` and `--db` default to the environment / key.
