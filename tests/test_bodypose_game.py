# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The Body sliders 3D preview driven by the game's own body-shape poses (body-preview-accuracy, experimental; the pose
maths ported from romeroej2's upstream PR #464):
- controlName maps every named Body slider to its rig control, including Breasts: plastic / spacing and Belly: roundness;
- poseDelta takes a control's change against neutral, and blendPose lays each slider's change on the model's rest pose,
  scaled by its amount; a real -1 file is used for negative amounts, a lone +1 file is mirrored (estimated);
- a slider with no usable pose data is handed back as fallback for body3d.js bodyPose;
- ui/app.js loads and caches the manifest's character.poses files and falls back to bodyPose.
No DOM, no WebGL: body3d.js is imported in Node; the wiring is checked against the source."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'ui'
NODE = shutil.which('node')
APP = (UI / 'app.js').read_text('utf-8')
URL = json.dumps((UI / 'body3d.js').as_uri())


def node(script):
    r = subprocess.run([NODE, '--input-type=module', '-e', script], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return json.loads(r.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, 'node is not installed')
class PoseMath(unittest.TestCase):
    def test_control_names(self):
        got = node(f"""
          const m = await import({URL});
          const labels = ['Weight: chest', 'Weight: obliques', 'Muscle: biceps', 'Muscle: obliques', 'Chest: height',
            'Chest: lift', 'Chest: volume', 'Butt: shape', 'Hip: height', 'Thigh: upper width', 'Breasts: plastic',
            'Breasts: spacing', 'Belly: roundness', 'Other: control 12345678'];
          console.log(JSON.stringify(labels.map(l => m.controlName(l) ?? null)));
        """)
        self.assertEqual(got, ['gcweightchest', 'gcweightmuffin', 'gcmusclebiceps', 'gcmusclemuffin', 'gcchestheight',
                               'gcbreastheight', 'gcbreasts', 'gcbutt', 'gchipheight', 'gchipwidth', 'gcplasticbreasts',
                               'gcbreastspacing', 'gcbellyround', None])

    def test_blend(self):
        got = node(f"""
          const m = await import({URL});
          const rest = new Map([['BM_L_Breast', [[0, 0, 0], [0, 0, 0, 1], [1, 1, 1]]],
                                ['SKEL_Spine2', [[0, 1, 0], [0, 0, 0, 1], [1, 1, 1]]]]);
          const neutral = {{}};
          const poses = {{
            'gcbreasts+1': {{BM_L_Breast: {{t: [0.02, 0.06, -0.1], s: [1, 1, 1.5]}}}},
            'gcweightchest+1': {{SKEL_Spine2: {{t: [0, 1.1, 0], s: [1.2, 1.2, 1.2]}}}},
            'gcweightchest-1': {{SKEL_Spine2: {{s: [0.9, 0.9, 0.9]}}}},
          }};
          const deltas = {{}};
          for (const [k, b] of Object.entries(poses)) deltas[k] = m.poseDelta(rest, neutral, b);
          const half = m.blendPose(rest, deltas, {{'Chest: volume': 0.5}});
          const neg = m.blendPose(rest, deltas, {{'Chest: volume': -1}});
          const wneg = m.blendPose(rest, deltas, {{'Weight: chest': -1}});
          const none = m.blendPose(rest, deltas, {{'Belly: roundness': 1}});
          const zero = m.blendPose(rest, deltas, {{'Chest: volume': 0}});
          console.log(JSON.stringify({{half, neg, wneg, none, zero, files: m.poseFiles({{neutral: 'n', 'gcbreasts+1': 'b', named_thin: 'x'}})}}));
        """)
        b = got['half']['bones']['BM_L_Breast']
        self.assertAlmostEqual(b['t'][2], -0.05)
        self.assertAlmostEqual(b['s'][2], 1.25)
        self.assertEqual(got['half']['game'], ['Chest: volume'])
        n = got['neg']['bones']['BM_L_Breast']
        self.assertAlmostEqual(n['t'][2], 0.1)            # mirrored move
        self.assertAlmostEqual(n['s'][2], 1 / 1.5)        # reciprocal scale
        self.assertEqual(got['neg']['estimated'], ['Chest: volume'])
        w = got['wneg']['bones']['SKEL_Spine2']
        self.assertAlmostEqual(w['s'][0], 0.9)            # the real -1 file, not the reciprocal of +1
        self.assertEqual(got['wneg']['game'], ['Weight: chest'])
        self.assertEqual(got['none']['fallback'], {'Belly: roundness': 1})
        self.assertEqual(got['zero']['bones'], {})
        self.assertEqual(got['files'], {'neutral': 'n', 'gcbreasts+1': 'b'})

    def test_wiring(self):
        # 1.65.0 ships the pose maths in ui/body-preview.js (bodypreview464-165), which replaced this fork's own
        # app.js / body3d.js wiring of the same PR #464 maths; the preview now loads the game's poses from there.
        preview = (UI / 'body-preview.js').read_text('utf-8')
        for needle in ("import('./body-preview.js'", 'preview.bindControls(v, C, signal'):
            self.assertIn(needle, APP)
        for needle in ('player.poses', 'poseDelta(rest, neutral', 'export function blendPose'):
            self.assertIn(needle, preview)
        self.assertNotIn('b3dLoadPoses(', APP)


if __name__ == '__main__':
    unittest.main()
