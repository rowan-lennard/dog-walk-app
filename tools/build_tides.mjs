// Writes data/tides.json: tide constants for the gauge our tide times come from.
// Run from the repo root:  npm i --no-save @neaps/tide-database && node tools/build_tides.mjs
// The constants are TICON-4 (CC BY 4.0), via the Neaps tide database (MIT).
// Hinkley Point is the tide gauge for this coast: checked on 10 Dec 2026 against the UK
// Hydrographic Office's times for Hinkley Point (high tides within 3 minutes and 0.05 m)
// and Weston-super-Mare (within 3 minutes, 0.2 m lower). Low tides are less exact
// (up to about 20 minutes and 0.3 m), which is normal for this kind of prediction.
import { writeFileSync } from 'node:fs';
import { stationsById } from '@neaps/tide-database';
const s = stationsById.get('ticon/hinkley_point-hin-gbr-bodc');
const r = (x, n = 4) => +x.toFixed(n);
const out = {
  name: s.name, lat: s.latitude, lon: s.longitude,
  // heights are metres above chart datum (Lowest Astronomical Tide), the same datum as the EMODnet depths
  datum: 'chart datum (LAT)', msl: r(s.datums.MSL, 3),
  datums: Object.fromEntries(Object.entries(s.datums).map(([k, v]) => [k, r(v, 2)])),
  epoch: s.epoch,
  source: s.attribution,
  links: { ticon: 'https://doi.org/10.17882/109129', neaps: 'https://github.com/openwatersio/tide-database' },
  constituents: s.harmonic_constituents.filter(c => c.amplitude > 0.002).map(c => ({ name: c.name, amplitude: r(c.amplitude), phase: r(c.phase, 2) })),
};
writeFileSync('data/tides.json', JSON.stringify(out));
console.log(out.name, out.constituents.length, 'constituents', out.datums);
