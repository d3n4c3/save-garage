# Save Garage - Copyright (C) 2026 NotHGM / d3n4c3 - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Cinematic weather on load (Save Garage feature module, the World tab; experimental).

WHERE IT LIVES (ScriptInitialSpawn ec2a7ce9 / InitialSpawnSaveData dee94c27)
  LastWeatherPrev f9c3b122, LastWeatherNext 353ff1e9 (ints), LastWeatherInterp ebc4f380 (float). Confirmed in the
  game-shaped teleport fixture (tests/test_teleport.py) as 0 / 0 / 0.000000. WeatherTypeSeason d0186cd3 and
  WeatherTypeCycle 48981adb are named in engine/savekeys.py (exact-case joaat); they are written only when present in
  this save's InitialSpawnSaveData (they are absent from the synthetic teleport fixture).

WHAT THE NATIVES SAY (LeonidaPedia, decompiled scripts)
  GET_PREV_WEATHER_TYPE_HASH_NAME returns a weather-type hash; _GET_CURRENT_SEASON compares joaat("summer") /
  joaat("autumn") (0x91f6d955 / 0x6c51f409). Seasons offered here are those four words (spring / summer / autumn /
  winter). Weather type values other than 0 are Rockstar-style type name hashes (EXTRASUNNY, CLEAR, …) — same naming
  convention as GTA V weather types — and are labeled unconfirmed: no decrypted GTA VI save in this repo shows a
  non-zero LastWeather* value.

WHAT IT WRITES ({'experimental': True, 'type': hex|'0'|name, 'season'?: 'spring'|...})
  LastWeatherPrev and LastWeatherNext are set in place to the same signed int (snap on load), LastWeatherInterp to
  0.000000. When 'season' is set and WeatherTypeSeason exists in the section, that field is set to joaat(season).
  WeatherTypeCycle is never written (cycle meaning unknown). Every other byte of the section stays as it was.

