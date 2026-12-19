"""Whole-Car Build Files (#519): lossless export and import of a complete GTA VI vehicle record.

Unlike SGV share codes (which strip trackers, trunk contents, VehicleBitSets, and non-catalogue
words), a Whole-Car Build File (.sgcar.json) captures:
  - The complete raw binary vehicle record from SEC_VEH (base64-encoded, preserved byte-for-byte)
  - The full vehicle inventory row (including VehicleBitSets, preset, repair costs, owner, etc.)
  - The complete child inventory subtree (trunk storage, trunk contents, mods, wear, cargo/trackers)

On import, fresh SaveKey, SerialNumber, and GUIDs are generated for the destination save (with
parent GUIDs inside the subtree remapped cleanly) and the vehicle is placed into a chosen empty
garage spot or replaces an existing parked car without corrupting slot ownership.
"""

import base64
import datetime
import hashlib
import json
import struct
import zlib

import featurelib as fl
import garage as g

FORMAT = "sg-car-build"
VERSION = 1
MAX_FILE_BYTES = 2 * 1024 * 1024
M32 = 0xFFFFFFFF
M64 = 0xFFFFFFFFFFFFFFFF


def _s64(x):
    x &= M64
    return x - (1 << 64) if x >= (1 << 63) else x


def _fresh_guid(seed, taken):
    """Generate a deterministic, collision-free signed 64-bit inventory GUID."""
    n = 0
    while True:
        h = hashlib.sha256(("sg-car-build-guid:%s:%d" % (seed, n)).encode()).digest()
        val = _s64(int.from_bytes(h[:8], "little"))
        if val not in (0, -1) and val not in taken:
            taken.add(val)
            return val
        n += 1


def _err(code, detail=None):
    e = fl.FeatureError(code)
    if detail is not None:
        e.detail = detail
    return e


def _safe_filename(label, key_hex):
    clean = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in (label or "vehicle"))
    clean = "-".join(part for part in clean.split("-") if part)[:48] or "vehicle"
    return "%s-%s.sgcar.json" % (clean, key_hex)


def _row_to_json(row):
    if row["list"] == 1 and "cols" not in row:
        src_cols = dict(zip(g.MAIN_COLUMNS, (row["guid"], row["parent"], row["item"], row["slot"], row["qty"], row["eq"])))
    else:
        src_cols = row["cols"]
    cols = {}
    for k, val in src_cols.items():
        if isinstance(val, (bool, int, str)) or val is None:
            cols[k] = val
        elif isinstance(val, (bytes, bytearray)):
            cols[k] = {"$bytes_b64": base64.b64encode(bytes(val)).decode("ascii")}
        else:
            cols[k] = val
    return {
        "list": int(row["list"]),
        "guid": int(row["guid"]),
        "parent_guid": int(row["parent_guid"]),
        "cols": cols,
    }


def _row_from_json(entry):
    if not isinstance(entry, dict):
        raise _err("build_bad_file", "row")
    lst = entry.get("list")
    if lst not in (1, 2):
        raise _err("build_bad_file", "row_list")
    guid = entry.get("guid")
    pguid = entry.get("parent_guid")
    cols_in = entry.get("cols")
    if not isinstance(guid, int) or not isinstance(pguid, int) or not isinstance(cols_in, dict):
        raise _err("build_bad_file", "row_fields")
    expected_cols = g.VEH_COLUMNS if lst == 2 else g.MAIN_COLUMNS
    cols = {}
    for k in expected_cols:
        if k not in cols_in:
            raise _err("build_bad_file", "missing_col:%s" % k)
        val = cols_in[k]
        if isinstance(val, dict) and "$bytes_b64" in val:
            val = base64.b64decode(val["$bytes_b64"])
        cols[k] = val
    return {
        "list": lst,
        "guid": guid,
        "parent_guid": pguid,
        "cols": cols,
    }


