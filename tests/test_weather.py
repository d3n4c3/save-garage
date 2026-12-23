"""Cinematic weather on load (engine/weather.py), on the teleport fixture's ScriptInitialSpawn layout.

LastWeatherPrev / Next / Interp are confirmed in InitialSpawnSaveData (0 / 0 / 0.000000). Type 0 is confirmed from
the save format; other types are Rockstar-style name hashes and labeled unconfirmed. WeatherTypeSeason is written only
when the field is already present.
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import synth  # noqa: E402
from test_teleport import make as tp_make  # noqa: E402

import featurelib as fl  # noqa: E402
import savedit  # noqa: E402
import weather as We  # noqa: E402


def code(fn):
    try:
        fn()
    except fl.FeatureError as e:
        return str(e)
    return None


def spawn_with_season(season_hash=0, weather=(0, 0, 0.0)):
    """Teleport-shaped InitialSpawnSaveData plus WeatherTypeSeason (absent from the plain fixture)."""
    prev, nxt, interp = weather
    p = '{"$x":%.6f,"$y":%.6f,"$z":%.6f}' % (-3170.608154, -6655.684082, 3.280289)
    ped = ('{"$0x7a47cb05":{"$0xe528fe31":{"$0x4e97df33":%d,"$0x0c928991":%s,"$0x2b1468f0":true,"$0x0834e1d0":155.306183,'
           '"$0x4802abf7":100.000000,"$0x1ab99a0d":772601983,"$0x1b02caf4":[]}}}'
           % (fl.joaat('player_lucia'), p)).encode()
    spawn = ('{"$0x24d043f2":{"$0xec2a7ce9":{"$0x45a134ec":{"$0xdee94c27":{"$0x2118c848":%s,"$0x72f469e2":%d,'
             '"$0xf9c3b122":%d,"$0x353ff1e9":%d,"$0xebc4f380":%.6f,"$0x98775f68":1568021826,"$0x6bc7b5af":false,'
             '"$0x5e5ae6ce":1795510198,"$0xd0186cd3":%d},"$0x9e1e8a1b":[{"$0x5f0b1a1e":0,"$0x0d9b8d5c":0}]}}}}'
             % (p, fl.joaat('player_lucia') - (1 << 32) if fl.joaat('player_lucia') >= 1 << 31 else fl.joaat('player_lucia'),
                prev, nxt, interp, season_hash)).encode()
    other = synth.code_section(0x765fb4e3, {'$0xc8893d05': 9})
    persist = synth.code_section(0x5399d3f4, {})
    return synth.container([(0x765fb4e3, other), (0x5399d3f4, persist), (0xe528fe31, ped), (We.SEC, spawn)])


class Read(unittest.TestCase):
    def test_fixture_defaults(self):
        r = We.read(tp_make())
        self.assertEqual(r['risk'], 'experimental')
        self.assertEqual(r['prev']['id'], '00000000')
        self.assertEqual(r['prev']['grade'], 'confirmed')
        self.assertFalse(r['hasSeason'])
        self.assertTrue(any(t['grade'] == 'confirmed' for t in r['types']))
        self.assertTrue(any(t['grade'] == 'unconfirmed' for t in r['types']))


class Apply(unittest.TestCase):
    def test_snap_to_thunder(self):
        b = tp_make()
        out, log = We.apply(b, {'experimental': True, 'type': '44edb314'})  # THUNDER, unconfirmed
        self.assertEqual(log[0]['type']['to'], '44edb314')
        self.assertEqual(log[0]['type']['grade'], 'unconfirmed')
        r = We.read(out)
        self.assertEqual(r['prev']['id'], r['next']['id'], '44edb314')
        self.assertEqual(r['interp'], 0.0)
        # only ScriptInitialSpawn changes
        diff = {e[0] for e, s, t in zip(fl.Save(b).ents, fl.Save(b).secs, fl.Save(out).secs) if s != t}
        self.assertEqual(diff, {We.SEC})

    def test_type_zero_confirmed(self):
        b = tp_make()
        on, _ = We.apply(b, {'experimental': True, 'type': 'RAIN'})
        out, log = We.apply(on, {'experimental': True, 'type': '0'})
        self.assertEqual(log[0]['type']['to'], '00000000')
        self.assertEqual(log[0]['type']['grade'], 'confirmed')
        self.assertEqual(We.read(out)['prev']['id'], '00000000')

    def test_idempotent(self):
        b = tp_make()
        out, _ = We.apply(b, {'experimental': True, 'type': '48bf72a9'})
        self.assertEqual(We.apply(out, {'experimental': True, 'type': '48bf72a9'}), (out, []))

    def test_season_when_present(self):
        b = spawn_with_season(fl.joaat('winter'))
        r = We.read(b)
        self.assertTrue(r['hasSeason'])
        self.assertEqual(r['season']['id'], 'winter')
        out, log = We.apply(b, {'experimental': True, 'type': '00000000', 'season': 'summer'})
        self.assertEqual(log[0]['season']['id'], 'summer')
        self.assertEqual(We.read(out)['season']['id'], 'summer')

    def test_season_absent_refused(self):
        b = tp_make()
        self.assertEqual(code(lambda: We.apply(b, {'experimental': True, 'season': 'summer'})), 'layout_changed')

    def test_refusals(self):
        b = tp_make()
        self.assertEqual(code(lambda: We.apply(b, {'type': '44edb314'})), 'experimental_off')
        self.assertEqual(code(lambda: We.apply(b, {'experimental': True, 'type': 'deadbeef'})), 'not_offered')
        self.assertEqual(code(lambda: We.apply(b, {'experimental': True})), 'bad_request')

    def test_savedit_path(self):
        b = tp_make()
        # world.apply needs SimpleVariables + Persistence (tp_make has them); weather rides world.weather
        out, log = savedit.apply(b, {'world': {'weather': {'experimental': True, 'type': 'THUNDER'}}})
        self.assertTrue(any(x.get('what') == 'weather' for x in log))
        self.assertEqual(We.read(out)['next']['id'], '44edb314')


if __name__ == '__main__':
    unittest.main()