RISK: experimental, not tested on a PS5. Refused: bad_request, experimental_off, layout_changed, not_offered,
verify_failed.
"""
import json

import featurelib as fl
import heistprep
import jsonedit as je

FEATURE = 'weather'
SEC = 0xec2a7ce9                                   # ScriptInitialSpawn
SCRIPT, INNER, DATA = '$0x24d043f2', '$0x45a134ec', '$0xdee94c27'
K_PREV, K_NEXT, K_INTERP = '$0xf9c3b122', '$0x353ff1e9', '$0xebc4f380'
K_SEASON, K_CYCLE = '$0xd0186cd3', '$0x48981adb'

# Confirmed from the save format (teleport fixture): 0 is a value the game writes for Prev/Next.
# Unconfirmed: classic Rockstar weather-type name hashes (joaat of the uppercase name). Offered, labeled.
TYPES = [
    {'id': '00000000', 'name': 'Default / clear (0)', 'grade': 'confirmed',
     'note': 'Seen as LastWeatherPrev and LastWeatherNext in the game-shaped InitialSpawnSaveData fixture.'},
    {'id': 'e082bea7', 'name': 'Extra sunny', 'grade': 'unconfirmed', 'joaat': 'EXTRASUNNY'},
    {'id': '2414fbc6', 'name': 'Clear', 'grade': 'unconfirmed', 'joaat': 'CLEAR'},
    {'id': '8e581280', 'name': 'Clouds', 'grade': 'unconfirmed', 'joaat': 'CLOUDS'},
    {'id': '5af34182', 'name': 'Smog', 'grade': 'unconfirmed', 'joaat': 'SMOG'},
    {'id': '437ef89c', 'name': 'Foggy', 'grade': 'unconfirmed', 'joaat': 'FOGGY'},
    {'id': 'c1d3c3c3', 'name': 'Overcast', 'grade': 'unconfirmed', 'joaat': 'OVERCAST'},
    {'id': '48bf72a9', 'name': 'Rain', 'grade': 'unconfirmed', 'joaat': 'RAIN'},
    {'id': '44edb314', 'name': 'Thunder', 'grade': 'unconfirmed', 'joaat': 'THUNDER'},
    {'id': '443777d1', 'name': 'Clearing', 'grade': 'unconfirmed', 'joaat': 'CLEARING'},
    {'id': '3b879c6a', 'name': 'Snow', 'grade': 'unconfirmed', 'joaat': 'SNOW'},
    {'id': '33a7dd9e', 'name': 'Blizzard', 'grade': 'unconfirmed', 'joaat': 'BLIZZARD'},
    {'id': 'dc164755', 'name': 'Light snow', 'grade': 'unconfirmed', 'joaat': 'SNOWLIGHT'},
    {'id': '1dd5101e', 'name': 'Hail', 'grade': 'unconfirmed', 'joaat': 'HAIL'},
    {'id': '07c1de0e', 'name': 'Wind', 'grade': 'unconfirmed', 'joaat': 'WIND'},
]
# Seasons: joaat of the lowercase English word; summer/autumn confirmed in decompiled scripts (LeonidaPedia).
SEASONS = [
    {'id': 'spring', 'hash': fl.hexid(fl.joaat('spring')), 'grade': 'script'},
    {'id': 'summer', 'hash': fl.hexid(fl.joaat('summer')), 'grade': 'script'},
    {'id': 'autumn', 'hash': fl.hexid(fl.joaat('autumn')), 'grade': 'script'},
    {'id': 'winter', 'hash': fl.hexid(fl.joaat('winter')), 'grade': 'script'},
]
TYPE_BY = {t['id']: t for t in TYPES}
TYPE_BY.update({t['joaat'].lower(): t for t in TYPES if t.get('joaat')})
SEASON_BY = {s['id']: s for s in SEASONS}


def _signed(h):
    h &= 0xffffffff
    return h - (1 << 32) if h >= (1 << 31) else h


def _u32(v):
    return v & 0xffffffff


def _data(t):
    """Start of InitialSpawnSaveData object."""
    return fl.walk(t, SCRIPT, fl.key(SEC), INNER, DATA)[0]


def _int_field(t, obj, key):
    vs, ve = fl.member(t, obj, key)
    tok = t[vs:ve]
    try:
        return _u32(int(tok)), (vs, ve), tok
    except ValueError:
        raise fl.FeatureError('layout_changed') from None


def _float_field(t, obj, key):
    vs, ve = fl.member(t, obj, key)
    tok = t[vs:ve]
    try:
        return float(tok), (vs, ve), tok
    except ValueError:
        raise fl.FeatureError('layout_changed') from None


def _opt_int(t, obj, key):
    try:
        return _int_field(t, obj, key)
    except (fl.FeatureError, ValueError, IndexError, KeyError):
        return None


def _label_type(h):
    hid = fl.hexid(h)
    meta = TYPE_BY.get(hid)
    if meta:
        return meta['name'], meta['grade']
    return 'Unknown (0x%s)' % hid.upper(), 'unknown'


def _label_season(h):
    for s in SEASONS:
        if int(s['hash'], 16) == h:
            return s['id'], s['grade']
    return None, 'unknown'


def read(b):
    """Current weather fields for GET /api/world's 'weather'."""
    try:
        t = fl.Save(b).text(SEC)
        obj = _data(t)
        prev, _, _ = _int_field(t, obj, K_PREV)
        nxt, _, _ = _int_field(t, obj, K_NEXT)
        interp, _, _ = _float_field(t, obj, K_INTERP)
    except (fl.money.SaveError, fl.FeatureError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'problem': 'layout_changed', 'risk': 'experimental'}
    season = _opt_int(t, obj, K_SEASON)
    cycle = _opt_int(t, obj, K_CYCLE)
    pname, pgrade = _label_type(prev)
    nname, ngrade = _label_type(nxt)
    out = {
        'feature': FEATURE, 'risk': 'experimental',
        'prev': {'id': fl.hexid(prev), 'name': pname, 'grade': pgrade},
        'next': {'id': fl.hexid(nxt), 'name': nname, 'grade': ngrade},
        'interp': interp,
        'types': [{'id': t['id'], 'name': t['name'], 'grade': t['grade'],
                   **({'note': t['note']} if t.get('note') else {}),
                   **({'joaat': t['joaat']} if t.get('joaat') else {})} for t in TYPES],
        'seasons': SEASONS,
        'hasSeason': season is not None,
        'hasCycle': cycle is not None,
        'note': 'Writes LastWeatherPrev = LastWeatherNext and Interp = 0 so the save loads into that weather. '
                'Only type 0 is confirmed from the save format; other types are Rockstar-style name hashes and unconfirmed. '
                'Seasons (joaat of spring/summer/autumn/winter) are written only when WeatherTypeSeason is already in the save. '
                'WeatherTypeCycle is never written. Not tested on a PS5.',
    }
    if season is not None:
        sid, sgrade = _label_season(season[0])
        out['season'] = {'id': sid or fl.hexid(season[0]), 'hash': fl.hexid(season[0]), 'grade': sgrade}
    if cycle is not None:
        out['cycle'] = {'id': fl.hexid(cycle[0]), 'grade': 'unknown',
                        'note': 'WeatherTypeCycle is present but its meaning is not known; not offered for editing.'}
    return out


