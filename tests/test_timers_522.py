# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GitHub #522 phase 2: read-only scheduled enterprise timers + optional safe shift (experimental).

Lists Cooldown / Recovery / Restock / Engaged / Attacked / Robbed timestamps later than LastTimeOfDay.
Moving the clock backwards with shiftTimers=True shifts those fields by the same delta; -1 is left alone.
ScriptCachedTimer is never written.
"""
import pathlib
import shutil
import subprocess
import time as _time
import unittest

import synth  # noqa: F401
import featurelib as fl
import gangs as G
import world as W
import nodescript  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLOCK = 1_574_791_000


def clock_and_ent(epoch=CLOCK, rows=None):
    """Minimal Simple+Persist+Spawn+Ped+Looks plus Enterprises Data rows with timestamp fields."""
    t = _time.gmtime(epoch)
    hour, minute, second = t.tm_hour, t.tm_min, t.tm_sec
    day, month, year = t.tm_mday, t.tm_mon - 1, t.tm_year
    fields = {
        W.K['hour']: hour, W.K['minute']: minute, W.K['second']: second,
        W.K['day']: day, W.K['month']: month, W.K['year']: year,
    }
    simple = synth.code_section(W.SIMPLE, fields)
    persist = synth.code_section(W.PERSIST, fields)
    ped = ('{"$0x7a47cb05":{"$0xe528fe31":{"$0x4e97df33":%d,"$0x0c928991":{"$x":0.0,"$y":0.0,"$z":0.0},'
           '"$0x2b1468f0":true,"$0x0834e1d0":100.000000,"$0x4802abf7":100.000000,"$0x1ab99a0d":0,"$0x1b02caf4":[]}}}'
           % fl.joaat('player_lucia')).encode()
    spawn = ('{"$0x24d043f2":{"$0xec2a7ce9":{"$0x45a134ec":{"$0xdee94c27":{"$0x2118c848":{"$x":0.0,"$y":0.0,"$z":0.0},'
             '"$0x72f469e2":%d,"$0xf9c3b122":0,"$0x353ff1e9":0,"$0xebc4f380":0.000000,"$0x98775f68":%d,'
             '"$0x6bc7b5af":false,"$0x5e5ae6ce":0},"$0x9e1e8a1b":[{"$0x5f0b1a1e":0,"$0x0d9b8d5c":0}]}}}}'
             % (fl.joaat('player_lucia') - (1 << 32) if fl.joaat('player_lucia') >= 1 << 31 else fl.joaat('player_lucia'),
                epoch)).encode()
    looks = synth.code_section(W.LOOKS, {'$0x32fe6867': {}})
    if rows is None:
        rows = [{
            G.K_ID: 0xabcdef01, G.K_STATUS: 0x10,
            fl.key('CooldownTimestamp'): epoch + 2 * 3600,
            fl.key('RecoveryTimestamp'): -1,
            fl.key('RestockTimestamp'): epoch + 3600,
            fl.key('EngagedTimestamp'): epoch - 100,
            fl.key('AttackedTimestamp'): epoch + 100,
            fl.key('RobbedTimestamp'): epoch,
            'ExtraJunk': 42,
        }]
    ent = synth.code_section(G.SEC_ENTERPRISES, {G.K_DATA: rows, G.K_GANGS: []})
    return synth.container([(W.SIMPLE, simple), (W.PERSIST, persist), (W.PED, ped),
                            (0xec2a7ce9, spawn), (W.LOOKS, looks), (G.SEC_ENTERPRISES, ent)])


class ReadTimers(unittest.TestCase):
    def test_upcoming_later_than_clock(self):
        r = W.read(clock_and_ent())
        self.assertEqual(r['timers']['risk'], 'experimental')
        fields = {x['field']: x for x in r['timers']['upcoming']}
        self.assertEqual(set(fields), {'CooldownTimestamp', 'RestockTimestamp', 'AttackedTimestamp'})
        self.assertEqual(fields['RestockTimestamp']['inHours'], 1)
        self.assertEqual(fields['CooldownTimestamp']['inHours'], 2)
        self.assertEqual(fields['AttackedTimestamp']['enterprise'], 'abcdef01')
        # -1, past, and equal-to-clock are not listed
        self.assertNotIn('RecoveryTimestamp', fields)
        self.assertNotIn('EngagedTimestamp', fields)
        self.assertNotIn('RobbedTimestamp', fields)

    def test_missing_enterprises_is_soft(self):
        # clock-only save from the phase-1 helper still reads
        from test_world_clock_522 import clock_save
        r = W.read(clock_save())
        self.assertEqual(r['timers']['upcoming'], [])
        self.assertEqual(r['timers'].get('problem'), 'layout_changed')


class ShiftTimers(unittest.TestCase):
    def test_backwards_shift_named_fields_only(self):
        b = clock_and_ent()
        before = W.read(b)
        # move clock back 1 hour with shift
        out, log = W.apply(b, {'time': {'hour': before['clock']['hour'] - 1,
                                        'minute': before['clock']['minute']},
                               'shiftTimers': True})
        self.assertTrue(any(x.get('label', '').startswith('Enterprise timers') for x in log))
        shift = next(x for x in log if x.get('shifted'))
        self.assertEqual(shift['deltaSeconds'], -3600)
        self.assertEqual(shift['shifted'], 5)   # all except Recovery (-1)
        after = W.read(out)
        # relative "in X hours" preserved: Restock was clock+1h, both moved by −1h
        restock = next(x for x in after['timers']['upcoming'] if x['field'] == 'RestockTimestamp')
        self.assertEqual(restock['inHours'], 1)
        cool = next(x for x in after['timers']['upcoming'] if x['field'] == 'CooldownTimestamp')
        self.assertEqual(cool['inHours'], 2)
        # -1 stayed -1; ExtraJunk untouched
        ent = fl.payload(fl.Save(out).text(G.SEC_ENTERPRISES), G.SEC_ENTERPRISES)
        row = ent[G.K_DATA][0]
        self.assertEqual(row[fl.key('RecoveryTimestamp')], -1)
        self.assertEqual(row['ExtraJunk'], 42)
        # absolute values moved by -3600
        self.assertEqual(row[fl.key('CooldownTimestamp')], CLOCK + 2 * 3600 - 3600)
        self.assertEqual(row[fl.key('EngagedTimestamp')], CLOCK - 100 - 3600)

    def test_backwards_without_shift_leaves_timestamps(self):
        b = clock_and_ent()
        before_row = fl.payload(fl.Save(b).text(G.SEC_ENTERPRISES), G.SEC_ENTERPRISES)[G.K_DATA][0]
        out, log = W.apply(b, {'time': {'hour': W.read(b)['clock']['hour'] - 2, 'minute': 0}})
        self.assertTrue(log[0]['backwards'])
        self.assertFalse(any(x.get('shifted') for x in log))
        after_row = fl.payload(fl.Save(out).text(G.SEC_ENTERPRISES), G.SEC_ENTERPRISES)[G.K_DATA][0]
        self.assertEqual(after_row[fl.key('CooldownTimestamp')], before_row[fl.key('CooldownTimestamp')])

    def test_forward_advance_ignores_shift_flag(self):
        b = clock_and_ent()
        before = fl.payload(fl.Save(b).text(G.SEC_ENTERPRISES), G.SEC_ENTERPRISES)[G.K_DATA][0]
        out, log = W.apply(b, {'advanceHours': 1, 'shiftTimers': True})
        self.assertFalse(log[0]['backwards'])
        self.assertFalse(any(x.get('shifted') for x in log))
        after = fl.payload(fl.Save(out).text(G.SEC_ENTERPRISES), G.SEC_ENTERPRISES)[G.K_DATA][0]
        self.assertEqual(after[fl.key('CooldownTimestamp')], before[fl.key('CooldownTimestamp')])

    def test_shift_does_not_touch_script_cached_timer_key(self):
        # Ensure we never write the ScriptCachedTimer section hash even if present elsewhere
        self.assertNotIn(0x82d20a80, [W.ENT, W.SIMPLE, W.PERSIST, W.SPAWN, W.PED, W.LOOKS])
        self.assertEqual([name for name, _ in W.TIMER_FIELDS],
                         ['CooldownTimestamp', 'RecoveryTimestamp', 'RestockTimestamp',
                          'EngagedTimestamp', 'AttackedTimestamp', 'RobbedTimestamp'])


UI_SCRIPT = r"""
const assert = require('node:assert/strict');
const js = require('node:fs').readFileSync(process.argv[1], 'utf8');
assert.ok(js.includes('w-timers-list'));
assert.ok(js.includes('w-shift-timers'));
assert.ok(js.includes('shiftTimers'));
assert.ok(js.includes('Scheduled enterprise timers'));
assert.ok(js.includes('w-time-back'));
"""


@unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
class Page(unittest.TestCase):
    def test_ui(self):
        r = nodescript.run(['node', '-e', UI_SCRIPT, str(ROOT / 'ui' / 'app.js')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_syntax(self):
        r = subprocess.run(['node', '--check', str(ROOT / 'ui' / 'app.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