def export_build(b, key):
    """Export the complete raw vehicle build for SaveKey key (8-hex string or int)."""
    k = g._hexid(key, "bad_request")
    if not k:
        raise _err("bad_request")
    s = fl.Save(b)
    v = g._view(s.text(g.SEC_INV))
    try:
        recs = fl.payload(s.text(g.SEC_VEH), g.SEC_VEH)[g.K_RECORDS]
        if not isinstance(recs, list):
            raise ValueError
    except Exception:
        raise _err("garage_layout")

    rows = [r for r in v["vehicles"] if (r["cols"][g.V_KEY] & M32) == k]
    if not rows:
        raise _err("stale_item")
    if len(rows) > 1:
        raise _err("record_shared")
    row = rows[0]

    hits = [
        rec for rec in recs
        if isinstance(rec, dict) and isinstance(rec.get(g.K_REC_ID), int) and (rec[g.K_REC_ID] & M32) == k
    ]
    if not hits:
        raise _err("share_no_record")
    if len(hits) > 1:
        raise _err("record_shared")
    rec = hits[0]
    raw = g._record_raw(rec)
    if raw is None:
        raise _err("share_no_record")

    mh = g._record_model(raw)
    m = g.MODELS.get(mh) if mh is not None else None
    label = (m["label"] if m else None) or ("%08x" % mh if mh is not None else "%08x" % k)
    words = g.record_words(raw) or []
    plate_info = g.record_plate(raw)
    plate_txt = ""
    if plate_info:
        p8 = plate_info[2].decode("latin-1").rstrip("\x00 ").strip()
        if p8 and p8 != "BOB  RU":
            plate_txt = p8

    sub = g._subtree(v, row["guid"])
    children = [r for r in sub if r["guid"] != row["guid"]]

    key_hex = "%08x" % k
    build = {
        "format": FORMAT,
        "version": VERSION,
        "exportedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": label,
        "model": ("%08x" % mh) if mh is not None else None,
        "plate": plate_txt,
        "meta": {
            "vehicleBitSets": int(row["cols"][g.V_BITS]),
            "wordCount": len(words),
            "rawBytes": len(raw),
            "childRows": len(children),
        },
        "vehicleRow": _row_to_json(row),
        "subtree": [_row_to_json(r) for r in children],
        "record": {
            "version": int(rec.get(g.K_REC_VER, 1)),
            "crc": zlib.crc32(raw) & M32,
            "raw_b64": base64.b64encode(raw).decode("ascii"),
        },
    }
    return {
        "build": build,
        "filename": _safe_filename(label, key_hex),
    }


def validate_build(obj):
    """Validate and normalize a parsed Whole-Car Build JSON object."""
    if isinstance(obj, (str, bytes, bytearray)):
        if len(obj) > MAX_FILE_BYTES:
            raise _err("build_too_large")
        try:
            obj = json.loads(obj)
        except Exception:
            raise _err("build_bad_file", "json")
    if not isinstance(obj, dict):
        raise _err("build_bad_file", "object")
    if obj.get("format") != FORMAT or obj.get("version") != VERSION:
        raise _err("build_bad_file", "format")

    rec = obj.get("record")
    if not isinstance(rec, dict) or not isinstance(rec.get("raw_b64"), str):
        raise _err("build_bad_file", "record")
    try:
        raw = base64.b64decode(rec["raw_b64"], validate=True)
    except Exception:
        raise _err("build_bad_file", "raw_b64")
    if len(raw) < 32 or struct.unpack_from("<I", raw, 0)[0] != len(raw):
        raise _err("build_bad_file", "raw_length")
    crc = zlib.crc32(raw) & M32
    if rec.get("crc") is not None and (int(rec["crc"]) & M32) != crc:
        raise _err("build_bad_file", "crc_mismatch")

    veh_row = _row_from_json(obj.get("vehicleRow"))
    if veh_row["list"] != 2:
        raise _err("build_bad_file", "vehicle_row_list")
    sub_in = obj.get("subtree")
    if not isinstance(sub_in, list) or len(sub_in) > 512:
        raise _err("build_bad_file", "subtree")
    children = [_row_from_json(r) for r in sub_in]

    known = {veh_row["guid"]}
    pending = list(children)
    ordered = []
    while pending:
        progressed = False
        nxt = []
        for r in pending:
            if r["parent_guid"] in known:
                known.add(r["guid"])
                ordered.append(r)
                progressed = True
            else:
                nxt.append(r)
        if not progressed:
            raise _err("build_bad_file", "orphan_child")
        pending = nxt

    mh = g._record_model(raw)
    m = g.MODELS.get(mh) if mh is not None else None
    label = obj.get("label") or (m["label"] if m else None) or (("%08x" % mh) if mh is not None else "Vehicle")
    plate_info = g.record_plate(raw)
    plate_txt = ""
    if plate_info:
        p8 = plate_info[2].decode("latin-1").rstrip("\x00 ").strip()
        if p8 and p8 != "BOB  RU":
            plate_txt = p8

    return {
        "label": str(label)[:100],
        "model": ("%08x" % mh) if mh is not None else None,
        "plate": plate_txt,
        "raw": raw,
        "crc": crc,
        "rec_version": int(rec.get("version", 1)),
        "veh_row": veh_row,
        "children": ordered,
        "words": g.record_words(raw) or [],
        "bits": int(veh_row["cols"][g.V_BITS]),
    }


