# Save Garage - Copyright (C) 2026 NotHGM / d3n4c3 - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Equipment-wheel hats, glasses and masks (Save Garage feature module, Wardrobe; experimental).

WHERE IT LIVES (ScriptOutfits section e20d2759)
  Under $0x24d043f2 > $0xe20d2759 > $0x45a134ec:
    $0x49c1a68a: the wheel. Rows of {$0x3e226822 InventoryId, $0x91e5dfe8 ItemCategory, $0x063fa3f2 item}.
      InventoryId is 3221225475 (Jason) or 3221225474 (Lucia). Category and item are signed 32-bit ints; 0 is empty.
      Each of hats / glasses / face-covers has 3 rows per character (docs/outfit-notes.md).
    $0x3614fa8b: last-worn piece per category (not written here; the PS5 mask test only changed a wheel row).

CATEGORIES (docs/outfit-notes.md)
  851ebbd3 hats (3 rows), 3d13303b glasses (3 rows), 04d4c7f4 face covers / masks (3 rows).

WHAT IT WRITES ({'experimental': True, 'who': 'lucia'|'jason', 'slots': [{category, index, item}]})
  For each pick: the item field of that character's row of that category (index 0..2) is set in place to the signed
  item hash, or 0 to clear. Nothing else in ScriptOutfits changes. PlayerAppearance, look kits and $0xcabbe057 are
  never touched (character swaps stay intact).

CONFIRMED
  Jason's black surgical mask 6fa0a94b on a face-cover wheel row: PS5-tested (docs/outfit-notes.md) — shows on the
  wheel with no inventory row and survives save/load.

