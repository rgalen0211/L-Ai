// Upload your own data (Ryan 12-18): an Excel workbook (.xlsx) is read here in the person's browser, with no library and nothing sent.
// An .xlsx is a zip of XML parts. This reads the zip (stored or deflated entries, CRC-32 checked, sizes capped), the workbook's list of sheets, the
// shared strings, the number formats (so a date cell becomes the date the person sees, not Excel's day count) and one sheet's cells, and gives back
// rows of text, the same shape app-csv-read.js reads a CSV into. The page then reads those rows exactly as it reads a CSV: one report, one set of refusals.
// What is sent, when the person opens the editor, is that sheet written out as a CSV (csvOf), so the worker reads the very table this page read.
// Inflating uses the browser's DecompressionStream (Chrome 103+, Safari 16.4+, Firefox 113+); an older browser hears "save it as CSV" instead.
(function () {
  const MAX_ENTRIES = 2000;
  const MAX_PART = 120 * 1024 * 1024;           // one XML part after inflating (a zip bomb stops here)
  const MAX_TOTAL = 200 * 1024 * 1024;          // everything this reader inflates for one workbook
  const MAX_CELLS = 3000000;
  const MAX_ROWS = 1048576;

  class BookError extends Error {}
  const fail = msg => { throw new BookError(msg); };
  const NOT_BOOK = 'This file is not an Excel workbook inside, whatever its name says. Open it in Excel, choose Save As, then Excel Workbook (.xlsx) or CSV, and choose that file here.';
  const LOCKED = 'This workbook is password-protected (or it is an older Excel file renamed .xlsx). In Excel, remove the password, save it as Excel Workbook (.xlsx) or CSV, and choose it again.';
  const TOO_BIG = 'This workbook is too big to read here. Save just the sheet you want as CSV and choose that file.';
  const OLD_BROWSER = 'This browser cannot open Excel files. Save the sheet as CSV and choose that file, or use a recent Chrome, Edge, Safari or Firefox.';

  let crcTable = null;
  function crc32(bytes) {
    if (!crcTable) {
      crcTable = new Uint32Array(256);
      for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcTable[n] = c >>> 0; }
    }
    let crc = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) crc = crcTable[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    return (crc ^ 0xffffffff) >>> 0;
  }

  async function inflateRaw(bytes, limit) {
    if (typeof DecompressionStream !== 'function') fail(OLD_BROWSER);
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
    const chunks = [];
    let total = 0;
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        total += value.length;
        if (total > limit) { try { await reader.cancel(); } catch (e) { /* already closed */ } fail(TOO_BIG); }
        chunks.push(value);
      }
    } catch (err) { if (err instanceof BookError) throw err; fail(NOT_BOOK); }
    const out = new Uint8Array(total);
    let at = 0;
    for (const c of chunks) { out.set(c, at); at += c.length; }
    return out;
  }

  // The zip's central directory: name -> { method, csize, usize, crc, offset, flags }.
  function entries(u8, lim) {
    if (u8.length >= 8 && u8[0] === 0xd0 && u8[1] === 0xcf && u8[2] === 0x11 && u8[3] === 0xe0) fail(LOCKED);
    if (u8.length < 22 || u8[0] !== 0x50 || u8[1] !== 0x4b) fail(NOT_BOOK);
    const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
    let end = -1;
    for (let i = u8.length - 22; i >= Math.max(0, u8.length - 22 - 65535); i--) { if (dv.getUint32(i, true) === 0x06054b50) { end = i; break; } }
    if (end < 0) fail(NOT_BOOK);
    const count = dv.getUint16(end + 10, true), size = dv.getUint32(end + 12, true), start = dv.getUint32(end + 16, true);
    if (count > (lim.entries || MAX_ENTRIES)) fail(TOO_BIG);
    if (start + size > end) fail(NOT_BOOK);
    const out = new Map();
    const dec = new TextDecoder('utf-8');
    let p = start;
    for (let k = 0; k < count; k++) {
      if (p + 46 > end || dv.getUint32(p, true) !== 0x02014b50) fail(NOT_BOOK);
      const flags = dv.getUint16(p + 8, true), method = dv.getUint16(p + 10, true), crc = dv.getUint32(p + 16, true);
      const csize = dv.getUint32(p + 20, true), usize = dv.getUint32(p + 24, true);
      const nlen = dv.getUint16(p + 28, true), xlen = dv.getUint16(p + 30, true), clen = dv.getUint16(p + 32, true), offset = dv.getUint32(p + 42, true);
      const name = dec.decode(u8.subarray(p + 46, p + 46 + nlen)).replace(/\\/g, '/').replace(/^\//, '');
      out.set(name.toLowerCase(), { name, flags, method, crc, csize, usize, offset });
      p += 46 + nlen + xlen + clen;
    }
    return { u8, dv, map: out, spent: 0, maxPart: lim.part || MAX_PART, maxTotal: lim.total || MAX_TOTAL };
  }

  async function part(z, name) {
    const e = z.map.get(String(name).toLowerCase());
    if (!e) return null;
    if (e.flags & 1) fail(LOCKED);
    const { dv, u8 } = z;
    if (e.offset + 30 > u8.length || dv.getUint32(e.offset, true) !== 0x04034b50) fail(NOT_BOOK);
    const from = e.offset + 30 + dv.getUint16(e.offset + 26, true) + dv.getUint16(e.offset + 28, true);
    if (from + e.csize > u8.length) fail(NOT_BOOK);
    const raw = u8.subarray(from, from + e.csize);
    const room = Math.min(z.maxPart, z.maxTotal - z.spent);
    let bytes;
    if (e.method === 0) { if (raw.length > room) fail(TOO_BIG); bytes = raw; }
    else if (e.method === 8) bytes = await inflateRaw(raw, room);
    else fail(NOT_BOOK);
    z.spent += bytes.length;
    if (bytes.length !== e.usize || crc32(bytes) !== e.crc) fail(NOT_BOOK);
    return new TextDecoder('utf-8').decode(bytes).replace(/<(\/?)[A-Za-z_][\w.-]*:(?=[A-Za-z_])/g, '<$1');   // <x:row> and <row> read the same
  }

  const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
  const unxml = s => String(s || '')
    .replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (m, k) => (k[0] === '#' ? String.fromCodePoint(Number(k[1].toLowerCase() === 'x' ? '0x' + k.slice(2) : k.slice(1))) : ENT[k.toLowerCase()]))
    .replace(/_x([0-9A-Fa-f]{4})_/g, (m, hx) => String.fromCharCode(parseInt(hx, 16)));
  const attrs = s => { const o = {}; String(s || '').replace(/([\w:.-]+)\s*=\s*("([^"]*)"|'([^']*)')/g, (m, k, q, a, b) => { o[k.replace(/^\w+:/, k.startsWith('r:') ? 'r:' : '')] = unxml(a !== undefined ? a : b); return ''; }); return o; };
  // The text of a string item: its <t> runs, leaving out phonetic guides (<rPh>).
  const textOf = xml => { let s = ''; String(xml || '').replace(/<rPh\b[\s\S]*?<\/rPh>/g, '').replace(/<t\b[^>]*>([\s\S]*?)<\/t>|<t\b[^>]*\/>/g, (m, t) => { s += unxml(t || ''); return ''; }); return s; };

  // Built-in date formats (ECMA-376 18.8.30; 18 to 21 and 45 to 47 are times, kept as numbers), and a custom format code that shows a year, a month or a day.
  const DATE_IDS = new Set([14, 15, 16, 17, 22, 27, 28, 29, 30, 31, 34, 35, 36, 50, 51, 52, 53, 54, 55, 56, 57, 58]);
  function dateKind(id, code) {
    let c = String(code || '');
    if (!c) return DATE_IDS.has(id) ? (id === 17 ? 'month' : 'day') : '';
    c = c.split(';')[0].replace(/"[^"]*"/g, '').replace(/\\./g, '').replace(/\[[^\]]*\]/g, '').toLowerCase();
    if (!/[yd]/.test(c) && !/m/.test(c)) return '';
    if (!/[yd]/.test(c)) return '';                               // h:mm, mm:ss: a time, kept as a number
    if (/y/.test(c) && !/d/.test(c) && !/m/.test(c)) return 'year';
    if (/y/.test(c) && /m/.test(c) && !/d/.test(c)) return 'month';
    return 'day';
  }
  const pad = n => String(n).padStart(2, '0');
  function dateText(serial, kind, d1904) {
    const ms = Math.round(((d1904 ? 1462 : 0) + Number(serial)) * 86400000) + Date.UTC(1899, 11, 30);
    const d = new Date(ms);
    if (!Number.isFinite(d.getTime())) return String(serial);
    const y = d.getUTCFullYear(), m = pad(d.getUTCMonth() + 1);
    return kind === 'year' ? String(y) : kind === 'month' ? `${y}-${m}` : `${y}-${m}-${pad(d.getUTCDate())}`;
  }
  const shortNum = v => { const n = Number(v); if (!Number.isFinite(n)) return String(v); const t = String(Number(n.toPrecision(15))); return t; };
  const colIndex = ref => { const m = /^([A-Z]{1,3})\d*$/i.exec(String(ref || '')); if (!m) return -1; let n = 0; for (const ch of m[1].toUpperCase()) n = n * 26 + (ch.charCodeAt(0) - 64); return n - 1; };

  // open(bytes) -> { sheets: [{ name, hidden }], first, rows(name) } ; rows are arrays of text, one per row of the sheet, gaps as ''.
  // lim: smaller caps, for the tests only ({ part, total, entries }); the page always uses the ones above.
  async function open(bytes, lim = {}) {
    const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    const z = entries(u8, lim || {});
    const wb = await part(z, 'xl/workbook.xml');
    if (wb === null) fail(NOT_BOOK);
    const relsXml = (await part(z, 'xl/_rels/workbook.xml.rels')) || '';
    const rels = new Map();
    relsXml.replace(/<Relationship\b([^>]*)\/?>/g, (m, a) => { const o = attrs(a); if (o.Id) rels.set(o.Id, o.Target || ''); return ''; });
    const d1904 = /<workbookPr\b[^>]*\bdate1904\s*=\s*["'](1|true)["']/i.test(wb);
    const sheets = [];
    wb.replace(/<sheet\b([^>]*)\/?>/g, (m, a) => {
      const o = attrs(a);
      let target = rels.get(o['r:id'] || o.id || '') || '';
      if (!/worksheets\//i.test(target)) return '';             // a chart sheet or a dialog sheet has no table
      target = target.startsWith('/') ? target.slice(1) : 'xl/' + target.replace(/^\.\//, '');
      sheets.push({ name: (o.name || `Sheet ${sheets.length + 1}`).slice(0, 100), hidden: /hidden/i.test(o.state || ''), target });
      return '';
    });
    if (!sheets.length) fail('This workbook has no sheets of cells. Save the table as CSV and choose that file.');
    let shared = null, formats = null;
    async function sharedStrings() {
      if (shared) return shared;
      const xml = (await part(z, 'xl/sharedStrings.xml')) || '';
      shared = [];
      xml.replace(/<si\b[^>]*>([\s\S]*?)<\/si>|<si\b[^>]*\/>/g, (m, body) => { shared.push(textOf(body || '')); return ''; });
      return shared;
    }
    async function styles() {
      if (formats) return formats;
      const xml = (await part(z, 'xl/styles.xml')) || '';
      const codes = new Map();
      xml.replace(/<numFmt\b([^>]*)\/?>/g, (m, a) => { const o = attrs(a); codes.set(Number(o.numFmtId), o.formatCode || ''); return ''; });
      const xfs = (/<cellXfs\b[^>]*>([\s\S]*?)<\/cellXfs>/.exec(xml) || [])[1] || '';
      formats = [];
      xfs.replace(/<xf\b([^>]*?)(\/>|>)/g, (m, a) => { const o = attrs(a); const id = Number(o.numFmtId || 0); const code = codes.get(id) || ''; formats.push({ date: dateKind(id, code), pct: /%/.test(code.replace(/"[^"]*"/g, '')) || id === 9 || id === 10 }); return ''; });
      return formats;
    }
    async function rows(name) {
      const sh = sheets.find(s => s.name === name) || sheets[0];
      const xml = await part(z, sh.target);
      if (xml === null) fail(NOT_BOOK);
      const ss = await sharedStrings(), fm = await styles();
      const data = (/<sheetData\b[^>]*>([\s\S]*?)<\/sheetData>/.exec(xml) || [])[1] || '';
      const out = [];
      let cells = 0, next = 0;
      const rowRe = /<row\b([^>]*?)(?:\/>|>([\s\S]*?)<\/row>)/g;
      let rm;
      while ((rm = rowRe.exec(data))) {
        const ra = attrs(rm[1]);
        const at = ra.r ? Number(ra.r) - 1 : next;
        if (!(at >= 0) || at >= MAX_ROWS) fail(TOO_BIG);
        next = at + 1;
        const row = [];
        let col = 0;
        const cellRe = /<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g;
        let cm;
        while ((cm = cellRe.exec(rm[2] || ''))) {
          if (++cells > MAX_CELLS) fail(TOO_BIG);
          const ca = attrs(cm[1]), body = cm[2] || '';
          const i = ca.r ? colIndex(ca.r) : col;
          col = (i >= 0 ? i : col) + 1;
          if (i < 0 || i > 16383) continue;
          const v = (/<v\b[^>]*>([\s\S]*?)<\/v>/.exec(body) || [])[1];
          let text = '';
          const t = ca.t || 'n';
          if (t === 's') text = ss[Number(v)] !== undefined ? ss[Number(v)] : '';
          else if (t === 'inlineStr') text = textOf((/<is\b[^>]*>([\s\S]*?)<\/is>/.exec(body) || [])[1] || '');
          else if (t === 'str' || t === 'e') text = unxml(v || '');
          else if (t === 'b') text = v === undefined ? '' : (String(v).trim() === '1' ? 'TRUE' : 'FALSE');
          else if (t === 'd') text = unxml(v || '').slice(0, 10);
          else if (v !== undefined && String(v).trim() !== '') {
            const f = fm[Number(ca.s || 0)] || {};
            text = f.date && Number.isFinite(Number(v)) ? dateText(v, f.date, d1904) : f.pct ? `${shortNum(Number(v) * 100)}%` : shortNum(unxml(v));
          }
          row[i] = text;
        }
        for (let k = 0; k < row.length; k++) if (row[k] === undefined) row[k] = '';
        out[at] = row;
      }
      for (let k = 0; k < out.length; k++) if (out[k] === undefined) out[k] = [];
      return out;
    }
    const shown = sheets.filter(s => !s.hidden);
    const list = (shown.length ? shown : sheets).map(({ name, hidden }) => ({ name, hidden }));
    return { sheets: list, first: list[0].name, rows };
  }

  // The rows as a CSV (comma, CRLF, quoted where needed), every row as wide as the widest, so the worker reads the table this page read.
  function csvOf(rows) {
    const live = (rows || []).filter(r => r.some(x => String(x == null ? '' : x).trim() !== ''));
    const width = live.reduce((w, r) => { let n = r.length; while (n > 0 && String(r[n - 1] == null ? '' : r[n - 1]).trim() === '') n--; return Math.max(w, n); }, 0);
    const q = v => { const s = String(v == null ? '' : v); return /[",;\t\r\n]/.test(s) || /^\s|\s$/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    return live.map(r => Array.from({ length: width }, (x, i) => q(r[i])).join(',')).join('\r\n') + (live.length ? '\r\n' : '');
  }

  window.ryagramXlsxRead = { open, csvOf, BookError, crc32, dateKind, dateText };
})();
