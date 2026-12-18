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


LOOKBOOK_NEW = [
    ("bando204", "2132624368597381597", "SGBODY1-dba1c2ee.9187134f.0246007a.03266a09.a26315f1.dd6b31c0.5fc43ddb.ba26c63b.7e784350.ca9a0cef.5c398b98.bc2d2c58.32175688.9a172612.01f83d44.ad2717eb.a968f6c6.ab85b1e4.ef2513c3.61a642b9.bcbdc322.3e6c15d6.afe7c820.969e1dea.c16b785b.1ca109c3"),
    ("chudvyre_", "2131897564547207300", "SGBODY1-f2c26caf.9187134f.1cf9908b.452ea98b.52e888ed.c5591e92.a02925f9.4ad6ac1f.c411ae2b.5bd25f27.2d02bc5c.39eafc9b.2d3c0db5.cef84f6f.d39ea025.cec44cd0.cc6eb932.1d70a417.a93712f0.84e79dec.1d936876.e2cf81e3.4a8df156.55bc168d.3845e72b.78dbdd55.535c3858.c16b785b.0a4780c5"),
    ("jp_plot2040", "2132215692166402053", "SGBODY1-507502c0.c5c3ad9c.ccab89e0.4fcb2f11.3c950c9c.ee3791e9.9329c037.08d89ab2.244d4dde.1a9d67f6.59a1f2b7.fb969d19"),
    ("chudvyre_", "2131815955139584068", "SGBODY1-bb53d042.07168619.0f29664d.2de666db.2b7db278.ae407e41.0c24c77c.ab0ce5d8.3b5365db.41255628.bec15f6b.4db43c13.a74ebb70.128a6180.3da66ca2.614a7a97.304b6df1.bcbdc322.eb20cc79.969e1dea"),
]
OUTFIT_CODES = {
    "sulez": "SG2-J-YP7CF-MAC00-4M0VR-H7B60-32G18-WG9N0-1702N-T1DD1-F53HV-BEY22-YA0TS-91Q65-WMC8Y-SZMGB-S8RN0-P1JJQ-JGW3B-D0D40-1HGW5-G3V01-NT37Z-G",
    "otouto": "SG2-J-CBYEQ-WCFRA-G6B03-30016-TMM2R-DEG6B-WJ548-160QJ-G6PA8-DSGHA-W09XE-YA1QA-KT0P5-WM4WG-W2MM0-4JG2P-8",
}


def _app_js():
    return (ROOT / "ui" / "app.js").read_text(encoding="utf-8")


def test_body_lookbook_has_ten_verified_presets():
    import re
    js = _app_js()
    block = js[js.index("const BS_LOOKBOOK = ["):]
    block = block[:block.index("\n  ];")]
    codes = re.findall(r"code: '(SGBODY1-[0-9a-f.]+)'", block)
    assert len(codes) == 10
    assert len(set(codes)) == 10
    for who, sid, code in LOOKBOOK_NEW:
        assert code in codes
        assert "https://x.com/%s/status/%s" % (who, sid) in block
        assert re.fullmatch(r"SGBODY1-([0-9a-f]{8}\.)*[0-9a-f]{8}", code)


def test_outfit_lookbook_codes_decode_and_are_wired():
    import outfitshare
    for code in OUTFIT_CODES.values():
        got = outfitshare.read({"code": code})
        assert got["outfits"] and got["outfits"][0]["character"] == "jason"
        assert got["outfits"][0]["kits"]
    js = _app_js()
    for code in OUTFIT_CODES.values():
        assert code in js
    assert "https://x.com/1sulez/status/2132899215604879609" in js
    assert "https://x.com/Otouto100/status/2131768405137269144" in js
    assert "a === 'osh-lookbook'" in js and "oshRead(s.file, p.who, 'code', p.code)" in js
    assert js.count("\x24{ofLookbook(who)}") == 2


def test_wheel_props_panel_reachable_and_findable():
    js = _app_js()
    tools = js[js.index("function wdToolsStage(s, who) {"):]
    tools = tools[:tools.index("\n  }")]
    assert "wpMain(s, who)" in tools
    assert "['Equipment wheel props', [W_EDIT, W_WD, 'Tools & hair'], 'equipment wheel props weapon wheel props mascot heads" in js


def test_plate_studio_uses_only_verified_design_ids():
    import re
    import garageplatedesigns as pd
    assert len(pd.DESIGNS) == 94
    assert sum(1 for d in pd.DESIGNS if d[5]) == 38
    js = _app_js()
    block = js[js.index("const PS_PACKS = ["):]
    block = block[:block.index("\n  ];")]
    ids = re.findall(r"'([0-9a-f]{8})'", block)
    assert len(ids) >= 10
    for d in ids:
        assert d in pd.BY_DESIGN, d
    for needle in ("psStudio(file, designs, exp)", 'data-gb="ps-filter"', 'data-gb="ps-pack"', "psKeep(B.ps, d)",
                   "'All Blank / Clean'", "'All Vice / Classic'", "'Government / Service'", "'Rare / Unlisted Showcase'"):
        assert needle in js, needle
