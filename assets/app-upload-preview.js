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

  // POPULATION FOR RATES (Ryan 13:00 item 4, mockup 6; WORKER's interface 13:34): two optional mapping keys, population_index (a column used for nothing else) and per
  // (100000, 1000 or 1; absent = 100000). No population_index = the count, exactly as today. The film's value becomes value / population x per, labelled
  // '<name> per 100,000 people'; a row with an empty, unreadable, zero or negative population is left out (WORKER counts it in the film's notes).
  const PERS = [[100000, 'per 100,000 people'], [1000, 'per 1,000 people'], [1, 'per person']];
  const perWords = per => (PERS.find(p => p[0] === per) || PERS[0])[1];
  const rateOn = mapping => !!mapping && mapping.population_index != null;
  const perOf = mapping => (PERS.some(p => p[0] === mapping.per) ? mapping.per : 100000);
  const num = v => { const t = String(v == null ? '' : v).replace(/,/g, '').trim(); return /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : NaN; };
  function rateCell(value, population, per) {
    const p = num(population);
    if (!(p > 0)) return 'left out: no usable population';
    const v = num(value);
    if (Number.isNaN(v)) return cell(value);
    return (v / p * per).toLocaleString('en-US', { maximumFractionDigits: per === 1 ? 4 : 1 });
  }
  // '' when fine; the same rules as WORKER's mapping check.
  function rateProblem(mapping, report) {
    if (!rateOn(mapping)) return '';
    const width = Array.isArray(report && report.columns) ? report.columns.length : 0;
    const i = mapping.population_index;
    const used = [mapping.place_index, mapping.period_index, mapping.state_index, ...(Array.isArray(mapping.value_indexes) ? mapping.value_indexes : [])];
    if (okIndex(i, width) && Array.isArray(mapping.value_indexes) && mapping.value_indexes.includes(i)) return 'Population is also ticked as a value. Untick it under Columns of values.';
    if (!okIndex(i, width) || used.includes(i)) return 'Population needs its own choice, not the place, the period or the state.';
    if (!PERS.some(p => p[0] === mapping.per)) return 'Choose how to show the rate.';
    return '';
  }
  // The mapping as sent, plus the two rate keys when a population column is chosen (only from this file, so only behind describeFilm).
  function withRate(cleaned, mapping) {
    if (!rateOn(mapping)) return cleaned;
    return { ...cleaned, population_index: mapping.population_index, per: perOf(mapping) };
  }

  // { head: [...], body: [[...]], unmatched } or null when there is nothing honest to show (no preview rows, or the place or period not chosen).
  function rows(report, mapping) {
    if (!report || !mapping || !Array.isArray(report.preview) || !Array.isArray(report.columns)) return null;
    const width = report.columns.length;
    if (!okIndex(mapping.place_index, width) || !okIndex(mapping.period_index, width)) return null;
    const values = (Array.isArray(mapping.value_indexes) ? mapping.value_indexes : []).filter(i => okIndex(i, width)).slice(0, 8);
    const name = i => cell((mapping.measure_names && mapping.measure_names[String(i)]) || (report.columns[i] && report.columns[i].header) || `Value ${i + 1}`);
    const rate = rateOn(mapping) && okIndex(mapping.population_index, width) ? perOf(mapping) : 0;
    const head = ['Place', mapping.cadence === 'monthly' ? 'Month' : 'Year', ...values.map(i => (rate ? `${name(i)} ${perWords(rate)}` : name(i)))];
    const body = report.preview.filter(Array.isArray).slice(0, MAX_ROWS).map(r => [cell(r[mapping.place_index]), cell(r[mapping.period_index]),
      ...values.map(i => (rate ? rateCell(r[i], r[mapping.population_index], rate) : cell(r[i])))]);
    if (!body.length) return null;
    const n = report.unmatched && Number.isInteger(report.unmatched.count) && report.unmatched.count > 0 ? report.unmatched.count : 0;
    return { head, body, unmatched: n };
  }

  const unmatchedLine = (n, geography) => `${n.toLocaleString('en-US')} place name${n === 1 ? '' : 's'} did not match ${geography === 'us_counties' ? 'a county' : 'a state'} and ${n === 1 ? 'is' : 'are'} left out.`;

  // The population choice: built once (so a redraw never pulls the list out from under the person); columns already used for something else are greyed on redraw.
  function rateChooser({ h, report, mapping }) {
    const cols = Array.isArray(report.columns) ? report.columns : [];
    const label = c => cell((c && c.header) || `Column ${c.index + 1}`);
    const pop = h('select', { 'aria-label': 'Population, for rates (optional)', onchange: () => {
      if (pop.value === '') { delete mapping.population_index; delete mapping.per; } else { mapping.population_index = Number(pop.value); mapping.per = perOf(mapping); }
      showPer();
    } }, h('option', { value: '' }, 'None: show the count'), cols.map(c => h('option', { value: String(c.index), selected: mapping.population_index === c.index }, label(c))));
    const perSel = h('select', { 'aria-label': 'Show as', onchange: () => { mapping.per = Number(perSel.value); } },
      PERS.map(([v, words]) => h('option', { value: String(v), selected: perOf(mapping) === v }, words)));
    const perField = h('label', { class: 'field upload-rate-per' }, h('span', {}, 'Show as'), perSel);
    function showPer() { perField.hidden = !rateOn(mapping); }
    function grey() {
      const used = new Set([mapping.place_index, mapping.period_index, mapping.state_index]);   // a ticked value column stays choosable: rateProblem says to untick it
      for (const o of pop.options || []) if (o.value !== '') o.disabled = used.has(Number(o.value)) && Number(o.value) !== mapping.population_index;
    }
    showPer();
    grey();
    const el = h('fieldset', { class: 'choices upload-rate' }, h('legend', {}, 'Population, for rates (optional)'),
      h('label', { class: 'field' }, h('span', {}, 'Population column'), pop), perField);
    return { el, grey };
  }

  // box({ h, report, mapping }) -> { el, redraw } or null when the report has no preview rows at all.
  function box({ h, report, mapping }) {
    if (!report || !Array.isArray(report.preview) || !report.preview.length) return null;
    const chooser = rateChooser({ h, report, mapping });
    const holder = h('div', { class: 'upload-preview-table' });
    function redraw() {
      chooser.grey();
      const r = rows(report, mapping);
      if (!r) { holder.replaceChildren(h('p', { class: 'form-note' }, 'Choose the place and the period columns to see the preview.')); return; }
      const kids = [h('table', { class: 'upload-preview' }, h('thead', {}, h('tr', {}, r.head.map(t => h('th', { scope: 'col' }, t)))),
        h('tbody', {}, r.body.map(row => h('tr', {}, row.map(v => h('td', {}, v))))))];
      if (r.unmatched) kids.push(h('p', { class: 'form-note upload-preview-unmatched' }, unmatchedLine(r.unmatched, mapping.geography)));
      holder.replaceChildren(...kids);
    }
    redraw();
    const el = h('div', { class: 'upload-preview-wrap' }, chooser.el,
      h('section', { class: 'upload-preview-box', 'aria-label': 'Preview' }, h('h4', {}, 'Preview ', h('span', { class: 'form-note' }, 'the first rows, as the film will read them')), holder));
    return { el, redraw };
  }

  window.ryagramUploadPreview = { rows, box, unmatchedLine, MAX_ROWS, PERS, rateCell, rateProblem, withRate };
})();
