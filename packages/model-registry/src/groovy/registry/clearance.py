"""OSS / commercial clearance checklist fields shared by Compliance + Model Browser.

Five checklist items (same as ``docs/internal/MODEL_CATALOG_CLEARANCE_CHECKLIST.md``):

1. Model
2. Templates
3. OSS
4. Commercial
5. Why / what to do
"""

from __future__ import annotations

from typing import Any

from groovy.registry.models import LicenseInfo

_PLACEHOLDER_MARKERS = ("placeholder", "unknown", "n/a", "none", "tbd")


def oss_ok_for_license(license: LicenseInfo | None) -> bool:
    """Whether the model may stay in the OSS catalog with honest SPDX + flags.

    Placeholder / missing SPDX is not okay. NC and uncleared-weight entries can
    still be OSS okay when the catalog discloses the gap (weights stay install-time).
    """
    if license is None:
        return False
    spdx = (license.spdx or "").strip()
    if not spdx:
        return False
    low = spdx.lower()
    if any(marker in low for marker in _PLACEHOLDER_MARKERS):
        return False
    return True


def why_for_license(license: LicenseInfo | None) -> str:
    """Remediation / disclosure line for the Why column."""
    if license is None:
        return "Unknown license — do not claim clearance."
    notes = (license.notes or "").strip()
    if notes:
        return notes

    parts: list[str] = []
    spdx = license.spdx.strip()
    code = (license.code_spdx or "").strip()
    if code and code != spdx:
        parts.append(f"Code {code}; weights {spdx}.")
    else:
        parts.append(f"{spdx}.")
    if license.attribution_required:
        parts.append("Attribution required in Compliance and deliverables.")
    if license.commercial_ok:
        parts.append("Commercial use allowed under recorded terms.")
    else:
        parts.append("Not cleared for commercial use — swap or disclose before shipping.")
    return " ".join(parts)


def clearance_checklist(
    *,
    model_id: str,
    license: LicenseInfo | None,
    templates: str | None = None,
) -> dict[str, Any]:
    """Return the five checklist fields as a dict for APIs and docs."""
    oss_ok = oss_ok_for_license(license)
    commercial_ok = bool(license.commercial_ok) if license is not None else False
    tpl = (templates or "").strip() or "—"
    return {
        "model": model_id,
        "templates": tpl,
        "oss": "okay" if oss_ok else "not okay",
        "oss_ok": oss_ok,
        "commercial": "okay" if commercial_ok else "not okay",
        "commercial_ok": commercial_ok,
        "why": why_for_license(license),
        "license_spdx": license.spdx if license is not None else "unknown",
        "code_spdx": license.code_spdx if license is not None else None,
        "attribution_required": (
            bool(license.attribution_required) if license is not None else True
        ),
    }
