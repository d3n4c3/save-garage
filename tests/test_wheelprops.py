"""Equipment-wheel hats / glasses / masks (engine/wheelprops.py), on a small synthetic ScriptOutfits section.

Jason's black surgical mask 6fa0a94b on a face-cover wheel row is the PS5-confirmed write (docs/outfit-notes.md).
PlayerAppearance must stay byte-identical. Hats and glasses are offered but untested.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import synth  # noqa: E402

import featurelib as fl  # noqa: E402
import savedit  # noqa: E402
import wheelprops as W  # noqa: E402

INV = W.INV
CATS = list(W.CATS)
MASK = 0x6fa0a94b
LOOKS = W.LOOKS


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


def make(extra=()):
    rows = []
    for who in ('lucia', 'jason'):
        for cat in CATS:
            for _ in range(3):
                rows.append((INV[who], cat, 0))
    rows.extend(extra)
    looks = synth.code_section(LOOKS, {'$0x32fe6867': []})
    return synth.container([(W.SEC, wheel_section(rows[:18])), (LOOKS, looks)])


def code(fn):
    try:
        fn()
    except fl.FeatureError as e:
        return str(e)
    return None


class Read(unittest.TestCase):
    def test_empty_wheel(self):
        r = W.read(make())
        self.assertEqual(r['risk'], 'experimental')
        self.assertIsNone(r.get('problem'))
        for who in ('lucia', 'jason'):
            masks = next(s for s in r['characters'][who]['slots'] if s['category'] == 'masks')
            self.assertEqual(len(masks['rows']), 3)
            self.assertTrue(all(row['empty'] for row in masks['rows']))
        self.assertTrue(any(x['id'] == '6fa0a94b' for x in r['characters']['jason']['catalogue']))


class Apply(unittest.TestCase):
    def test_jason_mask_ps5_path(self):
        b = make()
        out, log = W.apply(b, {'experimental': True, 'who': 'jason',
                               'slots': [{'category': 'masks', 'index': 0, 'item': '6fa0a94b'}]})
        self.assertEqual(log[0]['slots'][0]['to'], '6fa0a94b')
        row = W.read(out)['characters']['jason']['slots']
        masks = next(s for s in row if s['category'] == 'masks')['rows'][0]
        self.assertEqual(masks['item'], '6fa0a94b')
        self.assertTrue(masks['confirmed'])
        self.assertEqual(fl.Save(b).text(LOOKS), fl.Save(out).text(LOOKS))
        # other sections unchanged; ScriptOutfits only
        self.assertEqual({e[0] for e, s, t in zip(fl.Save(b).ents, fl.Save(b).secs, fl.Save(out).secs) if s != t},
                         {W.SEC})

    def test_clear_and_idempotent(self):
        b = make()
        on, _ = W.apply(b, {'experimental': True, 'who': 'jason',
                            'slots': [{'category': 'masks', 'index': 1, 'item': '6fa0a94b'}]})
        off, log = W.apply(on, {'experimental': True, 'who': 'jason',
                                'slots': [{'category': 'masks', 'index': 1, 'item': None}]})
        self.assertTrue(log)
        masks = next(s for s in W.read(off)['characters']['jason']['slots'] if s['category'] == 'masks')
        self.assertTrue(masks['rows'][1]['empty'])
        self.assertEqual(W.apply(off, {'experimental': True, 'who': 'jason',
                                       'slots': [{'category': 'masks', 'index': 1, 'item': None}]}), (off, []))

    def test_refusals(self):
        b = make()
        self.assertEqual(code(lambda: W.apply(b, {'who': 'jason', 'slots': [{'category': 'masks', 'index': 0, 'item': MASK}]})),
                         'experimental_off')
        self.assertEqual(code(lambda: W.apply(b, {'experimental': True, 'who': 'lucia',
                                                  'slots': [{'category': 'masks', 'index': 0, 'item': '6fa0a94b'}]})),
                         'not_offered')
        self.assertEqual(code(lambda: W.apply(b, {'experimental': True, 'who': 'jason',
                                                  'slots': [{'category': 'masks', 'index': 9, 'item': MASK}]})),
                         'bad_request')
        self.assertEqual(code(lambda: W.apply(b, {'experimental': True, 'who': 'jason',
                                                  'slots': [{'category': 'hats', 'index': 0, 'item': 'deadbeef'}]})),
                         'not_offered')

    def test_savedit_path(self):
        b = make()
        out, log = savedit.apply(b, {'wheel': {'experimental': True, 'who': 'jason',
                                               'slots': [{'category': 'masks', 'index': 0, 'item': '6fa0a94b'}]}})
        self.assertTrue(any(x.get('what') == 'wheel' for x in log))
        self.assertEqual(W.read(out)['characters']['jason']['slots'][2]['rows'][0]['item'], '6fa0a94b')


if __name__ == '__main__':
    unittest.main()
