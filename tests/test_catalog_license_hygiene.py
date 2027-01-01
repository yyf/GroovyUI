"""Catalog license hygiene gates for the OSS seed registry."""

from __future__ import annotations

from groovy.registry.catalog import ModelCatalog

FORBIDDEN_SPDX = {"", "TBD", "UNKNOWN", "N/A", "NONE", "TODO"}


def test_seed_catalog_license_hygiene() -> None:
    catalog = ModelCatalog()
    models = catalog.all(include_drafts=True)
    assert models, "expected seed catalog entries"

    for manifest in models:
        lic = manifest.license
        spdx = (lic.spdx or "").strip()
        assert spdx, manifest.id
        assert spdx.upper() not in FORBIDDEN_SPDX, f"{manifest.id} has placeholder SPDX {spdx!r}"
        assert 0.0 < lic.confidence <= 1.0, manifest.id

        upper = spdx.upper()
        if "NC" in upper or upper.startswith("LICENSEREF-STABILITYAI") or "COMMUNITY-ADAPTER" in upper:
            if "NC" in upper or "NONCOMMERCIAL" in upper.replace("-", ""):
                assert lic.commercial_ok is False, manifest.id
        if upper.startswith("CC-BY"):
            assert lic.attribution_required is True, manifest.id
        if lic.confidence < 0.8:
            assert (lic.notes or "").strip(), f"{manifest.id} low confidence needs notes"
        if lic.commercial_ok and ("NC" in upper or "NONCOMMERCIAL" in upper.replace("-", "")):
            raise AssertionError(f"{manifest.id} NC SPDX cannot be commercial_ok")
        if lic.code_spdx:
            assert lic.code_spdx.strip(), manifest.id
        if spdx == "LicenseRef-Unverified":
            assert lic.commercial_ok is False, manifest.id


def test_known_license_corrections() -> None:
    catalog = ModelCatalog()

    rawnet = catalog.get("rawnet2-asvspoof")
    assert rawnet is not None
    assert rawnet.license.spdx == "LicenseRef-Unverified"
    assert rawnet.license.commercial_ok is False

    diffsinger = catalog.get("diffsinger-opencpop")
    assert diffsinger is not None
    assert diffsinger.license.spdx == "CC-BY-NC-ND-4.0"
    assert diffsinger.license.commercial_ok is False
    assert diffsinger.license.attribution_required is True

    for model_id in ("demucs-v4", "demucs-v4-ht", "demucs-v4-objects"):
        card = catalog.get(model_id)
        assert card is not None, model_id
        assert card.license.commercial_ok is False, model_id
        assert card.license.confidence < 0.8, model_id
        assert card.license.notes

    rvc = catalog.get("rvc-v2-base")
    assert rvc is not None
    assert rvc.license.commercial_ok is False
    assert rvc.license.code_spdx == "MIT"

    uvr = catalog.get("uvr-mdx-net")
    assert uvr is not None
    assert uvr.license.attribution_required is True

    fission = catalog.get("stem-fission-v1-small")
    assert fission is not None
    assert fission.license.spdx == "MIT"
    assert fission.license.code_spdx == "MIT"
    assert fission.license.commercial_ok is True
    assert fission.license.confidence >= 0.8
    notes = (fission.license.notes or "").lower()
    assert "pupum2d" in notes
    assert "mit" in notes

    seamless = catalog.get("seamless-m4t-v2-large")
    assert seamless is not None
    assert seamless.license.code_spdx == "MIT"
    assert seamless.license.commercial_ok is False
