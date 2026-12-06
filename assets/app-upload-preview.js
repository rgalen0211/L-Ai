// The PREVIEW of a person's own data (Ryan 12-06 13:00, mockup 6 of proposals/GAMES-DESCRIBE-YOUR-FILM-1206.md): under the column choices on the
// "Your own data" card, the first rows of the file AS THE FILM WILL READ THEM (the place, the period and each chosen value column by its name),
// redrawn whenever the person changes a choice. The rows come from the worker's report (report.preview: the first rows of the table the person
// confirms, each a list of strings; asked of WORKER 13:30). No report.preview: no table, so older reports look exactly as before.
// Everything here is the person's own text: it goes in as text nodes only, never as markup, and only on their own upload card.
(function () {
  'use strict';
  const MAX_ROWS = 5, MAX_CELL = 60;
  const cell = v => String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, MAX_CELL);
  const okIndex = (i, width) => Number.isInteger(i) && i >= 0 && i < width;

  // { head: [...], body: [[...]], unmatched } or null when there is nothing honest to show (no preview rows, or the place or period not chosen).
  function rows(report, mapping) {
    if (!report || !mapping || !Array.isArray(report.preview) || !Array.isArray(report.columns)) return null;
    const width = report.columns.length;
    if (!okIndex(mapping.place_index, width) || !okIndex(mapping.period_index, width)) return null;
    const values = (Array.isArray(mapping.value_indexes) ? mapping.value_indexes : []).filter(i => okIndex(i, width)).slice(0, 8);
    const name = i => cell((mapping.measure_names && mapping.measure_names[String(i)]) || (report.columns[i] && report.columns[i].header) || `Value ${i + 1}`);
    const head = ['Place', mapping.cadence === 'monthly' ? 'Month' : 'Year', ...values.map(name)];
    const body = report.preview.filter(Array.isArray).slice(0, MAX_ROWS).map(r => [r[mapping.place_index], r[mapping.period_index], ...values.map(i => r[i])].map(cell));
    if (!body.length) return null;
    const n = report.unmatched && Number.isInteger(report.unmatched.count) && report.unmatched.count > 0 ? report.unmatched.count : 0;
    return { head, body, unmatched: n };
  }

  const unmatchedLine = (n, geography) => `${n.toLocaleString('en-US')} place name${n === 1 ? '' : 's'} did not match ${geography === 'us_counties' ? 'a county' : 'a state'} and ${n === 1 ? 'is' : 'are'} left out.`;

  // box({ h, report, mapping }) -> { el, redraw } or null when the report has no preview rows at all.
  function box({ h, report, mapping }) {
    if (!report || !Array.isArray(report.preview) || !report.preview.length) return null;
    const holder = h('div', { class: 'upload-preview-table' });
    function redraw() {
      const r = rows(report, mapping);
      if (!r) { holder.replaceChildren(h('p', { class: 'form-note' }, 'Choose the place and the period columns to see the preview.')); return; }
      const kids = [h('table', { class: 'upload-preview' }, h('thead', {}, h('tr', {}, r.head.map(t => h('th', { scope: 'col' }, t)))),
        h('tbody', {}, r.body.map(row => h('tr', {}, row.map(v => h('td', {}, v))))))];
      if (r.unmatched) kids.push(h('p', { class: 'form-note upload-preview-unmatched' }, unmatchedLine(r.unmatched, mapping.geography)));
      holder.replaceChildren(...kids);
    }
    redraw();
    const el = h('section', { class: 'upload-preview-box', 'aria-label': 'Preview' }, h('h4', {}, 'Preview ', h('span', { class: 'form-note' }, 'the first rows, as the film will read them')), holder);
    return { el, redraw };
  }

  window.ryagramUploadPreview = { rows, box, unmatchedLine, MAX_ROWS };
})();
