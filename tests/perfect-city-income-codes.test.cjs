// The Census median household income has a floor code and a cap code, not amounts: 2499 means "$2,500 or less" and 250001 means "$250,000 or more",
// and neither carries a real margin of error. RENDERER 11-27: the Perfect City page printed a bare $2,499. GEO 11-29: the page and the demo ring range say what they mean.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

function pageModule() {
  const win = {};
  vm.runInNewContext(read('assets/app-perfect-city.js'), { window: win });
  return win.ryagramPerfectCityPage;
}

test('Perfect City: the floor code 2499 reads as $2,500 or less, never a bare $2,499', () => {
  const { incomeText } = pageModule();
  const t = incomeText([2499, null]);
  assert.equal(t, '$2,500 or less (the survey does not publish lower; no margin of error is given for it)');
  assert.doesNotMatch(t, /2,499/);
});

test('Perfect City: the cap code 250001 reads as $250,000 or more', () => {
  const { incomeText } = pageModule();
  assert.equal(incomeText([250001, null]), '$250,000 or more (the survey does not publish higher; no margin of error is given for it)');
});

test('Perfect City: an ordinary income keeps its amount and margin; one dollar above the floor is an amount', () => {
  const { incomeText } = pageModule();
  assert.equal(incomeText([52310, 8120]), "$52,310 (plus or minus $8,120, the survey's 90% margin of error)");
  assert.equal(incomeText([2500, 1900]), "$2,500 (plus or minus $1,900, the survey's 90% margin of error)");
  assert.equal(incomeText(null), 'not published for this block group');
});

test('Perfect City: the income shading legend labels the floor code $2,500, not $2,499', () => {
  const src = read('assets/app-perfect-city.js');
  assert.ok(src.includes("v <= BOTTOM_INCOME ? '$2,500'"), 'the legend label names the floor');
});

// the demo ring (geo-catchment.js incomeRangeInside, used by /geo-demo/) keeps the raw range for the contract, and its note says what a code means
const square = (lon, lat, d) => [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]];
function geo() {
  const win = {};
  vm.runInNewContext(read('assets/geo-catchment.js'), { window: win });
  return win.ryagramGeo;
}

test('demo ring: a touched floor-code area is explained in the note', () => {
  const g = geo();
  const site = { lon: -84.19, lat: 39.76 };
  const r = g.incomeRangeInside(site, 500, [{ ring: square(-84.19, 39.76, 0.002), income: 2499 }, { ring: square(-84.188, 39.76, 0.002), income: 61000 }]);
  assert.deepEqual([...r.value], [2499, 61000]);
  assert.match(r.note, /2,499 is the survey floor code: it means \$2,500 or less/);
  assert.doesNotMatch(r.note, /cap code/);
});

test('demo ring: a touched cap-code area is explained; ordinary areas add no code note', () => {
  const g = geo();
  const site = { lon: -84.19, lat: 39.76 };
  const cap = g.incomeRangeInside(site, 500, [{ ring: square(-84.19, 39.76, 0.002), income: 250001 }]);
  assert.match(cap.note, /250,001 is the survey cap code: it means \$250,000 or more/);
  const plain = g.incomeRangeInside(site, 500, [{ ring: square(-84.19, 39.76, 0.002), income: 48000 }]);
  assert.doesNotMatch(plain.note, /code/);
});
