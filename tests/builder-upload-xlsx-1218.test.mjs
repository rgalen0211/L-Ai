// The new builder's "Upload your own data" takes Excel workbooks (Ryan 12-18): assets/app-xlsx-read.js reads an .xlsx in the browser (no library), first sheet or
// the one picked, and the page reads its rows exactly as a CSV's. Every workbook here is invented and built in memory by the little zip writer below.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import zlib from 'node:zlib';

const read = f => fs.readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
function realm(extra = {}) {
  const win = {};
  const ctx = { window: win, console, TextDecoder, TextEncoder, Blob, DecompressionStream, URLSearchParams, ...extra };
  for (const f of ['assets/app-uploads.js', 'assets/app-csv-read.js', 'assets/app-xlsx-read.js']) vm.runInNewContext(read(f), ctx);
  return win;
}
const W = realm();
const X = W.ryagramXlsxRead, R = W.ryagramCsvRead;
const same = (a, b, m) => assert.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)), m);

// ---- a tiny zip writer (deflated or stored entries), enough to make test workbooks
function zip(files, { store = false, flags = 0, badCrc = '' } = {}) {
  const locals = [], centrals = [];
  let offset = 0;
  for (const [name, text] of Object.entries(files)) {
    const data = Buffer.isBuffer(text) ? text : Buffer.from(text, 'utf8');
    const body = store ? data : zlib.deflateRawSync(data);
    let crc = X.crc32(new Uint8Array(data));
    if (name === badCrc) crc = (crc ^ 1) >>> 0;
    const nm = Buffer.from(name, 'utf8');
    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0); lh.writeUInt16LE(20, 4); lh.writeUInt16LE(flags, 6); lh.writeUInt16LE(store ? 0 : 8, 8);
    lh.writeUInt32LE(crc, 14); lh.writeUInt32LE(body.length, 18); lh.writeUInt32LE(data.length, 22); lh.writeUInt16LE(nm.length, 26);
    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0); ch.writeUInt16LE(20, 4); ch.writeUInt16LE(20, 6); ch.writeUInt16LE(flags, 8); ch.writeUInt16LE(store ? 0 : 8, 10);
    ch.writeUInt32LE(crc, 16); ch.writeUInt32LE(body.length, 20); ch.writeUInt32LE(data.length, 24); ch.writeUInt16LE(nm.length, 28); ch.writeUInt32LE(offset, 42);
    locals.push(lh, nm, body); centrals.push(ch, nm);
    offset += 30 + nm.length + body.length;
  }
  const cd = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(centrals.length / 2, 8); end.writeUInt16LE(centrals.length / 2, 10); end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return new Uint8Array(Buffer.concat([...locals, cd, end]));
}
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const col = i => { let s = ''; for (let n = i + 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + ((n - 1) % 26)) + s; return s; };
// sheets: [{ name, hidden, rows: [[cell...]...] }]; a cell is a string (shared string), a number, null, or { v, s, t, f } for a styled or typed one.
function book(sheets, { styles = '', d1904 = false, prefix = '', extra = {} } = {}) {
  const shared = [], idx = new Map();
  const sid = t => { if (!idx.has(t)) { idx.set(t, shared.length); shared.push(t); } return idx.get(t); };
  const P = prefix ? `${prefix}:` : '';
  const files = {
    '[Content_Types].xml': '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
    'xl/workbook.xml': `<?xml version="1.0" encoding="UTF-8"?><${P}workbook xmlns${prefix ? ':' + prefix : ''}="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">`
      + `<${P}workbookPr${d1904 ? ' date1904="1"' : ''}/><${P}sheets>${sheets.map((s, i) => `<${P}sheet name="${esc(s.name)}" sheetId="${i + 1}"${s.hidden ? ' state="hidden"' : ''} r:id="rId${i + 1}"/>`).join('')}</${P}sheets></${P}workbook>`,
    'xl/_rels/workbook.xml.rels': `<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${sheets.map((s, i) => `<Relationship Id="rId${i + 1}" Type="x/worksheet" Target="${s.chart ? 'chartsheets' : 'worksheets'}/sheet${i + 1}.xml"/>`).join('')}<Relationship Id="rS" Type="x/styles" Target="styles.xml"/></Relationships>`,
    ...extra,
  };
  sheets.forEach((s, i) => {
    const rows = s.rows.map((r, ri) => r === null ? '' : `<${P}row r="${ri + 1}">${r.map((c, ci) => {
      if (c === null || c === undefined) return '';
      const ref = s.noRefs ? '' : ` r="${col(ci)}${ri + 1}"`;
      if (typeof c === 'number') return `<${P}c${ref}><${P}v>${c}</${P}v></${P}c>`;
      if (typeof c === 'string') return `<${P}c${ref} t="s"><${P}v>${sid(c)}</${P}v></${P}c>`;
      if (c.t === 'inlineStr') return `<${P}c${ref} t="inlineStr"><${P}is><${P}r><${P}t>${esc(c.v)}</${P}t></${P}r><${P}rPh><${P}t>PHONETIC</${P}t></${P}rPh></${P}is></${P}c>`;
      return `<${P}c${ref}${c.s !== undefined ? ` s="${c.s}"` : ''}${c.t ? ` t="${c.t}"` : ''}>${c.f ? `<${P}f>${esc(c.f)}</${P}f>` : ''}${c.v !== undefined ? `<${P}v>${esc(c.v)}</${P}v>` : ''}</${P}c>`;
    }).join('')}</${P}row>`).join('');
    files[`xl/${s.chart ? 'chartsheets' : 'worksheets'}/sheet${i + 1}.xml`] = `<?xml version="1.0"?><${P}worksheet xmlns${prefix ? ':' + prefix : ''}="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><${P}cols><${P}col min="1" max="3"/></${P}cols><${P}sheetData>${rows}</${P}sheetData></${P}worksheet>`;
  });
  files['xl/sharedStrings.xml'] = `<?xml version="1.0"?><${P}sst xmlns${prefix ? ':' + prefix : ''}="x" count="${shared.length}">${shared.map(t => `<${P}si><${P}t xml:space="preserve">${esc(t)}</${P}t></${P}si>`).join('')}</${P}sst>`;
  if (styles) files['xl/styles.xml'] = styles;
  return zip(files);
}
const STYLES = '<?xml version="1.0"?><styleSheet><numFmts count="4"><numFmt numFmtId="164" formatCode="yyyy"/><numFmt numFmtId="165" formatCode="mmm\\ yyyy"/>'
  + '<numFmt numFmtId="166" formatCode="&quot;Year &quot;0"/><numFmt numFmtId="167" formatCode="[$-409]h:mm\\ AM/PM"/></numFmts>'
  + '<cellXfs count="8"><xf numFmtId="0"/><xf numFmtId="14" applyNumberFormat="1"/><xf numFmtId="164"/><xf numFmtId="165"/><xf numFmtId="9"/><xf numFmtId="166"/><xf numFmtId="167"/><xf numFmtId="46"/></cellXfs></styleSheet>';
