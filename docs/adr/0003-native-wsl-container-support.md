# ADR 0003: Add native WSL container support alongside Docker Compose

## Status

Scope extension approved by the user during STM-09 planning; implementation
in progress locally for issue #9, pending team review and platform acceptance.

## Context

The original [specification](../../SPEC.md#architecture-and-local-setup)
requires Docker Compose, Linux containers, Caddy HTTPS at
`https://localhost:8443`, and Windows, Apple Silicon macOS, and Linux setup.
It does not require Microsoft's native WSL container CLI, `wslc.exe`.
Docker Desktop's WSL integration does not satisfy native WSLc support.

The user explicitly requested native WSL containers, supplied Microsoft's
[WSL container documentation](https://learn.microsoft.com/en-us/windows/wsl/wsl-container),
and selected verification in both a Windows browser and a WSLg Linux browser.
The user also approved retaining Compose as the baseline and adding a small
native PowerShell launcher if necessary.

Capability probes on WSL/WSLc 3.0.5.0 verified image builds, bridge networking
and DNS aliases, nonroot SQLite volumes, health checks, environment delivery,
public-CA export, loopback HTTPS, retained data, and CA-preserving application
reset. This native CLI has no `compose` command.

## Decision

Extend STM-09 portability under OPS-02/REQ-012 with a native WSLc workflow.
This is an additive contract change, not an interpretation that the original
Compose requirement already included WSLc. Keep existing requirement IDs and
the mandatory Compose workflow and native macOS/Linux checks.

- Provide `docker/wslc.ps1` for build, startup/readiness, safe status, checks,
  tests, public-CA export, restart, stop, and explicit application-data reset.
  Do not build a .NET host application, invoke Docker Desktop as a fallback,
  or add an alternative application server/image for WSLc.
- Reuse `Dockerfile`, container-only requirements/settings, the migration/seed
  entrypoint, and `Caddyfile`. Authentication, authorization, seed semantics,
  and session policy remain owned by their existing work items.
- Connect web and Caddy through a project-scoped private bridge with a `web`
  alias. Publish only Caddy's `127.0.0.1:8443:8443`; never expose the backend,
  Caddy administration, a Docker socket, or a public-interface workaround.
- Store SQLite/database sessions and Caddy data/config in separate persistent
  named volumes. Keep native WSLc stores separate from Docker Compose stores;
  do not migrate or mount the user's native SQLite database.
- Verify checkout ownership before changing named resources. Stop/recreate
  only owned containers, preserve volumes during normal lifecycle operations,
  and require explicit confirmation before deleting the app-data volume.
  Preserve Caddy's CA volumes during a demo reset.
- Keep secrets out of images, command argument values, diagnostic output,
  proxy environment, committed files, and acceptance evidence. Native WSLc's
  raw `--env-file` retains surrounding quotes, so mount the private dotenv
  file read-only into web and reuse Django's existing literal loader.
  Forward exported overrides by inherited environment-variable name.
  Compose and native dotenv decoding are not equivalent: escaped backslashes
  differ. The user chose to retain the standard `DJANGO_SECRET_KEY` and
  `DJANGO_DEMO_PASSWORD` names and explicitly export complex literal values
  before Compose startup rather than add separate override names or rewrite
  credentials. Document masked/literal export steps and verify exact process
  precedence with synthetic fixtures.
- Export only the public CA root and require explicit host/browser trust.
  Do not install trust, update WSL, alter firewall/networking settings,
  terminate a shared session, or prune global resources automatically.

WSLg localhost access must be verified independently. The initial Fedora
NAT-mode request failed; after the user manually enabled mirrored networking,
strict-CA HTTPS requests from Windows and Fedora both passed while the
publication remained loopback-only. Mirrored-mode transport is verified here,
not a blanket claim that any WSL installation or browser profile works.

## Alternatives considered

- **Compose only:** satisfies the original contract but not the newly requested
  native WSLc workflow.
- **Docker Desktop with WSL integration:** useful for the Compose baseline,
  but not equivalent to running native `wslc.exe`.
- **Treat WSLc as Docker/Compose-compatible without testing:** contradicted by
  the missing Compose command, different raw env-file quoting, and native
  inspect schema. Explicit orchestration is necessary.
- **Create a second image or implement the WSL container API in .NET:** adds
  runtime/build dependencies and behavior drift without serving this app.
- **Publish on all interfaces to reach WSLg from NAT:** violates the loopback
  boundary. Host networking setup stays explicit and user-managed.

## Consequences

- STM-09 gains an additional launcher, lifecycle/error-path maintenance,
  documentation, and acceptance matrix; it is not zero-cost Windows support.
- [PLAN.md](../../PLAN.md) assigns `native-wslc` explicitly, and
  [SPEC.md](../../SPEC.md) records the approved scope extension.
- Native WSLc and Compose require separately recorded startup, configuration,
  persistence/reset, and regression evidence. Neither substitutes for the other.
- Both actual Windows and WSLg browsers need warning-free HTTPS, correct cookie
  transport, and working application flows. CLI HTTPS probes establish transport,
  not browser trust/rendering. WSLg does not replace native Linux verification.
- WSL 2.9.3+ is Microsoft's documented prerequisite; 3.0.5.0 is the exercised
  version. Other versions/architectures must not be reported as tested solely
  because image manifests exist.
- The user approved implementing STM-09 on the current main-based branch
  without initially waiting for STM-04. The branch was subsequently rebased
  onto main containing STM-04. Logout/absolute expiry are inherited from that
  work, not implemented or simulated by the container launcher.
- This ADR does not claim complete STM-09 acceptance, teammate sign-off,
  deployment outside localhost, or approval to commit/publish the branch.