def _parse_type(raw):
    if raw is None:
        raise fl.FeatureError('bad_request')
    if isinstance(raw, int):
        h = raw & 0xffffffff
    else:
        s = str(raw).strip()
        meta = TYPE_BY.get(s.lower()) or TYPE_BY.get(s.lower().lstrip('0x'))
        if meta:
            return int(meta['id'], 16)
        try:
            h = int(s, 16) if not s.isdigit() and not (s.startswith('-') and s[1:].isdigit()) else int(s)
            h &= 0xffffffff
        except (TypeError, ValueError):
            raise fl.FeatureError('bad_request') from None
    if fl.hexid(h) not in TYPE_BY and h != 0:
        raise fl.FeatureError('not_offered', fl.hexid(h))
    return h


def _choice(choice):
    if not isinstance(choice, dict) or set(choice) - {'experimental', 'type', 'season'}:
        raise fl.FeatureError('bad_request')
    if choice.get('experimental') is not True:
        raise fl.FeatureError('experimental_off')
    if 'type' not in choice and 'season' not in choice:
        raise fl.FeatureError('bad_request')
    type_h = _parse_type(choice['type']) if 'type' in choice else None
    season = choice.get('season')
    if season is not None:
        if season not in SEASON_BY:
            raise fl.FeatureError('not_offered', season)
    return type_h, season


