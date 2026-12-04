# ADR 0004: Use locally compiled Tailwind CSS with Django templates

## Status

Proposed for UX-01 (REQ-028); pending team approval. Not yet implemented.

## Context

The existing server-rendered screens support the core task workflows but need
a consistent, responsive presentation with clearer navigation, actions, and
validation feedback. The proposed UX requirement in [SPEC.md](../../SPEC.md)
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
- Include CSS generation in the normal application/container build and document
  the local build prerequisites and commands in the README.
- Keep existing workflows usable without JavaScript. Preserve Django template
  escaping, CSRF-protected POST forms, routes, redirects, authorization, and
  session behavior.

The visual baseline and measurable acceptance criteria remain in UX-01 rather
than being duplicated here. Select and pin the Tailwind version and build tooling
during implementation; this proposal does not add dependencies or establish a
specific package manager.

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

- Adds a CSS build step and development/build dependency, not a new browser-side
  application runtime.
- A clean documented build must generate the required CSS; missing tooling or
  failed compilation must fail explicitly rather than deliver an unstyled app.
- Compiled styles must cover the utilities used by Django templates, including
  conditional states such as task status and validation errors.
- Default theme values do not guarantee accessibility. Rendered contrast,
  keyboard operation, control sizing, and responsive behavior still require
  the checks specified in UX-01.
- Existing functional and security tests remain required alongside focused
  template tests and recorded browser checks.
- Approval and implementation scheduling remain separate from this draft;
  no existing STM item is marked complete by this decision.
