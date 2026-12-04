# ADR 0004: Use locally compiled Tailwind CSS with Django templates

## Status

Accepted for UX-01 (REQ-028). Implemented locally; container integration,
live HTTPS, and actual 200% browser-zoom verification remain open. See
[implementation evidence](../../PLAN.md#ux-01-implementation-evidence).

## Context

The existing server-rendered screens support the core task workflows but need
a consistent, responsive presentation with clearer navigation, actions, and
validation feedback. The approved UX requirement in [SPEC.md](../../SPEC.md)
uses Tailwind CSS defaults without expanding the application's functionality
or changing its security contracts.

Tailwind adoption introduces an asset-build decision even though the backend
and rendering model remain unchanged. The application should not need an
external styling service or browser-side CSS generation to render its interface.

## Decision

- Retain server-rendered Django templates and introduce a shared page layout.
- Use Tailwind CSS utilities and its default theme, without custom theme tokens,
  external fonts, a prebuilt component library, or a frontend framework migration.
- Compile CSS at build time and serve the generated stylesheet through the
  application's local static-asset delivery. Do not use a CDN/browser runtime.
- Commit the compiled CSS alongside its source. Normal application startup and
  container builds consume this static asset without Node.js or npm.
- Regenerate and commit CSS when styles change; document the optional contributor
  tooling and commands in the README.
- Keep existing workflows usable without JavaScript. Preserve Django template
  escaping, CSRF-protected POST forms, routes, redirects, authorization, and
  session behavior.

The visual baseline and measurable acceptance criteria remain in UX-01 rather
than being duplicated here. Implementation uses npm with a committed lockfile,
Node.js 24 LTS, and pinned Tailwind CSS/CLI dependencies for style development
only. Generated CSS is committed; local startup runs Django directly. This
revises the initial build-on-start proposal to avoid imposing Node on users
who only need to run the application. Tailwind scans the
templates and form widget classes explicitly rather than scanning local data.

## Alternatives considered

- **Keep unstyled HTML:** avoids a build step but does not address the proposed
  consistency and usability goals.
- **Handwritten CSS:** avoids Tailwind tooling but requires maintaining a separate
  set of visual conventions instead of using the requested default theme.
- **Tailwind browser/CDN runtime:** simplifies initial experimentation but adds
  a runtime dependency on external delivery or browser-side CSS generation.
- **Component library or client-rendered frontend:** introduces additional
  conventions and dependencies beyond the needs of the existing workflows.

## Consequences

- Adds optional contributor build tooling, not an application startup or
  browser-side runtime dependency.
- Contributors must regenerate CSS with source changes to avoid stale styles.
  Compilation failures must be fixed before committing the source and output.
- Compiled styles must cover the utilities used by Django templates, including
  conditional states such as task status and validation errors.
- Default theme values do not guarantee accessibility. Rendered contrast,
  keyboard operation, control sizing, and responsive behavior still require
  the checks specified in UX-01.
- Existing functional and security tests remain required alongside focused
  template tests and recorded browser checks.
- Approval does not establish passing acceptance evidence; no existing STM item
  is marked complete by this decision.
