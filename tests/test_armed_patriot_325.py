# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GitHub #325: one-click armed '92 Patriot called with ScooterBrothers (garagearmed patriot3 + slotModel).

Engine: patriot3's armed call round trip. UI: the Special vehicles preset and node --check.
"""
import pathlib
import shutil
import struct
import subprocess
import unittest

import synth  # noqa: F401
import featurelib as fl
import garage as g
import garagearmed as garm
import money
from test_garage_upgrades import _make_garage_save
from test_vehicles_all_discovered import veh_save
from test_garage_aircraft_call import _record_model_of
import nodescript  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATRIOT, BANSHEE = 0xd80f4a44, 0xc1e908d2


def words(d):
    b = bytes.fromhex(d['parts_hex'])
    return struct.unpack('<%dI' % (len(b) // 4), b)


def record_of(out, key):
    recs = fl.payload(fl.Save(out).text(g.SEC_VEH), g.SEC_VEH)[g.K_RECORDS]
    hit, = [r for r in recs if r[g.K_REC_ID] & g.M32 == int(key, 16)]
    return g._record_raw(hit)


class ArmedPatriot(unittest.TestCase):
    def setUp(self):
        garage = fl.Save(_make_garage_save([]))
        comp = fl.Save(veh_save())
        self.base = synth.container([(h, garage.text(h)) for h in (g.SEC_INV, g.SEC_VEH)] +
                                    [(e[0], d) for e, d in zip(comp.ents, comp.secs)])
        self.spot = next(o['id'] for o in g.read(self.base)['spots'] if o['free'] and not o['experimental'])

    def call(self, **a):
        pick = dict({'model': fl.hexid(PATRIOT), 'slotModel': fl.hexid(BANSHEE), 'spot': self.spot}, **a)
        return {'experimental': True, 'add': [pick]}

    def test_armed_patriot_call(self):
        self.assertIn(PATRIOT, garm.ARMED)
        self.assertIn(PATRIOT, g.SPECIAL_PS5_TESTED)
        out, log = g.apply(self.base, self.call(armed=True))
        line, = [x for x in log if x.get('step') == 'vehicle']
        self.assertTrue(line['armed'] and line['experimental'])
        self.assertEqual(line['donor']['source'], 'gamedata-armed')
        car, = [c for c in g.read(out)['vehicles'] if c['model'] == fl.hexid(PATRIOT)]
        self.assertEqual(car['slotModel'], 'Banshee')
        self.assertEqual(tuple(g.record_words(record_of(out, car['key']))), words(garm.ARMED[PATRIOT]))
        self.assertTrue(set(garm.ARMED[PATRIOT]['weapons']) <= set(words(garm.ARMED[PATRIOT])))
        v = g._view(fl.Save(out).text(money.SEC_INV))
        row, = [r for r in v['vehicles'] if r['cols'][g.V_KEY] & g.M32 == int(car['key'], 16)]
        self.assertEqual(row['item'], g.MODELS[BANSHEE]['item'])
        self.assertEqual(_record_model_of(out, row), PATRIOT)


UI_SCRIPT = r"""
const assert = require('node:assert/strict');
const js = require('node:fs').readFileSync(process.argv[1], 'utf8');
assert.ok(js.includes("const GA_ARMED_PATRIOT = 'd80f4a44'"));
assert.ok(js.includes('function gaAddArmedPatriot'));
assert.ok(js.includes('data-act="ga-add-armed-patriot"'));
assert.ok(js.includes('Add armed Patriot'));
assert.ok(js.includes('Armed ’92 Patriot (call)'));
assert.ok(js.includes('a.slotModel = slot'));
assert.ok(js.includes('a.armed = true'));
assert.ok(/ga-add-armed-patriot/.test(js));
// the pick must require Experimental and the catalogue armed build
const i = js.indexOf('function gaAddArmedPatriot');
const body = js.slice(i, js.indexOf('function gaSpecials', i));
assert.ok(body.includes('gaExpOn(file)'));
assert.ok(body.includes('m?.armed'));
assert.ok(body.includes("GA_ARMED_PATRIOT"));
"""


@unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
class Page(unittest.TestCase):
    def test_preset_in_page(self):
        r = nodescript.run(['node', '-e', UI_SCRIPT, str(ROOT / 'ui' / 'app.js')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)

    def test_syntax(self):
        r = subprocess.run(['node', '--check', str(ROOT / 'ui' / 'app.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
