"""The fixture repository of the delivery tests: two capabilities, a dated capture folder with two screens and their
images, a use case, a diagram, an open change, and one commit on `main`."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from specs_fixtures import ACTIVITY, AUTH_SPEC, LAUNCHER, STATE, USE_CASE, commit_all, make_change, make_repo, write

AUTH = AUTH_SPEC + """
### REQ-AUTH-004: Sign-in response time
Type: non-functional
Category: performance
Measure: p95 below 300 ms
The system SHALL answer a sign-in request within 300 ms.
"""

BILLING = """# Billing

## Purpose

Invoices for each order.

## Requirements

### REQ-BILLING-001: Issue an invoice
The system SHALL issue an invoice when an order is paid.

#### Scenario: paid order
- GIVEN an unpaid order
- WHEN the payment arrives
- THEN an invoice is issued
"""

SIGN_IN = USE_CASE + """
## Open questions
- Is single sign-on needed for partners?
"""

DESCRIPTION = """# auth: 2026-05-11

<!-- template comment kept as written -->

Kind: legacy
Source: screenshots from the operations team
Previous: none
Confirmed: no

## Summary

Staff sign in.

## As-is behaviour

### Sign-in form

Screenshot: `legacy/sign-in.png`. Purpose: sign a user in.

| Field | Type | Required | Rule |
|---|---|---|---|
| Email | text | yes | must be registered (`src/auth/login.py:42`) |

### Reset password

Screenshot: `legacy/reset.png`. Purpose: send a reset link.

Actions: Send link.

## Open questions

- Does the reset link expire?
"""

SIGN_IN_PNG = b"\x89PNG\r\n\x1a\nsign-in"
RESET_PNG = b"\x89PNG\r\n\x1a\nreset"


def run_specs(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(LAUNCHER), "specs", *args, "--repository", str(root)],
                          text=True, capture_output=True, check=False)


def write_bytes(root: Path, relative: str, data: bytes) -> Path:
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def make_delivery_repo(parent: Path, *, delivery: str = "", layout: str = "sdd") -> Path:
    """The fixture under `<parent>/acme`, so the issue prefix of its markdown task backend is `acme`."""
    root = make_repo(Path(parent) / "acme", layout=layout, extra=delivery)
    write(root, "docs/specs/auth/spec.md", AUTH)
    write(root, "docs/specs/auth/use-cases/sign-in.md", SIGN_IN)
    write(root, "docs/specs/auth/diagrams/login-activity.md", ACTIVITY)
    write(root, "docs/specs/auth/assets/2026-05-11/description.md", DESCRIPTION)
    write_bytes(root, "docs/specs/auth/assets/2026-05-11/legacy/sign-in.png", SIGN_IN_PNG)
    write_bytes(root, "docs/specs/auth/assets/2026-05-11/legacy/reset.png", RESET_PNG)
    write(root, "docs/specs/billing/spec.md", BILLING)
    write(root, "docs/specs/billing/diagrams/invoice-state.md", STATE)
    make_change(root)
    commit_all(root, "specs")
    return root