NOVELTY HEADS (GitHub #495)
  Wolf b6f2da7a, orange c69879c5 and cat f253ef95 on a face-cover (04d4c7f4) wheel row: PS5 community report on Jason
  — they stay on the wheel. Offered for both characters; may clip on Lucia. Eagle 764295ab is left out (does not render).

UNTESTED
  Hats and glasses on the wheel, and every other mask hash, are offered from the catalogue but not console-tested.

RISK: experimental. Refused: bad_request, experimental_off, layout_changed, not_offered, verify_failed.
"""
import featurelib as fl
import garmentnames
import heistprep
import itemcatalog

FEATURE = 'wheel'
SEC = 0xe20d2759                                   # ScriptOutfits
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_WHEEL = '$0x49c1a68a'
K_INV, K_CAT, K_ITEM = '$0x3e226822', '$0x91e5dfe8', '$0x063fa3f2'
WHO = ('lucia', 'jason')
INV = {'lucia': 3221225474, 'jason': 3221225475}   # 0xC0000002 / 0xC0000003
LOOKS = 0x9653b39d                                # PlayerAppearance — must stay byte-identical
# category hash -> (key, label, wardrobe slot hex for catalogue filter, grade)
CATS = {
    0x851ebbd3: ('hats', 'Hats', 'a037e99f', 'untested'),
    0x3d13303b: ('glasses', 'Glasses', '671df70d', 'untested'),
    0x04d4c7f4: ('masks', 'Masks / face covers', '31ef8d0c', 'mask_ps5'),
}
ROWS_PER = 3
# PS5-confirmed wheel piece (Jason); offered even when not in the catalogue as a wardrobe item
CONFIRMED = {
    0x6fa0a94b: {'who': 'jason', 'cat': 'masks', 'label': 'Black surgical mask', 'grade': 'ps5',
                 'note': 'PS5-confirmed on the equipment wheel with no inventory row (docs/outfit-notes.md).'},
}
# Novelty / mascot heads (#495): offered to both; confirmed on Jason (PS5 community). Eagle 764295ab omitted.
NOVELTY_NOTE = ('PS5 community report on Jason: stays on the wheel. May clip on Lucia. '
                'Eagle mascot head omitted (does not render).')
NOVELTY = {
    0xb6f2da7a: {'cat': 'masks', 'label': 'Wolf mascot head', 'grade': 'ps5', 'note': NOVELTY_NOTE},
    0xc69879c5: {'cat': 'masks', 'label': 'Orange mascot head', 'grade': 'ps5', 'note': NOVELTY_NOTE},
    0xf253ef95: {'cat': 'masks', 'label': 'Cat mascot head', 'grade': 'ps5', 'note': NOVELTY_NOTE},
}


def _signed(h):
    h &= 0xffffffff
    return h - (1 << 32) if h >= (1 << 31) else h


def _u32(v):
    return v & 0xffffffff


def _int_tok(t, vs, ve):
    tok = t[vs:ve]
    try:
        return int(tok), (vs, ve)
    except ValueError:
        raise fl.FeatureError('layout_changed') from None


def _rows(t):
    """[(inv, cat, item, item_span)] of the wheel list, in order."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    lst, _ = fl.member(t, inner_s, K_WHEEL)
    out = []
    for s, _ in fl.elements(t, lst):
        m = fl.members(t, s)
        keys = [k for k, _, _ in m]
        if sorted(keys) != sorted((K_INV, K_CAT, K_ITEM)):
            raise fl.FeatureError('layout_changed')
        vals, spans = {}, {}
        for k, vs, ve in m:
            vals[k], spans[k] = _int_tok(t, vs, ve)
        out.append((vals[K_INV], _u32(vals[K_CAT]), _u32(vals[K_ITEM]), spans[K_ITEM]))
    return out


def _name(item, who):
    if not item:
        return None
    if item in CONFIRMED:
        return CONFIRMED[item]['label']
    if item in NOVELTY:
        return NOVELTY[item]['label']
    return garmentnames.label(item) or None


def _wheel_ok(item, who):
    """True when item is a CONFIRMED or NOVELTY pick offered for who."""
    if item in NOVELTY:
        return True
    return item in CONFIRMED and CONFIRMED[item]['who'] == who


def _catalogue(who):
    """Known pickable props for who: [{id, name, cat, grade, note?}]."""
    letter = 'L' if who == 'lucia' else 'J'
    slot_to_cat = {v[2]: v[0] for v in CATS.values()}
    seen, out = set(), []
    for it in itemcatalog.ITEMS:
        if it.get('k') != 'clothing' or it.get('c') not in (letter, 'LJ'):
            continue
        slot = it.get('s')
        cat = slot_to_cat.get(slot)
        if not cat:
            continue
        try:
            h = int(it['id'], 16) & 0xffffffff
        except (KeyError, ValueError, TypeError):
            continue
        if h in seen:
            continue
        seen.add(h)
        if h in NOVELTY:
            meta = NOVELTY[h]
            out.append({'id': fl.hexid(h), 'name': meta['label'], 'cat': meta['cat'], 'grade': meta['grade'],
                        'note': meta['note']})
            continue
        grade = 'ps5' if h in CONFIRMED and CONFIRMED[h].get('who') == who else 'untested'
        name = garmentnames.label(h) or (it.get('n') or '').split('garment_s01_')[-1].replace('_', ' ') or it['id']
        row = {'id': fl.hexid(h), 'name': name, 'cat': cat, 'grade': grade}
        if h in CONFIRMED and CONFIRMED[h].get('who') == who:
            row['note'] = CONFIRMED[h]['note']
        out.append(row)
    for h, meta in CONFIRMED.items():
        if meta['who'] != who or h in seen:
            continue
        out.append({'id': fl.hexid(h), 'name': meta['label'], 'cat': meta['cat'], 'grade': meta['grade'],
                    'note': meta['note']})
        seen.add(h)
    for h, meta in NOVELTY.items():
        if h in seen:
            continue
        out.append({'id': fl.hexid(h), 'name': meta['label'], 'cat': meta['cat'], 'grade': meta['grade'],
                    'note': meta['note']})
    out.sort(key=lambda x: (x['cat'], x['name'].lower(), x['id']))
    return out


def _offered(who):
    """Set of item hashes offered for who (including clear = 0)."""
    return {0} | {int(x['id'], 16) & 0xffffffff for x in _catalogue(who)}


def read(b):
    """Wheel slots for GET /api/items 'wheel': per character the 3x3 prop rows and a picker catalogue."""
    try:
        rows = _rows(fl.Save(b).text(SEC))
    except (fl.money.SaveError, fl.FeatureError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'problem': 'layout_changed', 'risk': 'experimental', 'characters': {}}
    by_who = {who: {key: [] for key, _, _, _ in CATS.values()} for who in WHO}
    for inv, cat, item, _ in rows:
        who = next((w for w, i in INV.items() if i == inv), None)
        if who is None or cat not in CATS:
            continue
        key = CATS[cat][0]
        if len(by_who[who][key]) >= ROWS_PER:
            continue
        by_who[who][key].append({
            'index': len(by_who[who][key]), 'item': fl.hexid(item) if item else None,
            'name': _name(item, who), 'empty': item == 0,
            'confirmed': bool(item and _wheel_ok(item, who)),
        })
    chars = {}
    for who in WHO:
        slots = []
        for ch, (key, label, _, grade) in CATS.items():
            rows_w = by_who[who][key]
            while len(rows_w) < ROWS_PER:
                rows_w.append({'index': len(rows_w), 'item': None, 'name': None, 'empty': True, 'confirmed': False})
            slots.append({'category': key, 'categoryHash': fl.hexid(ch), 'label': label, 'grade': grade,
                          'rows': rows_w[:ROWS_PER]})
        chars[who] = {'slots': slots, 'catalogue': _catalogue(who)}
    return {'feature': FEATURE, 'characters': chars, 'risk': 'experimental',
            'note': 'Jason’s black surgical mask and the wolf / orange / cat mascot heads are PS5-confirmed on the '
                    'wheel (heads: community report on Jason; may clip on Lucia). Eagle head is not offered. Hats and '
                    'glasses are untested. Only ScriptOutfits wheel rows are written; look kits and the character '
                    'render cache are left alone.'}


def _choice(choice):
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'who', 'slots'}:
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off')
    who = choice.get('who')
    if who not in WHO:
        raise fl.FeatureError('bad_request')
    slots = choice.get('slots')
    if not isinstance(slots, list) or not slots:
        raise fl.FeatureError('bad_request')
    cat_by_key = {v[0]: h for h, v in CATS.items()}
    offered = _offered(who)
    out, seen = [], set()
    for row in slots:
        if not isinstance(row, dict) or set(row) - {'category', 'index', 'item'}:
            raise fl.FeatureError('bad_request')
        cat = row.get('category')
        if cat not in cat_by_key:
            raise fl.FeatureError('bad_request')
        try:
            idx = int(row['index'])
        except (KeyError, TypeError, ValueError):
            raise fl.FeatureError('bad_request') from None
        if not 0 <= idx < ROWS_PER:
            raise fl.FeatureError('bad_request')
        item = row.get('item')
        if item in (None, '', 0, '0', '00000000'):
            h = 0
        elif isinstance(item, int):
            h = item & 0xffffffff
        else:
            try:
                h = int(str(item), 16) & 0xffffffff
            except (TypeError, ValueError):
                raise fl.FeatureError('bad_request') from None
        if h:
            if h not in offered:
                raise fl.FeatureError('not_offered', fl.hexid(h))
            if h in CONFIRMED and CONFIRMED[h]['who'] != who and h not in NOVELTY:
                raise fl.FeatureError('not_offered', fl.hexid(h))
        key = (cat, idx)
        if key in seen:
            raise fl.FeatureError('bad_request')
        seen.add(key)
        out.append((who, cat_by_key[cat], idx, h))
    return out