const serial = (y, m, d) => (Date.UTC(y, m - 1, d) - Date.UTC(1899, 11, 30)) / 86400000;

const SHOPS = [['State', 'Year', 'Bike shops'], ['Ohio', 2020, 120], ['Ohio', 2021, 131], ['Iowa', 2020, 40], ['Iowa', 2021, null], null, ['Atlantis', 2021, 9], ['Texas', 2020, 300], ['Texas', 2021, 310.5]];

test('STATES: the first sheet of a workbook reads like the same table as a CSV, with problems at the sheet\'s own row numbers', async () => {
  const b = await X.open(book([{ name: 'Shops', rows: SHOPS }]));
  same(b.sheets, [{ name: 'Shops', hidden: false }]);
  assert.equal(b.first, 'Shops');
  const rows = await b.rows('Shops');
  same(rows[0], ['State', 'Year', 'Bike shops']);
  same(rows[4], ['Iowa', '2021']);
  same(rows[5], []);
  same(rows[8], ['Texas', '2021', '310.5']);
  const got = R.read('', { rows });
  assert.equal(got.ok, true);
  same(got.blockers, []);
  assert.equal(got.geography, 'us_states');
  const unknown = got.problems.find(p => /Atlantis/.test(p));
  assert.match(unknown, /row 7\b/, 'the bad place is said at row 7, as Excel numbers it (row 6 is blank)');
  assert.ok(got.problems.some(p => /row 5\b/.test(p) && /blank|no number|empty/i.test(p)), got.problems.join(' | '));
  // the same table as a CSV: the same reading, and the CSV row numbers count the lines of the CSV
  const csv = X.csvOf(rows);
  const viaCsv = R.read(csv);
  same(viaCsv.mapping, got.mapping);
  same(viaCsv.found, got.found);
  same(viaCsv.table, got.table);
  assert.match(viaCsv.problems.find(p => /Atlantis/.test(p)), /row 6\b/);
});

