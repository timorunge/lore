# Security policy

How to report a vulnerability in lore, and which versions receive fixes.

## Supported versions

Only the [latest release](https://github.com/timorunge/lore/releases/latest)
receives security fixes. Upgrade before you report, in case the issue is
already fixed.

## Reporting a vulnerability

Report vulnerabilities privately through GitHub private vulnerability
reporting on
[timorunge/lore](https://github.com/timorunge/lore/security/advisories/new).
Do not open a public issue, pull request, or discussion for a security
report.

Include the lore version (`lore --version`), your platform, the affected
source type or command, and the smallest input or config that reproduces
the issue.

## Threat model

[docs/security.md](docs/security.md) describes how lore handles untrusted
input, what it protects against, and what it leaves to you.