def _find_free_spots(v):
    """Return list of (pid, ambient, spot_idx, spot_id) for all free spots in owned garages."""
    garages = g._garages(v)
    main_set = {(x["pid"], x["ambient"]) for x in garages}
    used = set()
    for r in v["vehicles"]:
        where, spot = g._locate_vehicle(v, r, main_set)
        if where in ("garage", "exclusive") and spot is not None:
            used.add(spot)
    free = []
    for x in garages:
        if x["ambient"] or x.get("kind") == "edition":
            continue
        cap = x.get("spots") or x.get("capacity") or 0
        for idx in range(cap):
            sp = (x["pid"], False, idx)
            if sp not in used:
                free.append((x["pid"], False, idx, "%08x:%d" % (x["pid"] & M32, idx)))
    return free


def _parse_spot_id(spot_id):
    parts = str(spot_id or "").split(":")
    if len(parts) == 2:
        return int(parts[0], 16) & M32, False, int(parts[1])
    if len(parts) == 3 and parts[1] == "ambient":
        return int(parts[0], 16) & M32, True, int(parts[2])
    raise _err("bad_spot")


def preview_build(b, obj, target=None):
    """Validate a Whole-Car Build File against save b without modifying anything."""
    parsed = validate_build(obj)
    s = fl.Save(b)
    v = g._view(s.text(g.SEC_INV))
    free = _find_free_spots(v)
    veh_count = len(v["vehicles"])

    refused = None
    resolved_target = None
    if isinstance(target, dict) and target.get("replace"):
        rk = g._hexid(target["replace"], "bad_request")
        hits = [r for r in v["vehicles"] if (r["cols"][g.V_KEY] & M32) == rk]
        if not hits:
            refused = "stale_item"
        else:
            main_set = {(x["pid"], x["ambient"]) for x in g._garages(v)}
            where, spot = g._locate_vehicle(v, hits[0], main_set)
            if where != "garage" or spot is None:
                refused = "bad_spot"
            else:
                resolved_target = {"mode": "replace", "key": "%08x" % rk, "spot": "%08x:%d" % (spot[0] & M32, spot[2])}
    else:
        if veh_count >= g.MAX_VEHICLES:
            refused = "garage_full"
        elif isinstance(target, dict) and target.get("spot") and target["spot"] != "auto":
            try:
                pid, amb, idx = _parse_spot_id(target["spot"])
            except fl.FeatureError:
                refused = "bad_spot"
            else:
                if not any(x[0] == pid and x[1] == amb and x[2] == idx for x in free):
                    refused = "spot_taken"
                else:
                    resolved_target = {"mode": "spot", "spot": target["spot"]}
        else:
            if not free:
                refused = "no_free_spot"
            else:
                resolved_target = {"mode": "spot", "spot": free[0][3]}

    return {
        "ok": refused is None,
        "refused": refused,
        "target": resolved_target,
        "summary": {
            "label": parsed["label"],
            "model": parsed["model"],
            "plate": parsed["plate"],
            "rawBytes": len(parsed["raw"]),
            "wordCount": len(parsed["words"]),
            "childRows": len(parsed["children"]),
            "vehicleBitSets": parsed["bits"],
        },
        "freeSpots": [x[3] for x in free],
        "vehicleCount": veh_count,
        "maxVehicles": g.MAX_VEHICLES,
    }


