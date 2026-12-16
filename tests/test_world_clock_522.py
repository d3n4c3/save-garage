# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GitHub #522: advance the in-game clock so the date rolls, and surface Day N from LastTimeOfDay.

Timers / Scheduled view are out of scope until their section layouts are confirmed in the save format.
"""
import calendar
import pathlib
import shutil
import subprocess
import unittest

import synth  # noqa: F401
import featurelib as fl
import money
import world as W
import nodescript  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


def clock_save(hour=22, minute=30, second=0, day=9, month=8, year=2019, epoch=None):
    """SimpleVariables + Persistence + ScriptInitialSpawn with a full in-game clock (month 0-based in the save)."""
    if epoch is None:
        epoch = calendar.timegm((year, month + 1, day, hour, minute, second))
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
    return synth.container([(W.SIMPLE, simple), (W.PERSIST, persist), (W.PED, ped), (0xec2a7ce9, spawn),
                            (W.LOOKS, looks)])


class Read(unittest.TestCase):
    def test_day_index_from_epoch(self):
        epoch = calendar.timegm((2019, 9, 9, 22, 30, 0))
        r = W.read(clock_save(epoch=epoch))
        self.assertEqual(r['clock']['hour'], 22)
        self.assertEqual(r['clock']['minute'], 30)
        self.assertEqual(r['clock']['month'], 9)          # 1-based on the page
        self.assertEqual(r['clock']['epoch'], epoch)
        self.assertEqual(r['clock']['dayIndex'], epoch // W.DAY_S)


class Advance(unittest.TestCase):
    def test_advance_hours_rolls_into_next_day(self):
        b = clock_save(hour=22, minute=30)
        out, log = W.apply(b, {'advanceHours': 3})
        self.assertEqual(log[0]['advanceHours'], 3)
        self.assertFalse(log[0]['backwards'])
        c = W.read(out)['clock']
        self.assertEqual((c['hour'], c['minute']), (1, 30))
        self.assertEqual(c['day'], 10)
        self.assertEqual(c['dayIndex'], W.read(b)['clock']['dayIndex'] + 1)

    def test_advance_days(self):
        b = clock_save(hour=10, minute=0)
        before = W.read(b)['clock']
        out, log = W.apply(b, {'advanceDays': 2})
        self.assertEqual(log[0]['advanceHours'], 48)
        c = W.read(out)['clock']
        self.assertEqual(c['hour'], 10)
        self.assertEqual(c['dayIndex'], before['dayIndex'] + 2)

    def test_absolute_time_keeps_date_when_only_hhmm(self):
        b = clock_save(hour=22, minute=30, day=9)
        out, log = W.apply(b, {'time': {'hour': 8, 'minute': 0}})
        self.assertTrue(log[0]['backwards'])
        c = W.read(out)['clock']
        self.assertEqual((c['hour'], c['minute'], c['day']), (8, 0, 9))

    def test_advance_zero_is_noop(self):
        b = clock_save()
        self.assertEqual(W.apply(b, {'advanceHours': 0}), (b, []))

    def test_negative_advance_refused(self):
        b = clock_save()
        with self.assertRaises(W.WorldError) as e:
            W.apply(b, {'advanceHours': -1})
        self.assertEqual(str(e.exception), 'bad_time')


UI_SCRIPT = r"""
const assert = require('node:assert/strict');
const js = require('node:fs').readFileSync(process.argv[1], 'utf8');
assert.ok(js.includes('data-what="advance"'));
assert.ok(js.includes('+1 hour'));
assert.ok(js.includes('+1 day'));
assert.ok(js.includes('w-time-back'));
assert.ok(js.includes('dayIndex'));
assert.ok(js.includes('In-game clock'));
assert.ok(js.includes('advanceHours'));
assert.ok(/Moving the clock backwards/.test(js));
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