test('SHEETS: hidden sheets and chart sheets are left out, the first shown sheet is the default, and another can be picked', async () => {
  const b = await X.open(book([
    { name: 'Secret', hidden: true, rows: [['a'], ['b']] },
    { name: 'Chart 1', chart: true, rows: [['x']] },
    { name: 'Notes & sources', rows: [['Made up for a test']] },
    { name: 'Counts', rows: SHOPS },
  ]));
  same(b.sheets.map(s => s.name), ['Notes & sources', 'Counts']);
  assert.equal(b.first, 'Notes & sources');
  const notes = R.read('', { rows: await b.rows('Notes & sources') });
  assert.equal(notes.ok, false);
  assert.match(notes.blockers.join(' '), /no rows of data/);
  const counts = R.read('', { rows: await b.rows('Counts') });
  assert.equal(counts.ok, true);
  assert.equal(counts.geography, 'us_states');
});

test('CELLS: dates as the person sees them (day, month, year, 1904 workbooks), percents, times kept as numbers, inline and formula strings, TRUE/FALSE, errors', async () => {
  const cells = [['Kind', 'Cell'],
    ['day', { v: serial(2021, 3, 9), s: 1 }], ['year', { v: serial(2019, 7, 1), s: 2 }], ['month', { v: serial(2020, 2, 1), s: 3 }],
    ['percent', { v: 0.125, s: 4 }], ['quoted 0 format', { v: 2018, s: 5 }], ['time', { v: 0.5, s: 6 }], ['builtin time', { v: 0.25, s: 7 }],
    ['inline', { t: 'inlineStr', v: 'Iowa & Ohio' }], ['formula', { t: 'str', f: 'A1&"x"', v: 'Kindx' }], ['bool', { t: 'b', v: '1' }], ['error', { t: 'e', v: '#N/A' }],
    ['iso', { t: 'd', v: '2022-05-06T00:00:00' }], ['float', 0.1 + 0.2], ['escaped', 'a_x000D_b']];
  const rows = await (await X.open(book([{ name: 'S', rows: cells }], { styles: STYLES }))).rows('S');
  const by = Object.fromEntries(rows.slice(1).map(r => [r[0], r[1]]));
  same(by, { day: '2021-03-09', year: '2019', month: '2020-02', percent: '12.5%', 'quoted 0 format': '2018', time: '0.5', 'builtin time': '0.25', inline: 'Iowa & Ohio',
    formula: 'Kindx', bool: 'TRUE', error: '#N/A', iso: '2022-05-06', float: '0.3', escaped: 'a\rb' });
  const r1904 = await (await X.open(book([{ name: 'S', rows: [['d'], [{ v: serial(2021, 3, 9) - 1462, s: 1 }]] }], { styles: STYLES, d1904: true }))).rows('S');
  assert.equal(r1904[1][0], '2021-03-09');
  // a month column formatted "mmm yyyy" is read as months by the page, as a CSV of 2020-01 would be
  const monthly = [['State', 'Month', 'Visits']];
  for (const st of ['Ohio', 'Utah']) for (let m = 1; m <= 6; m++) monthly.push([st, { v: serial(2020, m, 1), s: 3 }, m * 10]);
  const got = R.read('', { rows: await (await X.open(book([{ name: 'M', rows: monthly }], { styles: STYLES }))).rows('M') });
  assert.equal(got.ok, true);
  assert.equal(got.mapping.cadence, 'monthly');
});

