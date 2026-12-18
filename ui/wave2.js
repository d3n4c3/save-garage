// Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// Wave 2 fan-favorite features: the catalogues behind Ink Theme Packs, Matching Mission Fits and Flame Garage Packs,
// plus One-Click Archetypes' definitions. Data only: every id is one of the engine's own catalogues
// (engine/tattoodata.py, engine/outfitdata.py, engine/garagemods.py, engine/weather.py, engine/fleetpacks.py).
// The page (ui/app.js) queues edits from these through its existing draft handlers; nothing here writes a save.
(() => {
  'use strict';

  // ---- Ink Theme Packs: 8 tattoos per character, all sold by that character's parlours (tattoodata.TATTOOS)
  const INK_PACKS = [
    {id: 'skulls', name: 'Skulls & Death', lucia: ['c84d8134', 'e6cd04cd', 'f559ff05', '7c3754ae', '0ea92d24', '2b0c88a7', '55f6c1fa', '7ecf579f'],
      jason: ['8a9290c3', '16aa589b', 'bc077d0c', 'c62659dd', '1828048e', '16977595', 'fc4a2a23', 'e86dccee']},
    {id: 'roses', name: 'Roses & Florals', lucia: ['95ba96a9', '4ea24b17', 'fb7850e1', '02a95f3b', '7d5eaa53', '75ad0958', '51043721', '71fdcf1b'],
      jason: ['75a2b66e', 'eba8fa2b', 'bf476e82', 'f76b5ecd', '0925823d', 'c59e596a', '78593818', '42a59ae2']},
    {id: 'snakes', name: 'Snakes & Dragons', lucia: ['36a492f0', '92534a3c', '20eeff4c', '7d551142', '932a3cec', '57581772', 'af20c631', 'bb83f027'],
      jason: ['5c7ebe78', '8cd09e38', 'a7470e81', '092396e0', '2780d3fa', '9379c715', '89afc761', '0499cce3']},
    {id: 'money', name: 'Money & Vice', lucia: ['b7001402', '07c20c0b', '440392ae', '90ab2c00', 'b247ea02', 'cf1cbbcf', '3e7d1109', '6147da6f'],
      jason: ['06c55c6c', '67215a51', 'b28e41a5', '9f099a9c', '940c1071', '98ac8891', 'daf5130d', 'cbb7f24f']},
    {id: 'pinups', name: 'Pinups', lucia: ['1f3c29c6', '04465ce7', '1db2e362', '2179cf81', 'abaab0c7', '78d27e7b', '4403b1d5', 'ba4562e9'],
      jason: ['e759d275', '76e451a0', '1626f86a', '86c2b547', '3b162313', 'df069d18', '32bc030e', '7bb27b5b']},
    {id: 'daggers', name: 'Daggers & Weapons', lucia: ['0378e43c', '2e85dbf0', '19393658', '35be83ca', '47216470', '74470ec5', '322d7907', 'eaa1d92a'],
      jason: ['d5bda4aa', 'f1ab0542', '13636eb5', '371a0c42', '3b980bda', 'a26fb44d', 'e6789d36', '8bef110e']},
    {id: 'animals', name: 'Animals', lucia: ['2d1e7d52', '4d17a931', 'a868059d', '2d6d4fcc', '2c5831d5', '70120709', '88824bb6', '84e32938'],
      jason: ['964e87c0', '1d0ac77c', '9c36603a', '56583771', '5c0ceafe', '2d36f97e', 'd9093af3', 'a490da55']},
  ];

  // ---- Matching Mission Fits: missions / outfit groups with an outfit for both Lucia and Jason (outfitdata.OUTFITS).
  // One outfit each, preferring the ones tested on a PS5 (src 'leonida').
  const MISSION_FITS = [
    ['The Cartel Heist', 'l-e251a9c6-ps5', 'j-6d89bedc-ps5'], ['VCIA Takedown', 'l-vcia-attendant-ps5', 'j-880274e1-ps5'],
    ['Police', 'l-police-ps5', 'j-ca6379ea-ps5'], ['Jumpsuit', 'l-9c0b9d3b-ps5', 'j-9c0b9d3b-ps5'],
    ['Operation Savage Glory', 'l-ca6379ea-ps5', 'j-9dc7a0b3-ps5'], ['Bird in the Hand', 'l-fd375f91-ps5', 'j-fd375f91-ps5'],
    ['Dirt Bike', 'l-dirt-bike-ps5', 'j-563e915a'], ['Party Hard', 'l-look-1a8efdcc', 'j-look-2d3407be'],
    ['Ocean Beach', 'l-look-644b2824', 'j-look-5c61bcac'], ['Mall Rats', 'l-9dc7a0b3-ps5', 'j-look-df2a68ca'],
    ['The AudaCity', 'l-b8a05664-ps5', 'j-look-b34e15f7'], ['Day Release', 'l-day-release-ps5', 'j-look-30e2daa9'],
    ['Coming Home', 'l-a1205245', 'j-look-1dbcb0a1'], ['Diver', 'l-9c0b9d3b', 'j-ca6379ea'], ['Nudist', 'l-e251a9c6', 'j-e251a9c6'],
    ['Recalibration', 'l-look-9fc17beb', 'j-look-fa5c9bce'], ['Tourist Trap', 'l-look-7244e014', 'j-look-bdd802bd'],
    ['Building a Life', 'l-look-ca44f1d2', 'j-look-a8d7580a'], ['Thrillbillies', 'l-look-7d724391', 'j-look-695b4a1d'],
    ['Breakfast Run', 'l-look-8863d80c', 'j-look-bcc178d8'], ['Meet the Heders', 'l-look-085c5967', 'j-look-a6b3fc24'],
    ['Making Gainz', 'l-look-d7447b4c', 'j-look-19616445'], ['Headliners', 'l-look-d24b705e', 'j-look-b98c283c'],
    ["Child's Play", 'l-look-f6e73785', 'j-look-248d7e45'], ['Starting From Zero', 'l-look-d60c0ba8', 'j-look-811ab9b2'],
    ['The End of the Road', 'l-look-bcba5901', 'j-look-d5805576'], ['Sunset', 'l-look-3d5a6fb4', 'j-look-c2b72c84'],
    ['Catching a Whale', 'l-look-360dba32', 'j-look-64637823'], ['Flashback scenes', 'l-look-23d30410', 'j-look-425babcf'],
  ].map(([name, lucia, jason]) => ({name, lucia, jason}));

  // ---- Flame Garage Packs (experimental): exhaust flame parts (garagemods 'exhaust_vfx' options). 'colors' cycle across
  // the ticked cars. Flame Lick (c348643c, ae0139ae, e60629b7) is a livery, not an exhaust flame, so it rides along as
  // 'livery' and goes only on cars whose livery list offers it (the '50 Hermes).
  const FLAME_COLORS = [
    {id: '5760579b', name: 'Blue flame'}, {id: 'ac33f140', name: 'Cyan flame'}, {id: '1f7c6f61', name: 'Green flame'},
    {id: '9c6dde50', name: 'Lime Green flame'}, {id: '1b921e98', name: 'Pink flame'}, {id: '7da6ac13', name: 'Hot Pink flame'},
    {id: '4b04cc43', name: 'Purple flame'}, {id: '8c94ad51', name: 'Red flame'}, {id: 'b7a8aecb', name: 'Violet flame'},
    {id: 'd680efa0', name: 'White flame'}, {id: 'f8ccc62d', name: 'Yellow flame'},
  ];
  const FLAME_LICK = [{id: 'c348643c', name: 'Flame Lick'}, {id: 'ae0139ae', name: 'Flame Lick Blue'}, {id: 'e60629b7', name: 'Flame Lick White'}];
  const FLAME_PACKS = [
    {id: 'neon_blue', name: 'Neon Blue', colors: ['5760579b', 'ac33f140']},
    {id: 'toxic_green', name: 'Toxic Green', colors: ['1f7c6f61', '9c6dde50']},
    {id: 'vice', name: 'Vice Pink / Purple', colors: ['7da6ac13', '1b921e98', '4b04cc43', 'b7a8aecb']},
    {id: 'inferno', name: 'Inferno Red / Yellow', colors: ['8c94ad51', 'f8ccc62d']},
    {id: 'lick', name: 'Flame Lick Showcase', colors: ['d680efa0', 'f8ccc62d', '8c94ad51'], livery: FLAME_LICK.map(x => x.id)},
  ];

  // ---- One-Click Archetypes: whole-save starter bundles. Each step names an edit the page already supports.
  const ARCHETYPES = [
    {id: 'kingpin', name: 'Vice Kingpin', tagline: 'Big money, every gun, night-time Vice style',
      bank: 'max', guns: 'all', ammo: true, weather: '8e581280', time: {hour: 22, minute: 0},
      outfits: {lucia: 'l-e251a9c6-ps5', jason: 'j-6d89bedc-ps5'}, outfitName: 'The Cartel Heist', plates: 'vice'},
    {id: 'racer', name: 'Street Racer', tagline: 'Sunset runs, race-ready supplies, clean plates',
      bank: 250000, guns: 'verified', ammo: true, weather: '2414fbc6', time: {hour: 19, minute: 0},
      outfits: {lucia: 'l-dirt-bike-ps5', jason: 'j-563e915a'}, outfitName: 'Dirt Bike', plates: 'blank'},
    {id: 'beach', name: 'Beach Day', tagline: 'Sunny midday, Ocean Beach fits, boats on call',
      bank: null, guns: null, ammo: false, weather: 'e082bea7', time: {hour: 13, minute: 0},
      outfits: {lucia: 'l-look-644b2824', jason: 'j-look-5c61bcac'}, outfitName: 'Ocean Beach', fleet: 'harbor'},
    {id: 'chaos', name: 'Chaos Sandbox', tagline: 'Heavy weapons and ammo, a thunderstorm, the military fleet',
      bank: 'max', guns: 'all', ammo: true, weather: '44edb314', time: {hour: 3, minute: 0},
      outfits: {lucia: 'l-police-ps5', jason: 'j-ca6379ea-ps5'}, outfitName: 'Police', fleet: 'military'},
  ];

  window.SG_WAVE2 = {INK_PACKS, MISSION_FITS, FLAME_COLORS, FLAME_LICK, FLAME_PACKS, ARCHETYPES};
})();

