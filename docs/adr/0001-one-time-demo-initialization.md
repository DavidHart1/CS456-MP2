# ADR 0001: Record demo initialization in the application database

## Status

Proposed for STM-03 (issue #3); not yet implemented or accepted.

## Context

[SPEC.md](../../SPEC.md) requires idempotent demo initialization (OPS-03) and
preservation of saved task changes across startup (OPS-05). Deleted sample tasks
must stay deleted, even when every sample has been removed. The database and
its initialization state must survive together in the persistent SQLite volume.

## Proposed decision

Expose demo initialization through the explicit `seed_demo` Django management
command, run after migrations. Record successful initialization with a durable
marker row in the same SQLite database as the accounts and tasks.

Create the accounts, independently salted password hashes, sample tasks, and
marker in one atomic transaction. A failure must roll back initialization and
surface as a command error so a later run can retry. Once the marker exists,
subsequent invocations leave accounts, password hashes, and task data unchanged.
Schema migrations create the marker storage, not the demo accounts themselves.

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
- Container startup integration and destructive-reset documentation remain
  STM-09 work. Login requirements and role boundaries remain governed by the
  specification; this ADR does not change them.