def apply(b, choice):
    """Apply wheel slot edits. -> (new bytes, log)."""
    picks = _choice(choice)
    s = fl.Save(b)
    before = s.text(SEC)
    rows = _rows(before)
    buckets = {}
    for i, (inv, cat, item, span) in enumerate(rows):
        buckets.setdefault((inv, cat), []).append((i, item, span))
    changes, log_bits = [], []
    for who, cat, idx, new_h in picks:
        inv = INV[who]
        bucket = buckets.get((inv, cat))
        if not bucket or idx >= len(bucket):
            raise fl.FeatureError('layout_changed')
        _, old, span = bucket[idx]
        if old == new_h:
            continue
        vs, ve = span
        changes.append((vs, ve, before[vs:ve], b'%d' % _signed(new_h)))
        log_bits.append({'who': who, 'category': CATS[cat][0], 'index': idx,
                         'from': fl.hexid(old) if old else None, 'to': fl.hexid(new_h) if new_h else None})
    if not changes:
        return b, []
    t = before
    for vs, ve, old_tok, new_tok in sorted(changes, key=lambda x: -x[0]):
        if t[vs:ve] != old_tok:
            raise fl.FeatureError('verify_failed')
        t = t[:vs] + new_tok + t[ve:]
    rows2 = _rows(t)
    if len(rows2) != len(rows):
        raise fl.FeatureError('verify_failed')
    expect = {(INV[who], cat, idx): new_h for who, cat, idx, new_h in picks}
    for inv, cat in {(INV[w], c) for w, c, _, _ in picks}:
        bucket0 = [x for x in rows if x[0] == inv and x[1] == cat]
        bucket1 = [x for x in rows2 if x[0] == inv and x[1] == cat]
        if len(bucket0) != len(bucket1):
            raise fl.FeatureError('verify_failed')
        for idx, ((_, _, o, _), (_, _, n, _)) in enumerate(zip(bucket0, bucket1)):
            if n != expect.get((inv, cat, idx), o):
                raise fl.FeatureError('verify_failed')
    looks0 = fl.Save(b).text(LOOKS)
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    if fl.Save(out).text(LOOKS) != looks0:
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'wheel', 'label': 'Equipment wheel props (experimental)', 'experimental': True,
                  'slots': log_bits}]
