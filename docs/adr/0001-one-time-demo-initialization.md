# ADR 0001: Record demo initialization in the application database

## Status

Implemented for STM-03 (issue #3); pending team review.

## Context

[SPEC.md](../../SPEC.md) requires idempotent demo initialization (OPS-03) and
preservation of saved task changes across startup (OPS-05). Deleted sample tasks
must stay deleted, even when every sample has been removed. The database and
its initialization state must survive together in the persistent SQLite volume.

## Decision

Expose demo initialization through the explicit `seed_demo` Django management
command, run after migrations. Record successful initialization with a durable
marker row in the same SQLite database as the accounts and tasks.

Create the accounts, independently salted password hashes, sample tasks, and
marker in one atomic transaction. A failure must roll back initialization and
surface as a command error so a later run can retry. Once the marker exists,
subsequent invocations leave accounts, password hashes, and task data unchanged.
Schema migrations create the marker storage, not the demo accounts themselves.

Read the initial account password from the `DJANGO_DEMO_PASSWORD` environment
variable through Django's `DEMO_PASSWORD` setting. There is no hardcoded fallback.
First initialization fails explicitly when the value is missing or empty.
Do not publish the configured password in source control or documentation;
tests supply an isolated test-only setting. Already-initialized databases
require no password setting and never reset credentials during initialization.

## Alternatives considered

- **Run `get_or_create` for samples on every startup:** recreates intentionally
  deleted tasks and cannot reliably distinguish renamed samples.
- **Infer initialization from existing users or tasks:** mutable application
  records are not a reliable initialization marker.
- **Use a filesystem flag:** the flag and SQLite writes cannot be committed in
  the same database transaction and may drift during failure or reset.

## Consequences

- Adds a small amount of schema and a migration but separates initialization
  history from user-editable task data.
- Retaining the database preserves both task changes and initialization state.
  Resetting the disposable demo database removes both; startup is not a reset.
- A conflicting demo username before first initialization aborts the transaction
  rather than overwriting an existing account's credentials or permissions.
  Resolve the conflict before retrying; failure leaves no initialization marker.
- Reviewers configure their own private demo password instead of relying on
  published credentials. Django automatically loads the ignored repository-root
  `.env` without overriding exported variables or interpolating secret values.
- Container startup integration and destructive-reset documentation remain
  STM-09 work. Login requirements and role boundaries remain governed by the
  specification; this ADR does not change them.
