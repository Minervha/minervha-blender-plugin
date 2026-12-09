"""Tests for `wlsave_export._inject_baked_texture` — what the bake pre-pass keeps after a bake.

Regression (No Tell Motel, 2026-12-09): a graffiti image feeds Base Color + Alpha directly and
Roughness through a ColorRamp. Roughness gets baked; the old injection dropped every texture that
touched Roughness, so the graffiti image left with its albedo and mask -> white quads in game.
A bake must only take over ITS slot; the source image keeps its other uses.

Pure Python (no bpy). Run:  python tests/test_bake_inject.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "minervha_material_exporter"))

import mapper  # noqa: E402
import wlsave_export  # noqa: E402


def _graffiti_norm():
    return {
        "name": "Stain_Decal.005", "alphaLinked": True,
        "textures": [{"name": "graffiti.png", "fileKind": "path", "path": "/t/graffiti.png",
                      "basename": "graffiti.png", "slots": ["Alpha", "Base Color", "Roughness"],
                      "directSlots": ["Alpha", "Base Color"], "mapping": None}],
    }


def _baked(slot, path="/b/rough.jpg"):
    return {"name": "baked", "fileKind": "path", "path": path, "basename": os.path.basename(path),
            "slots": [slot], "mapping": None, "baked": True}


def _channels(norm):
    m = mapper.map_material(norm)
    return {t["channel"]: t["basename"] for t in m["textures"]}, m


def test_bake_keeps_source_other_channels():
    norm = _graffiti_norm()
    wlsave_export._inject_baked_texture(norm, "Roughness", _baked("Roughness"))
    ch, m = _channels(norm)
    assert ch.get("diffuse") == "graffiti.png", ch
    assert ch.get("roughness") == "rough.jpg", ch
    assert m["entry"]["type"] == "Masked", m["entry"]["type"]
    assert not m["report"]["needsBake"], m["report"]["needsBake"]


def test_baked_slot_removed_from_source():
    norm = _graffiti_norm()
    wlsave_export._inject_baked_texture(norm, "Roughness", _baked("Roughness"))
    src = [t for t in norm["textures"] if not t.get("baked")][0]
    assert "Roughness" not in src["slots"], src
    assert src["directSlots"] == ["Alpha", "Base Color"], src


def test_source_used_only_by_baked_slot_is_dropped():
    norm = {"name": "m", "textures": [
        {"name": "noise.png", "fileKind": "path", "path": "/t/noise.png", "basename": "noise.png",
         "slots": ["Roughness"], "directSlots": [], "mapping": None}]}
    wlsave_export._inject_baked_texture(norm, "Roughness", _baked("Roughness"))
    assert [t["name"] for t in norm["textures"]] == ["baked"], norm["textures"]


def test_multi_texture_diffuse_bake_keeps_normal():
    # Two layered fabrics feed Base Color (baked to merge); the first one also is the normal map.
    norm = {"name": "m", "textures": [
        {"name": "a.png", "fileKind": "path", "path": "/t/a.png", "basename": "a.png",
         "slots": ["Base Color", "Normal"], "directSlots": ["Base Color", "Normal"], "mapping": None},
        {"name": "b.png", "fileKind": "path", "path": "/t/b.png", "basename": "b.png",
         "slots": ["Base Color"], "directSlots": ["Base Color"], "mapping": None}]}
    wlsave_export._inject_baked_texture(norm, "Base Color", _baked("Base Color", "/b/diff.png"))
    ch, _ = _channels(norm)
    assert ch == {"diffuse": "diff.png", "normal": "a.png"}, ch


def test_legacy_texture_without_direct_slots():
    norm = {"name": "m", "textures": [
        {"name": "x.png", "fileKind": "path", "path": "/t/x.png", "basename": "x.png",
         "slots": ["Base Color", "Roughness"], "mapping": None}]}
    wlsave_export._inject_baked_texture(norm, "Roughness", _baked("Roughness"))
    src = norm["textures"][1]
    assert src["slots"] == ["Base Color"] and "directSlots" not in src, src


def run():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    fails = []
    for t in tests:
        try:
            t()
        except AssertionError as e:
            fails.append((t.__name__, str(e)))
    if fails:
        print(f"BAKE INJECT FAILED — {len(fails)} failure(s):")
        for name, msg in fails:
            print(f"  {name}: {msg}")
        sys.exit(1)
    print(f"BAKE INJECT OK — {len(tests)} tests passed")


if __name__ == "__main__":
    run()
