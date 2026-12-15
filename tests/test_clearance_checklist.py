from __future__ import annotations

from groovy.registry.clearance import clearance_checklist, oss_ok_for_license, why_for_license
from groovy.registry.models import LicenseInfo


def test_oss_ok_rejects_placeholder() -> None:
    assert oss_ok_for_license(LicenseInfo(spdx="LicenseRef-Placeholder", commercial_ok=False)) is False
    assert oss_ok_for_license(LicenseInfo(spdx="MIT", commercial_ok=True)) is True


def test_clearance_checklist_five_fields() -> None:
    lic = LicenseInfo(
        spdx="CC-BY-4.0",
        code_spdx="Apache-2.0",
        commercial_ok=True,
        attribution_required=True,
        notes="Credit Magenta RealTime / Google DeepMind.",
    )
    check = clearance_checklist(
        model_id="mrt2_small",
        license=lic,
        templates="text-to-midi",
    )
    assert check["model"] == "mrt2_small"
    assert check["templates"] == "text-to-midi"
    assert check["oss"] == "okay"
    assert check["commercial"] == "okay"
    assert "Magenta" in check["why"]


def test_why_falls_back_when_notes_missing() -> None:
    lic = LicenseInfo(spdx="MIT", commercial_ok=False, attribution_required=False)
    why = why_for_license(lic)
    assert "MIT" in why
    assert "commercial" in why.lower()