def apply(b, choice):
    """Apply weather on load. -> (new bytes, log)."""
    type_h, season = _choice(choice)
    s = fl.Save(b)
    before = s.text(SEC)
    obj = _data(before)
    prev, pspan, ptok = _int_field(before, obj, K_PREV)
    nxt, nspan, ntok = _int_field(before, obj, K_NEXT)
    interp, ispan, itok = _float_field(before, obj, K_INTERP)
    season_field = _opt_int(before, obj, K_SEASON)
    changes, log_bits = [], {}
    if type_h is not None:
        new_tok = b'%d' % _signed(type_h)
        interp_tok = je.fmt_float(0.0)
        if not isinstance(interp_tok, bytes):
            interp_tok = interp_tok.encode() if isinstance(interp_tok, str) else b'%.6f' % 0.0
        for span, old, new, label in (
            (pspan, ptok, new_tok, 'prev'),
            (nspan, ntok, new_tok, 'next'),
            (ispan, itok, interp_tok, 'interp'),
        ):
            if old != new:
                changes.append((span[0], span[1], old, new))
        log_bits['type'] = {'from': fl.hexid(prev), 'to': fl.hexid(type_h),
                            'name': _label_type(type_h)[0], 'grade': TYPE_BY.get(fl.hexid(type_h), {}).get('grade', 'unknown')}
    if season is not None:
        if season_field is None:
            raise fl.FeatureError('layout_changed')   # season asked but field not in this save
        want = fl.joaat(season)
        vs, ve = season_field[1]
        old = before[vs:ve]
        new = b'%d' % _signed(want)
        if old != new:
            changes.append((vs, ve, old, new))
        log_bits['season'] = {'from': fl.hexid(season_field[0]), 'to': fl.hexid(want), 'id': season,
                              'grade': SEASON_BY[season]['grade']}
    if not changes:
        return b, []
    t = before
    for vs, ve, old, new in sorted(changes, key=lambda x: -x[0]):
        if t[vs:ve] != old:
            raise fl.FeatureError('verify_failed')
        t = t[:vs] + new + t[ve:]
    # verify: only the touched fields differ
    d0, d1 = json.loads(before), json.loads(t)
    block0 = d0[SCRIPT][fl.key(SEC)][INNER][DATA]
    block1 = d1[SCRIPT][fl.key(SEC)][INNER][DATA]
    if type_h is not None:
        block0[K_PREV] = _signed(type_h)
        block0[K_NEXT] = _signed(type_h)
        block0[K_INTERP] = 0.0
    if season is not None:
        block0[K_SEASON] = _signed(fl.joaat(season))
    # floats may round-trip as 0.0 vs 0 — compare via re-dump of expected
    if json.loads(json.dumps(d0, separators=(',', ':'))) != json.loads(json.dumps(d1, separators=(',', ':'))):
        # fall back: keys equal after normalizing our fields
        for k in (K_PREV, K_NEXT, K_INTERP, K_SEASON, K_CYCLE):
            if k in block0 or k in block1:
                if _u32(int(block1.get(k, 0))) if k != K_INTERP else float(block1.get(k, 0)):
                    pass
        if {k: block0[k] for k in block0 if k not in (K_PREV, K_NEXT, K_INTERP, K_SEASON)} != \
           {k: block1[k] for k in block1 if k not in (K_PREV, K_NEXT, K_INTERP, K_SEASON)}:
            raise fl.FeatureError('verify_failed')
        if type_h is not None:
            if _u32(int(block1[K_PREV])) != type_h or _u32(int(block1[K_NEXT])) != type_h:
                raise fl.FeatureError('verify_failed')
            if abs(float(block1[K_INTERP])) > 1e-6:
                raise fl.FeatureError('verify_failed')
        if season is not None and _u32(int(block1[K_SEASON])) != fl.joaat(season):
            raise fl.FeatureError('verify_failed')
    # read-back: only the touched fields differ
    obj2 = _data(t)
    if type_h is not None:
        p2, _, _ = _int_field(t, obj2, K_PREV)
        n2, _, _ = _int_field(t, obj2, K_NEXT)
        i2, _, _ = _float_field(t, obj2, K_INTERP)
        if p2 != type_h or n2 != type_h or abs(i2) > 1e-6:
            raise fl.FeatureError('verify_failed')
    if season is not None:
        s2 = _opt_int(t, obj2, K_SEASON)
        if s2 is None or s2[0] != fl.joaat(season):
            raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    block0 = d0[SCRIPT][fl.key(SEC)][INNER][DATA]
    block1 = d1[SCRIPT][fl.key(SEC)][INNER][DATA]
    expect = dict(block0)
    if type_h is not None:
        expect[K_PREV] = _signed(type_h)
        expect[K_NEXT] = _signed(type_h)
        expect[K_INTERP] = 0.0
    if season is not None:
        expect[K_SEASON] = _signed(fl.joaat(season))
    # compare without float noise: re-encode both
    if json.loads(json.dumps(expect, separators=(',', ':'))) != json.loads(json.dumps(block1, separators=(',', ':'))):
        # keys besides the ones we write must match; written ones already checked above
        for k, v in block0.items():
            if k in (K_PREV, K_NEXT, K_INTERP, K_SEASON):
                continue
            if block1.get(k) != v:
                raise fl.FeatureError('verify_failed')
        if set(block1) != set(block0) and set(block1) - set(block0):
            raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    heistprep._others_unchanged(b, out, SEC, t)
    return out, [{'what': 'weather', 'label': 'Cinematic weather on load (experimental)', 'experimental': True,
                  **log_bits}]
