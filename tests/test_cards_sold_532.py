# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GitHub #532: restore sold/pawned collectible cards to the reclaim shape with a pocket item (CARDS SOLD).

A sold card is (7, 1, 1) without its item; one sold card picked up again is (7, 2, 1) with its item
(collectibles2 CARDS BACK evidence). This repair raises foundCounts to at least 2 and gives the item.
"""
import pathlib
import shutil
import subprocess
import unittest

import synth  # noqa: F401
import featurelib as fl
import collectibles2 as K
import items
from test_cards_back_156 import card_save, entries, held
import nodescript  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
OWN = 1795700000
SOLD = (OWN, K.RETURNED, 1, 1)
RECLAIMED = (OWN, K.RETURNED, 2, 1)
# first few card keys for a small sold set
KEYS = list(K.CARDS)[:3]


def sold_save(sold=KEYS, held_keys=(), lucia=(), jason=()):
    """Tables with sold cards at (7,1,1); optional already-held reclaim shape; pocket rows for held_keys."""
    inf = {k: (0, 0, 0, 0) for k in K.CARDS}
    for k in sold:
        inf[k] = SOLD
    for k in held_keys:
        inf[k] = RECLAIMED
    return card_save(infinite=inf, lucia=lucia or (), jason=jason or (), cards=len(sold) + len(held_keys),
                     coll=len(sold) + len(held_keys), sets=0, pct=0.0)


def choice(who='lucia'):
    return {'categories': [], 'repair': ['cards_sold'], 'card_character': who, 'experimental': ['cardssold']}


class SoldRestore(unittest.TestCase):
    def test_read_counts_sold(self):
        b = sold_save()
        cards = next(c for c in K.read(b)['categories'] if c['key'] == 'cards')
        self.assertEqual(cards['items']['sold'], 3)
        self.assertEqual(K.read(b)['repairs']['cardsSold']['sold'], 3)

    def test_restore_reclaim_shape_and_item(self):
        b = sold_save()
        self.assertEqual(held(b), set())
        out, log = K.apply(b, choice())
        line, = [x for x in log if x.get('what') == 'cards_sold' and x.get('items')]
        self.assertEqual(line['items'], 3)
        self.assertTrue(line['experimental'])
        after = entries(out, KEYS)
        for k in KEYS:
            self.assertEqual(after[k][1], K.RETURNED)
            self.assertGreaterEqual(after[k][2], 2)
            self.assertEqual(after[k][3], 1)
        self.assertEqual(held(out), {K.CARD_ITEM[k] for k in KEYS})
        # applying again changes nothing
        self.assertEqual(K.apply(out, choice()), (out, []))

    def test_already_reclaimed_is_noop(self):
        b = sold_save(sold=(), held_keys=KEYS, lucia=KEYS)
        self.assertEqual(K.apply(b, choice()), (b, []))

    def test_refusals(self):
        b = sold_save()
        with self.assertRaises(fl.FeatureError) as e:
            K.apply(b, {'categories': [], 'repair': ['cards_sold'], 'card_character': 'lucia'})
        self.assertEqual(str(e.exception), 'unproven_format')
        with self.assertRaises(fl.FeatureError) as e:
            K.apply(b, {'categories': [], 'repair': ['cards_sold'], 'experimental': ['cardssold']})
        self.assertEqual(str(e.exception), 'bad_request')


UI_SCRIPT = r"""
const assert = require('node:assert/strict');
const js = require('node:fs').readFileSync(process.argv[1], 'utf8');
assert.ok(js.includes('cards_sold'));
assert.ok(js.includes('cardssold'));
assert.ok(js.includes('Restore sold or pawned cards'));
assert.ok(js.includes('Restore sold cards'));
assert.ok(js.includes("repair.includes('cards_sold')"));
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