def apply_build(b, obj, target=None):
    """Import a Whole-Car Build File into save bytes b, returning (new_bytes, summary)."""
    parsed = validate_build(obj)
    b_work = b

    s0 = fl.Save(b_work)
    v0 = g._view(s0.text(g.SEC_INV))
    garages0 = g._garages(v0)
    main_set0 = {(x["pid"], x["ambient"]) for x in garages0}

    dest_spot = None
    replaced_key = None
    if isinstance(target, dict) and target.get("replace"):
        rk = g._hexid(target["replace"], "bad_request")
        hits = [r for r in v0["vehicles"] if (r["cols"][g.V_KEY] & M32) == rk]
        if not hits:
            raise _err("stale_item")
        where, spot = g._locate_vehicle(v0, hits[0], main_set0)
        if where != "garage" or spot is None:
            raise _err("bad_spot")
        dest_spot = spot
        replaced_key = "%08x" % rk
        spot_str = ("%08x:ambient:%d" if spot[1] else "%08x:%d") % (spot[0] & M32, spot[2])
        b_work, _ = g.apply(b_work, {"remove": [spot_str]})
    else:
        if len(v0["vehicles"]) >= g.MAX_VEHICLES:
            raise _err("garage_full")
        free = _find_free_spots(v0)
        if isinstance(target, dict) and target.get("spot") and target["spot"] != "auto":
            pid, amb, idx = _parse_spot_id(target["spot"])
            if not any(x[0] == pid and x[1] == amb and x[2] == idx for x in free):
                raise _err("spot_taken")
            dest_spot = (pid, amb, idx)
        else:
            if not free:
                raise _err("no_free_spot")
            dest_spot = (free[0][0], free[0][1], free[0][2])

    s = fl.Save(b_work)
    inv_t = s.text(g.SEC_INV)
    v = g._view(inv_t)
    vt = s.text(g.SEC_VEH)
    whole = fl.payload(vt, g.SEC_VEH)
    recs = whole[g.K_RECORDS]

    taken_guids = {r["guid"] for r in v["rows"]} | set(v["parents"])
    taken_keys = {(r["cols"][g.V_KEY] & M32) for r in v["vehicles"]} | {
        (rec[g.K_REC_ID] & M32) for rec in recs if isinstance(rec, dict) and isinstance(rec.get(g.K_REC_ID), int)
    }
    taken_serials = {(r["cols"][g.V_SERIAL] & M32) for r in v["vehicles"]}

    seed = "%08x:%08x:%d:%d" % (parsed["crc"], dest_spot[0], dest_spot[2], len(v["vehicles"]))
    new_key = g._fresh32(seed + ":key", taken_keys)
    new_serial = g._fresh32(seed + ":serial", taken_serials)

    gar_obj = next((x for x in g._garages(v) if x["pid"] == dest_spot[0] and x["ambient"] == dest_spot[1]), None)
    if gar_obj is None:
        raise _err("bad_spot")
    garage_parent_guid = (gar_obj.get("row") or {}).get("guid") or gar_obj.get("guid") or v.get("veh_parent_guid")
    if garage_parent_guid is None:
        for ex in v["vehicles"]:
            garage_parent_guid = ex["parent_guid"]
            break
    if garage_parent_guid is None:
        raise _err("garage_layout")

    guid_map = {}
    old_root_guid = parsed["veh_row"]["guid"]
    new_root_guid = _fresh_guid(seed + ":root", taken_guids)
    guid_map[old_root_guid] = new_root_guid

    new_rows = []
    root_cols = dict(parsed["veh_row"]["cols"])
    root_cols[g.G] = new_root_guid
    root_cols[g.V_KEY] = new_key if new_key < (1 << 31) else new_key - (1 << 32)
    root_cols[g.V_SERIAL] = new_serial if new_serial < (1 << 31) else new_serial - (1 << 32)
    root_cols[g.V_PROP] = dest_spot[0] if dest_spot[0] < (1 << 31) else dest_spot[0] - (1 << 32)
    spot_hash = g.SPOT[dest_spot[2]] if dest_spot[2] < len(g.SPOT) else root_cols[g.S]
    root_cols[g.S] = spot_hash
    root_cols[g.V_PARK] = 0
    root_entry = dict(root_cols)
    root_entry["list"] = 2
    root_entry["parent_guid"] = garage_parent_guid
    new_rows.append(root_entry)

    for idx_c, ch in enumerate(parsed["children"]):
        new_cg = _fresh_guid("%s:ch:%d" % (seed, idx_c), taken_guids)
        guid_map[ch["guid"]] = new_cg
        ch_cols = dict(ch["cols"])
        ch_cols[g.G] = new_cg
        ch_entry = dict(ch_cols)
        ch_entry["list"] = ch["list"]
        ch_entry["parent_guid"] = guid_map[ch["parent_guid"]]
        new_rows.append(ch_entry)

    inv_t2, _np, _it, _mn, _vh = g._write_inventory(inv_t, v, new_rows)

    raw = parsed["raw"]
    crc = parsed["crc"]
    ver = parsed["rec_version"]
    signed_key = new_key if new_key < (1 << 31) else new_key - (1 << 32)
    a, z = fl.walk(vt, fl.CODE, fl.key(g.SEC_VEH), g.K_RECORDS)
    tok = b'{"%s":%d,"%s":%d,"%s":%d,"%s":{"$content":"char_array","$data":[%s]}}' % (
        g.K_REC_ID.encode(), signed_key,
        g.K_REC_VER.encode(), ver,
        g.K_REC_CRC.encode(), crc,
        g.K_REC_BYTES.encode(), b",".join(b"%d" % x for x in raw),
    )
    vt2 = vt[:z - 1] + (b"," if z - a > 2 else b"") + tok + vt[z - 1:]

    s.set_text(g.SEC_INV, inv_t2)
    s.set_text(g.SEC_VEH, vt2)
    out = s.build()

    s_chk = fl.Save(out)
    v_chk = g._view(s_chk.text(g.SEC_INV))
    chk_rows = [r for r in v_chk["vehicles"] if (r["cols"][g.V_KEY] & M32) == new_key]
    if len(chk_rows) != 1:
        raise _err("verify_failed")
    chk_recs = fl.payload(s_chk.text(g.SEC_VEH), g.SEC_VEH)[g.K_RECORDS]
    chk_hits = [r for r in chk_recs if isinstance(r, dict) and (r.get(g.K_REC_ID, -1) & M32) == new_key]
    if len(chk_hits) != 1 or g._record_raw(chk_hits[0]) != raw:
        raise _err("verify_failed")

    spot_str = ("%08x:ambient:%d" if dest_spot[1] else "%08x:%d") % (dest_spot[0] & M32, dest_spot[2])
    return out, {
        "key": "%08x" % new_key,
        "label": parsed["label"],
        "model": parsed["model"],
        "spot": spot_str,
        "replaced": replaced_key,
        "rawBytes": len(raw),
        "childRows": len(parsed["children"]),
    }
