"""Focused unit tests for the 5 fan-favorite features."""

import json
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import carbuild
import featurelib as fl
import fleetpacks
import garage
import tryonpieces


def _sample_save_bytes(tmp_path):
    """Copy a local decrypted save into tmp_path so real saves are never touched."""
    root = ROOT / "data" / "decrypted-edits"
    if not root.exists():
        pytest.skip("No local decrypted-edits save available")
    for p in sorted(root.rglob("SARC*")):
        if p.is_file() and p.stat().st_size > 10000:
            dst = tmp_path / p.name
            shutil.copy2(p, dst)
            return dst.read_bytes()
    pytest.skip("No SARC save found under data/decrypted-edits")


def test_fleetpacks_all_verified_with_donors():
    packs = fleetpacks.list_packs()
    ids = {p["id"] for p in packs}
    assert {"air_force", "military", "harbor"} <= ids
    for pack in packs:
        assert pack["experimental"] is True
        assert pack["vehicles"]
        for v in pack["vehicles"]:
            mh = int(v["model"], 16)
            assert mh in garage.MODELS
            assert mh in garage.CALLABLE or (pack["widerCall"] and mh in garage.CALLABLE_EXP)
            assert garage._donor(mh, False) is not None


def test_carbuild_validation_rejects_bad_inputs():
    with pytest.raises(fl.FeatureError):
        carbuild.validate_build("not json")
    with pytest.raises(fl.FeatureError):
        carbuild.validate_build({"format": "wrong", "version": 1})
    with pytest.raises(fl.FeatureError):
        carbuild.validate_build({
            "format": carbuild.FORMAT,
            "version": carbuild.VERSION,
            "record": {"raw_b64": "AAAA"},
            "vehicleRow": {},
            "subtree": [],
        })


def test_carbuild_roundtrip_preserves_raw_record_and_garage_apply(tmp_path):
    b = _sample_save_bytes(tmp_path)
    g0 = garage.read(b)
    assert "fleetPacks" in g0 and len(g0["fleetPacks"]) == 3

    v0 = next(
        (v for v in g0["vehicles"] if v.get("key") and v.get("where") == "garage" and v.get("spotId")),
        None,
    )
    if v0 is None:
        pytest.skip("Sample save has no parked garage vehicle")

    exported = carbuild.export_build(b, v0["key"])
    assert exported["filename"].endswith(".sgcar.json")
    # Ensure JSON round-trip works cleanly
    payload = json.loads(json.dumps(exported["build"]))
    assert payload["format"] == carbuild.FORMAT
    assert payload["version"] == carbuild.VERSION

    # Preview replace
    prev = carbuild.preview_build(b, payload, target={"replace": v0["key"]})
    assert prev["ok"] is True
    assert prev["refused"] is None
    assert prev["summary"]["rawBytes"] == payload["meta"]["rawBytes"]

    # Apply via garage.apply (same path Save uses!)
    b2, log = garage.apply(b, {"buildImports": [{"build": payload, "target": {"replace": v0["key"]}}]})
    assert any("Imported car build" in line for line in log)

    g2 = garage.read(b2)
    assert len(g2["vehicles"]) == len(g0["vehicles"])
    v2 = next(v for v in g2["vehicles"] if v.get("spotId") == v0["spotId"])
    assert v2["key"] != v0["key"]  # fresh SaveKey assigned

    re_exported = carbuild.export_build(b2, v2["key"])
    assert re_exported["build"]["record"]["raw_b64"] == payload["record"]["raw_b64"]
    assert re_exported["build"]["meta"]["vehicleBitSets"] == payload["meta"]["vehicleBitSets"]
    assert re_exported["build"]["meta"]["childRows"] == payload["meta"]["childRows"]


def test_ui_lookbook_stance_and_demon_claws_wired():
    js = (ROOT / "ui" / "app.js").read_text(encoding="utf-8")
    # Community Lookbook verified creators & codes
    for needle in (
        "BS_LOOKBOOK",
        "https://x.com/bando204/status/2133688361130906078",
        "https://x.com/drilleh/status/2133356919955828792",
        "https://x.com/Ryang6294796/status/2132616093692747865",
        "https://x.com/Ryang6294796/status/2132616245690175659",
        "https://x.com/mgabparra/status/2131851561492226408",
        "https://x.com/SirJosephWindsr/status/2132060017071141177",
        "ST_STANCE_PRESETS",
        "st-stance-preset",
        "NL_DEMON_PRESETS",
        "b44fbbd1",
        "759d771d",
        "ga-add-fleet-pack",
        "/api/garage/buildfile/export",
        "/api/garage/buildfile/import",
    ):
        assert needle in js, f"Missing {needle} in ui/app.js"

    # Verify Demon Claws & Demon Horns IDs exist in tryonpieces.py
    tp_src = (ROOT / "engine" / "tryonpieces.py").read_text(encoding="utf-8")
    assert "b44fbbd1" in tp_src
    assert "759d771d" in tp_src
    assert "566c6919" in tp_src
