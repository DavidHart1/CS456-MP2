# ADR 0002: Route the application root by authenticated session state

## Status

Implemented locally for STM-03 (issue #3); pending team review.

## Context

The documented application URL is the origin root, including
`https://localhost:8443` in STM-09. Until now, the
[route contract](../../SPEC.md#route-and-permission-contract) defined sign-in
and task pages but no `/` entry point, so opening the base URL returned `404`.
The navigation decision needs an explicit owner rather than being left
implicit in HTTPS startup verification.

The user approved adding root navigation to STM-03. It extends FUNC-01
(REQ-001) without changing the existing login, session, or ownership contracts.

## Decision

Register a named `home` route for `/`, implemented in `tasks/views.py`.
Allow GET and HEAD only:

- An authenticated session receives a temporary `302` redirect to `/tasks/`.
- An anonymous visitor, or a request with an unknown, expired, or invalidated
  session, receives a temporary `302` redirect to `/login/`.
- Ignore client-supplied `next` values. Both destinations are fixed named routes.
- Do not authenticate, switch accounts, create or renew an authenticated session,
  change its identifier/deadline, or mutate tasks/accounts as part of navigation.
- Reject other methods with `405`, subject to normal CSRF checks. Unsafe requests
  failing CSRF may receive `403` before the view is called.

Use Django's existing authentication middleware to resolve session state and
`require_safe` for method enforcement. Use temporary redirects because the
destination depends on the current session; do not make a permanent redirect.
The eventual STM-04 absolute-expiry policy remains enforced by the session
backend, not by an additional root-route timer.

## Alternatives considered

- **Always redirect to `/login/`:** safe, but introduces a second redirect for
  authenticated users because sign-in already sends them to `/tasks/`.
- **Render a new landing page:** adds UI and navigation that are unnecessary for
  this small application's entry point.
- **Honor `next` at the root:** introduces variable destinations and conflicts
  with the agreed fixed-navigation approach.
- **Leave `/` undefined until STM-09:** leaves local development and the base URL
  without an entry point and gives the task no explicit implementation owner.

## Consequences

- `root-entry` is explicitly assigned to STM-03 in [PLAN.md](../../PLAN.md), and
  the behavior is included in FUNC-01 and the route contract in
  [SPEC.md](../../SPEC.md).
- No new page, dependency, model, migration, authentication mechanism, or
  session-expiry policy is needed.
- `RootRouteTests` in `tasks/test_authentication.py` covers GET/HEAD state-based
  redirects, ignored `next`, unchanged authenticated identity/deadline, and
  unsupported methods without session/task mutations.
- This does not bypass task-view access controls or complete STM-09 HTTPS
  acceptance. Real browser use still needs the configured secure-cookie transport.
