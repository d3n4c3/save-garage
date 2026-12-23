# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Time of day, health and armour.

The in-game clock is one number: ScriptInitialSpawn's LastTimeOfDay (seconds since 1970-01-01 00:00 on the game's
clock, not a real calendar date). SimpleVariables and Persistence hold the same instant as hour/minute/second/day/
month/year (month 0-based). Edits keep all three copies equal.

Forward advances (advanceHours / advanceDays) roll the date into the next day or days. Setting an absolute time that
is earlier than the save's current clock is allowed (the page warns); that moves timers into the future relative to
"now". GitHub #522 (experimental): Enterprises Data rows list named timestamps later than the clock as upcoming, and
moving the clock backwards can optionally shift those same fields by the same delta (-1 left alone). ScriptCachedTimer
is never touched (Progress values are 0–1 fractions with unknown ids).

Health is PlayerPed's fHealth for the character the save was made as. The game writes values up to 250 while
fMaxHealth stays 100 (overpowered health), so edits stay within 1..250. Armour is fArmour on each armour part of both
characters' saved outfits, up to that part's fMaxArmour.
"""
import calendar
import time as _time

import featurelib as fl
import jsonedit as je
import money

CODE, SCRIPT = '$0x7a47cb05', '$0x24d043f2'
SIMPLE, PERSIST, SPAWN, PED, LOOKS = 0x765fb4e3, 0x5399d3f4, 0xec2a7ce9, 0xe528fe31, 0x9653b39d
ENT = 0xdee848ca                                   # Enterprises
K = {'hour': '$0xc8893d05', 'minute': '$0xfb8c5018', 'second': '$0xae65d6cb', 'day': '$0xdbcb068b', 'month': '$0xbb64a995',
     'year': '$0x9ebbbabf'}
SPAWN_DATA, LAST_TIME = '$0xdee94c27', '$0x98775f68'
HEALTH, MAX_HEALTH = '$0x0834e1d0', '$0x4802abf7'
OUTFITS, ARMOUR_PARTS, ARMOUR, MAX_ARMOUR = '$0x32fe6867', '$0x5e8a4ee1', '$0x45b925e3', '$0x9f8e2fa0'
K_ENT_DATA, K_ENT_ID = fl.key('Data'), fl.key('Id')   # $0xb411fa7e / Id
# Named enterprise timestamps on the same scale as LastTimeOfDay (-1 = none). Do not touch ScriptCachedTimer.
TIMER_FIELDS = (
    ('CooldownTimestamp', fl.key('CooldownTimestamp')),
    ('RecoveryTimestamp', fl.key('RecoveryTimestamp')),
    ('RestockTimestamp', fl.key('RestockTimestamp')),
    ('EngagedTimestamp', fl.key('EngagedTimestamp')),
    ('AttackedTimestamp', fl.key('AttackedTimestamp')),
    ('RobbedTimestamp', fl.key('RobbedTimestamp')),
)
HEALTH_MAX = 250.0
DAY_S = 86400
HOUR_S = 3600


class WorldError(Exception):
    pass


def _code(h):
    return [CODE, '$0x%08x' % h]


def _spawn():
    return [SCRIPT, '$0x%08x' % SPAWN, '$0x45a134ec', SPAWN_DATA]


def _ent_data():
    return _code(ENT) + [K_ENT_DATA]


def _num(raw):
    return float(raw) if b'.' in raw else int(raw)


def _clock_parts(secs, i_simple):
    """Raw clock fields from SimpleVariables (month still 0-based)."""
    return {k: _num(je.get(secs[i_simple], _code(SIMPLE) + [v])) for k, v in K.items()}


def _epoch_of(parts):
    """Unix-style epoch for the game clock parts (month 0-based in parts)."""
    return calendar.timegm((int(parts['year']), int(parts['month']) + 1, int(parts['day']),
                            int(parts['hour']), int(parts['minute']), int(parts['second'])))


def _parts_of(epoch):
    """Clock parts (month 0-based) for an epoch second."""
    t = _time.gmtime(int(epoch))
    return {'year': t.tm_year, 'month': t.tm_mon - 1, 'day': t.tm_mday,
            'hour': t.tm_hour, 'minute': t.tm_min, 'second': t.tm_sec}


def _timers_read(ent_txt, epoch):
    """Upcoming named enterprise timestamps later than the clock. Empty if Enterprises is missing/odd."""
    note = ('Enterprise Cooldown / Recovery / Restock / Engaged / Attacked / Robbed timestamps later than '
            'LastTimeOfDay. -1 means none. ScriptCachedTimer is not listed. Experimental.')
    try:
        upcoming = []
        for idx, _ in je.members(ent_txt, _ent_data()):
            base = _ent_data() + [idx]
            try:
                eid = int(_num(je.get(ent_txt, base + [K_ENT_ID]))) & fl.M32
            except je.PathError:
                continue
            for name, key in TIMER_FIELDS:
                try:
                    raw = je.get(ent_txt, base + [key])
                except je.PathError:
                    continue
                ts = int(_num(raw))
                if ts == -1 or ts <= epoch:
                    continue
                hours = (ts - epoch) / HOUR_S
                upcoming.append({'enterprise': fl.hexid(eid), 'field': name, 'at': ts,
                                 'inHours': round(hours, 2) if hours != int(hours) else int(hours)})
        upcoming.sort(key=lambda x: (x['at'], x['enterprise'], x['field']))
        return {'risk': 'experimental', 'upcoming': upcoming, 'note': note}
    except (je.PathError, ValueError, TypeError, KeyError, IndexError):
        return {'risk': 'experimental', 'upcoming': [], 'problem': 'layout_changed', 'note': note}


def _shift_timers(secs, i_ent, delta):
    """Shift named enterprise timestamp fields by delta seconds; leave -1 and missing fields alone."""
    if not delta:
        return 0
    t = secs[i_ent]
    n = 0
    for idx, _ in je.members(t, _ent_data()):
        base = _ent_data() + [idx]
        for _name, key in TIMER_FIELDS:
            path = base + [key]
            try:
                ts = int(_num(je.get(t, path)))
            except je.PathError:
                continue
            if ts == -1:
                continue
            t = je.put(t, path, je.fmt_int(ts + delta))
            n += 1
    secs[i_ent] = t
    return n


def read(b):
    ents, secs, gaps, head, tail = money._load(b)
    sec = lambda h: secs[money._sec(ents, h)]
    parts = _clock_parts(secs, money._sec(ents, SIMPLE))
    clock = dict(parts)
    clock['month'] += 1                                    # the save counts months from 0; page shows 1-based
    epoch = int(_num(je.get(sec(SPAWN), _spawn() + [LAST_TIME])))
    clock['epoch'] = epoch
    clock['dayIndex'] = epoch // DAY_S                     # in-game day number from LastTimeOfDay (0-based)
    ped = sec(PED)
    health = _num(je.get(ped, _code(PED) + [HEALTH]))
    looks = sec(LOOKS)
    parts_arm = []
    for c, _ in je.members(looks, _code(LOOKS) + [OUTFITS]):
        for p, _ in je.members(looks, _code(LOOKS) + [OUTFITS, c, ARMOUR_PARTS]):
            base = _code(LOOKS) + [OUTFITS, c, ARMOUR_PARTS, p]
            parts_arm.append({'character': c, 'part': p, 'armour': _num(je.get(looks, base + [ARMOUR])),
                              'max': _num(je.get(looks, base + [MAX_ARMOUR]))})
    try:
        timers = _timers_read(sec(ENT), epoch)
    except (fl.money.SaveError, KeyError, IndexError, ValueError):
        timers = {'risk': 'experimental', 'upcoming': [], 'problem': 'layout_changed',
                  'note': 'Enterprises section missing; scheduled timers unavailable.'}
    return {'clock': clock, 'health': health, 'healthMax': HEALTH_MAX,
            'armour': sum(x['armour'] for x in parts_arm), 'armourMax': sum(x['max'] for x in parts_arm),
            'timers': timers}


def _write_clock(secs, i_simple, i_persist, i_spawn, parts, epoch):
    """Write hour/minute/second/day/month/year to Simple+Persist and LastTimeOfDay to spawn."""
    for i, h_sec in ((i_simple, SIMPLE), (i_persist, PERSIST)):
        t = secs[i]
        for k, v in parts.items():
            t = je.put(t, _code(h_sec) + [K[k]], je.fmt_int(int(v)))
        secs[i] = t
    secs[i_spawn] = je.put(secs[i_spawn], _spawn() + [LAST_TIME], je.fmt_int(int(epoch)))


def apply(b, edit):
    """edit: {'time': {'hour', 'minute', optional second/day/month/year},
              'advanceHours': N >= 0, 'advanceDays': N >= 0,
              'shiftTimers': True (optional; only when the clock moves backwards),
              'health': value, 'armour': 'full'}; any key may be missing.
    advanceHours / advanceDays only move the clock forward and roll the date. time may move it either way.
    When time moves backwards and shiftTimers is true, named Enterprises timestamp fields shift by the same delta
    (-1 left alone). ScriptCachedTimer is never written.
    """
    ents, secs, gaps, head, tail = money._load(b)
    log = []
    i_simple, i_persist, i_spawn = money._sec(ents, SIMPLE), money._sec(ents, PERSIST), money._sec(ents, SPAWN)
    clock_delta = 0
    if edit.get('advanceHours') is not None or edit.get('advanceDays') is not None:
        hours = int(edit.get('advanceHours') or 0) + int(edit.get('advanceDays') or 0) * 24
        if hours < 0:
            raise WorldError('bad_time')
        if hours == 0:
            pass
        else:
            now = _clock_parts(secs, i_simple)
            old_epoch = int(_num(je.get(secs[i_spawn], _spawn() + [LAST_TIME])))
            new_epoch = old_epoch + hours * 3600
            parts = _parts_of(new_epoch)
            _write_clock(secs, i_simple, i_persist, i_spawn, parts, new_epoch)
            clock_delta = new_epoch - old_epoch
            log.append({'what': 'world', 'label': 'Time of day',
                        'from': 'Day %d, %02d:%02d' % (old_epoch // DAY_S, now['hour'], now['minute']),
                        'to': 'Day %d, %02d:%02d' % (new_epoch // DAY_S, parts['hour'], parts['minute']),
                        'advanceHours': hours, 'backwards': False})
    elif edit.get('time'):
        now = _clock_parts(secs, i_simple)
        t = edit['time']
        h = int(t.get('hour', now['hour']))
        m = int(t.get('minute', now['minute']))
        s = int(t.get('second', now['second']))
        day = int(t.get('day', now['day']))
        # page sends 1-based month when present; save stores 0-based
        if 'month' in t:
            month = int(t['month']) - 1
        else:
            month = int(now['month'])
        year = int(t.get('year', now['year']))
        if not (0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59 and 1 <= day <= 31 and 0 <= month <= 11):
            raise WorldError('bad_time')
        parts = {'hour': h, 'minute': m, 'second': s, 'day': day, 'month': month, 'year': year}
        try:
            new_epoch = _epoch_of(parts)
        except (OverflowError, ValueError):
            raise WorldError('bad_time')
        old_epoch = int(_num(je.get(secs[i_spawn], _spawn() + [LAST_TIME])))
        if new_epoch == old_epoch and h == now['hour'] and m == now['minute'] and s == now['second'] \
                and day == now['day'] and month == now['month'] and year == now['year']:
            pass
        else:
            _write_clock(secs, i_simple, i_persist, i_spawn, parts, new_epoch)
            clock_delta = new_epoch - old_epoch
            log.append({'what': 'world', 'label': 'Time of day',
                        'from': 'Day %d, %02d:%02d' % (old_epoch // DAY_S, now['hour'], now['minute']),
                        'to': 'Day %d, %02d:%02d' % (new_epoch // DAY_S, h, m),
                        'backwards': new_epoch < old_epoch})
    if clock_delta < 0 and edit.get('shiftTimers') is True:
        try:
            i_ent = money._sec(ents, ENT)
        except (KeyError, IndexError, ValueError) as e:
            raise WorldError('layout_changed') from e
        n = _shift_timers(secs, i_ent, clock_delta)
        if n:
            log.append({'what': 'world', 'label': 'Enterprise timers (experimental)', 'experimental': True,
                        'shifted': n, 'deltaSeconds': clock_delta})
    if edit.get('health') is not None:
        v = float(edit['health'])
        if not 1 <= v <= HEALTH_MAX:
            raise WorldError('out_of_range')
        i = money._sec(ents, PED)
        old = _num(je.get(secs[i], _code(PED) + [HEALTH]))
        secs[i] = je.put(secs[i], _code(PED) + [HEALTH], je.fmt_float(v))
        log.append({'what': 'world', 'label': 'Health', 'from': old, 'to': v})
    if edit.get('armour') == 'full':
        i = money._sec(ents, LOOKS)
        t = secs[i]
        before = after = 0.0
        for c, _ in je.members(t, _code(LOOKS) + [OUTFITS]):
            for p, _ in je.members(t, _code(LOOKS) + [OUTFITS, c, ARMOUR_PARTS]):
                base = _code(LOOKS) + [OUTFITS, c, ARMOUR_PARTS, p]
                cur, mx = _num(je.get(t, base + [ARMOUR])), _num(je.get(t, base + [MAX_ARMOUR]))
                before += cur; after += max(cur, mx)
                if mx > cur:
                    t = je.put(t, base + [ARMOUR], je.fmt_float(mx))
        secs[i] = t
        log.append({'what': 'world', 'label': 'Armour', 'from': before, 'to': after})
    if not log:
        return b, log
    return money._rebuild(head, ents, secs, gaps, tail, len(b)), log
