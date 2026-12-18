"""Focused tests for the Wave 2 fan-favorite features (Ink Theme Packs, Style Shuffle, Matching Mission Fits,
Flame Garage Packs, One-Click Archetypes). Read-only: catalogues are checked against the engine's data, the page code
is checked for its wiring. No save is read or written."""

import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
ENGINE = ROOT / "engine"

import sys
sys.path.insert(0, str(ENGINE))

import outfitdata  # noqa: E402
import tattoodata  # noqa: E402
import tattoos  # noqa: E402
import garagemods  # noqa: E402
import weather  # noqa: E402


def _wave2():
    """The catalogues in ui/wave2.js, read by running it with a stub window (node)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    script = ("global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify(window.SG_WAVE2));")
    out = subprocess.run([node, "-e", script, str(UI / "wave2.js")], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _app():
    return (UI / "app.js").read_text(encoding="utf-8")


def test_ink_theme_packs_ids_exist_and_sizes():
    w2 = _wave2()
    packs = w2["INK_PACKS"]
    assert {p["name"] for p in packs} >= {"Skulls & Death", "Roses & Florals", "Snakes & Dragons", "Money & Vice",
                                          "Pinups", "Daggers & Weapons", "Animals"}
    for p in packs:
        for who in ("lucia", "jason"):
            ids = p[who]
            assert 6 <= len(ids) <= 10, (p["id"], who, len(ids))
            assert len(set(ids)) == len(ids)
            for i in ids:
                assert i in tattoodata.TATTOOS, i
                assert tattoodata.TATTOOS[i][0] == who, (i, who)
                assert int(i, 16) in tattoos.OFFER
    app = _app()
    assert tattoos.SEEN_MOST == 17
    assert "w2InkStrip(s, who)" in app and "function w2InkApply(" in app
    assert "if (worn >= cap) { over++; continue; }" in app          # the 17-cap warning is wired
    assert "Warning: {0} left out, because that would go past the {1} tattoos" in app
    assert "op: 'add'" in app.split("function w2InkApply(")[1].split("function w2InkUndo(")[0]


def test_matching_mission_fits_pairs_exist_for_both():
    w2 = _wave2()
    by_id = {o["id"]: o for o in outfitdata.OUTFITS}
    fits = w2["MISSION_FITS"]
    assert len(fits) >= 28
    names = {f["name"] for f in fits}
    assert {"The Cartel Heist", "VCIA Takedown", "Police", "Jumpsuit", "Party Hard", "Ocean Beach"} <= names
    for f in fits:
        for who in ("lucia", "jason"):
            o = by_id.get(f[who])
            assert o is not None, f
            assert o["who"] == who, f
            assert (o.get("mission") or o.get("name")) == f["name"], (f, o.get("mission"), o.get("name"))
    app = _app()
    assert "w2FitsGallery(s)" in app and "function w2FitApply(" in app
    body = app.split("function w2FitApply(")[1].split("function w2FitUndo(")[0]
    assert "ofSetDraft(" in body and "no free outfit slot" in body


def test_flame_garage_packs_options_exist():
    w2 = _wave2()
    exhaust = set()
    livery = set()
    for mods in garagemods.MODS.values():
        e = mods.get("exhaust_vfx")
        if e:
            exhaust |= {e[1][i:i + 8] for i in range(0, len(e[1]), 8)}
        lv = mods.get("livery")
        if lv:
            livery |= {lv[0][i:i + 8] for i in range(0, len(lv[0]), 8)}
    for c in w2["FLAME_COLORS"]:
        assert c["id"] in exhaust, c
        assert garagemods.NAMES.get(c["name"]) == c["id"], c
    for c in w2["FLAME_LICK"]:
        assert c["id"] in livery, c
    for p in w2["FLAME_PACKS"]:
        assert p["colors"] and all(c in exhaust for c in p["colors"]), p
        assert all(c in livery for c in p.get("livery", [])), p
    assert {p["name"] for p in w2["FLAME_PACKS"]} >= {"Neon Blue", "Toxic Green", "Vice Pink / Purple",
                                                     "Inferno Red / Yellow", "Flame Lick Showcase"}
    app = _app()
    assert "w2FlamePanel(file)" in app and "function w2FlameApply(" in app and "function w2FlameUndo(" in app
    assert "Mod shop writes haven’t been tested on a PS5 yet" in app


def test_style_shuffle_and_archetypes_wiring():
    app = _app()
    for fn in ("function w2ShuffleCard(", "function w2ShuffleRoll(", "function w2ShuffleApply(",
               "function w2ArchPanel(", "async function w2ArchApply(", "function w2ArchUndo("):
        assert fn in app, fn
    assert app.count((chr(36) + "{w2ShuffleCard(s, who)}")) == 1               # Saved outfits
    assert app.count("how + w2ShuffleCard(s, who) + head") == 1                 # Barber & salon
    assert "w2ArchPanel(s)" in app
    assert 'src="wave2.js"' in (UI / "index.html").read_text(encoding="utf-8")
    shuffle = app.split("function w2ShuffleApply(")[1].split("// ---- 3.")[0]
    assert "ofSetDraft(" in shuffle and "bbSetPick(" in shuffle
    arch = app.split("async function w2ArchApply(")[1].split("function w2ArchUndo(")[0]
    for key in ("d.money[key]", "setGunPick(", "d.missingAmmo", "d.world.weather", "d.world.time", "ofSetDraft(",
                "gbApplyOne(", "gaAddFleetPack("):
        assert key in arch, key
    w2 = _wave2()
    ids = {a["id"] for a in w2["ARCHETYPES"]}
    assert ids == {"kingpin", "racer", "beach", "chaos"}
    types = {t["id"] for t in weather.TYPES}
    by_id = {o["id"]: o for o in outfitdata.OUTFITS}
    for a in w2["ARCHETYPES"]:
        assert a["weather"] in types
        assert 0 <= a["time"]["hour"] <= 23
        for who in ("lucia", "jason"):
            assert by_id[a["outfits"][who]]["who"] == who


def test_wave2_scripts_parse():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    for f in ("app.js", "wave2.js"):
        r = subprocess.run([node, "--check", str(UI / f)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