test('XML: namespace prefixes, cells with no reference, gaps between cells and entities all read the same', async () => {
  const rows = await (await X.open(book([{ name: 'P', noRefs: true, rows: [['State', 'Year', 'N'], ['Ohio', 2020, 5]] }], { prefix: 'x' }))).rows('P');
  same(rows, [['State', 'Year', 'N'], ['Ohio', '2020', '5']]);
  const gap = await (await X.open(book([{ name: 'G', rows: [['A', null, 'C'], [null, null, 'z & <y>']] }]))).rows('G');
  same(gap, [['A', '', 'C'], ['', '', 'z & <y>']]);
});

test('REFUSED: not a workbook, password-protected, damaged, too big, an old browser; each in plain words and nothing half-read', async () => {
  const no = async (bytes, re, lim, w = W) => {
    let err;
    try { await (await w.ryagramXlsxRead.open(bytes, lim)).rows(); } catch (e) { err = e; }
    assert.ok(err, 'refused');
    assert.ok(err instanceof w.ryagramXlsxRead.BookError, `a plain refusal, not a crash: ${err && err.stack}`);
    assert.match(err.message, re);
    assert.doesNotMatch(err.message, /undefined|null|NaN|\[object/);
  };
  await no(new TextEncoder().encode('State,Year,N\nOhio,2020,1\n'), /not an Excel workbook inside/);
  await no(new Uint8Array([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1, 0, 0, 0, 0]), /password-protected/);
  await no(zip({ 'xl/workbook.xml': '<workbook/>' }, { flags: 1 }), /password-protected/);
  const good = book([{ name: 'S', rows: SHOPS }]);
  await no(good.slice(0, good.length - 30), /not an Excel workbook inside/);
  const files = { 'xl/workbook.xml': '<workbook><sheets><sheet name="S" r:id="r1"/></sheets></workbook>',
    'xl/_rels/workbook.xml.rels': '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>',
    'xl/worksheets/sheet1.xml': `<worksheet><sheetData>${'<row><c><v>1</v></c></row>'.repeat(4000)}</sheetData></worksheet>` };
  await no(zip(files, { badCrc: 'xl/worksheets/sheet1.xml' }), /not an Excel workbook inside/);
  await no(zip(files), /too big to read here/, { part: 1000 });
  await no(zip(files), /too big to read here/, { entries: 2 });
  await no(zip({ 'xl/workbook.xml': '<workbook><sheets/></workbook>' }), /no sheets of cells/);
  await no(zip({ 'docProps/app.xml': '<x/>' }), /not an Excel workbook inside/);
  await no(good, /cannot open Excel files/, {}, realm({ DecompressionStream: undefined }));
  // a stored (not deflated) workbook is fine
  const stored = zip(files, { store: true });
  assert.equal((await (await X.open(stored)).rows('S')).length, 4000);
});

test('REFUSALS AND VIEWS: a workbook gets the same refusals and the same reading as the CSV of its sheet', async () => {
  const shapes = {
    wide: [['State', '2019', '2020', '2021'], ['Ohio', 1, 2, 3], ['Iowa', 4, 5, 6]],
    countries: [['Country', 'Year', 'N'], ['France', 2020, 1], ['Japan', 2020, 2], ['Peru', 2021, 3]],
    counties: [['County', 'State', 'Year', 'Gardens'], ['Adams County', 'Ohio', 2020, 3], ['Adams County', 'Iowa', 2020, 4], ['Allen County', 'Ohio', 2021, 5]],
    fips: [['FIPS', 'Year', 'N'], ['39001', 2020, 1], ['39003', 2021, 2]],
  };
  for (const [name, rows] of Object.entries(shapes)) {
    const sheet = await (await X.open(book([{ name, rows }]))).rows(name);
    const a = R.read('', { rows: sheet }), b = R.read(X.csvOf(sheet));
    same([a.ok, a.blockers, a.found, a.geography, a.mapping], [b.ok, b.blockers, b.found, b.geography, b.mapping], name);
  }
  assert.equal(R.read('', { rows: shapes.countries.map(r => r.map(String)) }).ok, false);
  assert.equal(R.read('', { rows: shapes.counties.map(r => r.map(String)) }).geography, 'us_counties');
});

test('CSV OF A SHEET: every row as wide as the widest, quoted where a comma, quote, semicolon, tab, line break or edge space would change it, blank rows dropped', () => {
  const rows = [['Place', 'Year', 'Note'], ['Ohio', '2020', 'a, "b"; c'], [], ['Iowa', '2021', ' x\ty\n'], ['Utah', '2020', '', '', '']];
  const csv = X.csvOf(rows);
  assert.equal(csv, 'Place,Year,Note\r\nOhio,2020,"a, ""b""; c"\r\nIowa,2021," x\ty\n"\r\nUtah,2020,\r\n');
  same(R.parse(csv).rows, [['Place', 'Year', 'Note'], ['Ohio', '2020', 'a, "b"; c'], ['Iowa', '2021', ' x\ty\n'], ['Utah', '2020', '']]);
  assert.equal(X.csvOf([]), '');
  // a semicolon or a tab is quoted too, so a reader that guesses the separator from the first line still sees one cell
  assert.equal(X.csvOf([['Sales; total', 'Year'], ['Ohio\tOH', '2020']]), '"Sales; total",Year\r\n"Ohio\tOH",2020\r\n');
});

test('DATE FORMATS: which number formats are dates, and how much of the date the person sees', () => {
  same([14, 17, 22, 18, 45, 46, 0, 9].map(id => X.dateKind(id, '')), ['day', 'month', 'day', '', '', '', '', '']);
  same(['yyyy', 'mmm yyyy', 'yyyy-mm-dd', 'dd/mm/yy', 'h:mm', '[h]:mm:ss', '"Year "0', '0.00%', '[$-409]mmmm\\ yyyy;@', '"day" 0'].map(c => X.dateKind(200, c)),
    ['year', 'month', 'day', 'day', '', '', '', '', 'month', '']);
  assert.equal(X.dateText(serial(2000, 2, 29), 'day', false), '2000-02-29');
  assert.equal(X.dateText(serial(1999, 12, 31) + 0.75, 'day', false), '1999-12-31');
});

test('PAGE: the upload accepts .xlsx, loads the reader before the flow, lets the person pick a sheet, and sends that sheet as a CSV of what was read', () => {
  const flow = read('assets/app-builder-flow.js'), html = read('app/index.html');
  assert.match(flow, /accept: '\.csv,\.tsv,\.xlsx,/);
  const xi = html.indexOf('/assets/app-xlsx-read.js?v='), fi = html.indexOf('/assets/app-builder-flow.js?v=');
  assert.ok(xi > 0 && xi < fi, 'the workbook reader loads before the flow');
  assert.match(flow, /h\('select', \{ id: 'bf-sheet', onchange: e => pickSheet\(e\.target\.value\) \}/);
  assert.match(flow, /R\.read\(st\.text, \{ value: st\.value, state: st\.state, rows: st\.book \? st\.rows : undefined \}\)/);
  assert.match(flow, /const send = st\.book \? new File\(\[X\.csvOf\(st\.rows\)\]/);
  assert.match(flow, /data\.startUpload\(send, /);
  assert.match(flow, /Your workbook itself is not sent\./);
  assert.match(flow, /This page reads CSV and Excel \(\.xlsx\) files\./);
  // what the page refuses before reading: old Excel files and macro workbooks get the existing plain answer
  assert.match(W.ryagramUploads.checkFile({ name: 'old.xls', size: 10 }).problem, /Save it as \.xlsx/);
  assert.equal(W.ryagramUploads.checkFile({ name: 'shops.xlsx', size: 10 }).ok, true);
  assert.equal(W.ryagramUploads.checkFile({ name: 'shops - Counts.csv', size: 10 }).ext, 'csv');
});
