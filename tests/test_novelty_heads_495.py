# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GitHub #495: novelty / mascot heads on the equipment wheel (experimental).

Wolf, orange and cat heads write a face-cover (04d4c7f4) wheel row via wheelprops. Confirmed on Jason
(PS5 community); offered for Lucia too (may clip). Eagle 764295ab is not offered.
"""
import pathlib
import shutil
import subprocess
import unittest

import synth  # noqa: F401
import featurelib as fl
import savedit
import wheelprops as W
import nodescript  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
WOLF, ORANGE, CAT, EAGLE = 0xb6f2da7a, 0xc69879c5, 0xf253ef95, 0x764295ab
INV, CATS = W.INV, list(W.CATS)


def _signed(h):
    h &= 0xffffffff
    return h - (1 << 32) if h >= (1 << 31) else h


def wheel_section(rows):
    parts = []
    for inv, cat, item in rows:
        parts.append('{"$0x3e226822":%d,"$0x91e5dfe8":%d,"$0x063fa3f2":%d}'
                     % (inv, _signed(cat), _signed(item)))
    return ('{"$0x24d043f2":{"$0xe20d2759":{"$0x45a134ec":{"$0x49c1a68a":[%s],"$0x3614fa8b":[]}}}}'
            % ','.join(parts)).encode()


def make():
    rows = []
    for who in ('lucia', 'jason'):
        for cat in CATS:
            for _ in range(3):
                rows.append((INV[who], cat, 0))
    looks = synth.code_section(W.LOOKS, {'$0x32fe6867': []})
    return synth.container([(W.SEC, wheel_section(rows[:18])), (W.LOOKS, looks)])


def code(fn):
    try:
        fn()
    except fl.FeatureError as e:
        return str(e)
    return None


class Catalogue(unittest.TestCase):
    def test_heads_offered_both_characters(self):
        r = W.read(make())
        for who in ('jason', 'lucia'):
            ids = {x['id'] for x in r['characters'][who]['catalogue']}
            self.assertTrue({'b6f2da7a', 'c69879c5', 'f253ef95'} <= ids)
            self.assertNotIn('764295ab', ids)
            wolf = next(x for x in r['characters'][who]['catalogue'] if x['id'] == 'b6f2da7a')
            self.assertEqual(wolf['cat'], 'masks')
            self.assertEqual(wolf['grade'], 'ps5')
            self.assertIn('Jason', wolf['note'])
            self.assertIn('Lucia', wolf['note'])

    def test_eagle_not_in_novelty(self):
        self.assertNotIn(EAGLE, W.NOVELTY)
        self.assertIn(WOLF, W.NOVELTY)
        self.assertIn(ORANGE, W.NOVELTY)
        self.assertIn(CAT, W.NOVELTY)


class Apply(unittest.TestCase):
    def test_jason_wolf_writes_face_cover_row(self):
        b = make()
        out, log = W.apply(b, {'experimental': True, 'who': 'jason',
                               'slots': [{'category': 'masks', 'index': 0, 'item': 'b6f2da7a'}]})
        self.assertEqual(log[0]['slots'][0]['to'], 'b6f2da7a')
        masks = next(s for s in W.read(out)['characters']['jason']['slots'] if s['category'] == 'masks')
        self.assertEqual(masks['rows'][0]['item'], 'b6f2da7a')
        self.assertTrue(masks['rows'][0]['confirmed'])
        # InventoryId stays Jason's; category face-cover 04d4c7f4
        rows = W._rows(fl.Save(out).text(W.SEC))
        inv, cat, item, _ = next(r for r in rows if r[0] == INV['jason'] and r[2] == WOLF)
        self.assertEqual(inv, 3221225475)
        self.assertEqual(cat, 0x04d4c7f4)
        self.assertEqual(item, WOLF)

    def test_lucia_cat_allowed(self):
        b = make()
        out, log = W.apply(b, {'experimental': True, 'who': 'lucia',
                               'slots': [{'category': 'masks', 'index': 1, 'item': 'f253ef95'}]})
        self.assertTrue(log)
        masks = next(s for s in W.read(out)['characters']['lucia']['slots'] if s['category'] == 'masks')
        self.assertEqual(masks['rows'][1]['item'], 'f253ef95')
        rows = W._rows(fl.Save(out).text(W.SEC))
        inv, cat, item, _ = next(r for r in rows if r[0] == INV['lucia'] and r[2] == CAT)
        self.assertEqual(inv, 3221225474)
        self.assertEqual(cat, 0x04d4c7f4)

    def test_eagle_refused(self):
        b = make()
        self.assertEqual(code(lambda: W.apply(b, {'experimental': True, 'who': 'jason',
                                                  'slots': [{'category': 'masks', 'index': 0,
                                                             'item': '764295ab'}]})),
                         'not_offered')

    def test_savedit_path(self):
        b = make()
        out, log = savedit.apply(b, {'wheel': {'experimental': True, 'who': 'jason',
                                               'slots': [{'category': 'masks', 'index': 0,
                                                          'item': 'c69879c5'}]}})
        self.assertTrue(any(x.get('what') == 'wheel' for x in log))
        self.assertEqual(W.read(out)['characters']['jason']['slots'][2]['rows'][0]['item'], 'c69879c5')


UI_SCRIPT = r"""
const assert = require('node:assert/strict');
const js = require('node:fs').readFileSync(process.argv[1], 'utf8');
assert.ok(js.includes('novelty heads'));
assert.ok(js.includes('Equipment wheel props'));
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
