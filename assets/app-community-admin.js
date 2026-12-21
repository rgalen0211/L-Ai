// COMMUNITY REPORTS AND COPYRIGHT, the admin screens (BUILDER 12-21, Ryan's Community option 1). #/admin/community and #/admin/community/copyright, gated in
// assets/app-library.js like #/admin/ops (opsOn() and data.isAppAdmin()); the SERVER is the gate (require_admin in migrations 20261206000300 and 000600).
// This file only draws and calls: every decision is the server's, and every refusal is shown AS THE SERVER SAID IT (a held copyright case refuses both Keep
// and Take down on the reports screen; the restore refuses before business day 10; and so on). Nothing is decided here.
// EVERY SENTENCE AND STATE NAME BELOW IS A DRAFT, PENDING LEGAL REVIEW (listed for counsel in proposals/BUILDER-COUNSEL-PACKET-1207.md, "Admin community
// screens (12-21)"); each screen says so in a line at its top.
(function (root) {
  'use strict';

  const W = {
    draft: 'Draft, pending legal review: every sentence and state name on this screen.',
    reportsTitle: 'Community reports',
    reportsAbout: 'What people reported on Community. Keep shows the item again; Take down keeps it hidden. A decision closes every open report on that item.',
    copyrightTitle: 'Copyright notices',
    copyrightAbout: 'Items held because of a copyright notice. While a case is open, only this screen can show the item again or take it down.',
    toCopyright: 'Copyright notices',
    toReports: 'Community reports',
    loading: 'Loading\u2026',
    none: 'No reports here.',
    noCases: 'No copyright case is open.',
    noOwners: 'No copyright take-downs yet.',
    hiddenNow: 'Hidden now',
    shownNow: 'Shown now',
    keep: 'Keep (show it again)',
    takeDown: 'Take down',
    confirmTakeDown: title => `Take down \u201c${title}\u201d? It stays hidden from Community, and every open report on it is closed as taken down.`,
    confirmCaseTakeDown: title => `Take down \u201c${title}\u201d for good? This is final, and it counts against the person who shared it when we know who that is.`,
    decided: { keep: 'Kept: the item is shown again.', take_down: 'Taken down: the item stays hidden.' },
    holdTitle: 'Hold an item for a copyright notice',
    holdAbout: 'The item is hidden while the case is open. Give the day the notice came and whether it holds every item the law asks for.',
    hold: 'Hold it',
    held: 'Held: the item is hidden while the case is open.',
    dueTitle: 'Open cases',
    datesNote: 'Restore-from and restore-by are the EARLIEST possible days: weekends are skipped, but holidays are not counted yet.',
    record: 'Record',
    recorded: 'Recorded.',
    restore: 'Restore (show it again)',
    restored: 'Restored: the item is shown again.',
    takenDown: 'Taken down for good.',
    ownersTitle: 'Copyright take-downs per person who shared',
    ownerUnknown: 'Owner unknown',
    atThreshold: n => `At the limit (${n}): look at this account by hand.`,
    belowThreshold: n => `Below the limit (${n}).`,
    needItem: 'Choose recipe or media, and type the item\u2019s id.',
    needNotice: 'Give the day the notice came, and whether it holds every item the law asks for.',
    needDay: 'Give the day it happened.',
    refusedEmpty: 'That was refused, and the server gave no reason.'
  };
  const FILTERS = [['open', 'Open'], ['kept', 'Kept'], ['taken_down', 'Taken down'], ['all', 'All']];
  const KIND = { recipe: 'Recipe', media: 'Media' };
  const STATUS = { open: 'Open', kept: 'Kept', taken_down: 'Taken down' };
  const REASON = {
    copyright: 'Copyright', private_person: 'A private person without their OK', sexual_real_person: 'Sexual content of a real person',
    minor: 'A child', impersonation: 'Pretending to be someone', harassment: 'Harassment', other: 'Something else'
  };
  const CASE_STATE = {
    no_counter_notice: 'No counter-notice: the item stays hidden.',
    waiting: 'Counter-notice received: waiting for the restore-from day.',
    restore_now: 'Restore now: the restore-from day has come.',
    late: 'Late: past the restore-by day. Act today.',
    court_action: 'Court action reported: the item stays hidden.'
  };
  const RECORD = [['uploader_told', 'Person who shared it was told'], ['counter_notice', 'Counter-notice received'], ['court_action', 'Court action reported']];

  // Titles from community-source/community.json: recipes by listing.title, media (the examples) by item.title. A missing title shows the bare id.
  function titleIndex(json) {
    const out = { recipe: {}, media: {} };
    for (const r of (json && Array.isArray(json.recipes) ? json.recipes : [])) if (r && typeof r.id === 'string' && r.listing && typeof r.listing.title === 'string') out.recipe[r.id] = r.listing.title;
    for (const e of (json && Array.isArray(json.examples) ? json.examples : [])) if (e && typeof e.id === 'string' && e.item && typeof e.item.title === 'string') out.media[e.id] = e.item.title;
    return out;
  }
  const titleFor = (index, kind, id) => (index && index[kind] && Object.hasOwn(index[kind], id) ? index[kind][id] : id);

  // The server's own sentence, as it said it (the paste: "every refusal sentence is shown as is"); only an empty one gets a line of ours.
  const refusal = err => { const t = String((err && err.message) || '').trim(); return t || W.refusedEmpty; };
  const day = v => (v ? String(v).slice(0, 10) : '');
  const when = v => (v ? String(v).replace('T', ' ').slice(0, 16) : '');

  function create(opts) {
    const { h, data } = opts;
    const busy = opts.busy || (async (_b, _l, work) => work());
    const ask = opts.confirm || (text => root.confirm(text));
    const loadTitles = opts.titles || (() => root.fetch('/community-source/community.json', { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null)));
    let titles = null;
    const getTitles = async () => { if (titles) return titles; try { titles = titleIndex(await loadTitles()); } catch { titles = titleIndex(null); } return titles; };

    function messageLine() {
      const el = h('p', { class: 'form-note', role: 'status', 'data-key': 'message' });
      el.hidden = true;
      return el;
    }
    function errorBox() {
      const el = h('p', { class: 'form-note app-error', role: 'alert', 'data-key': 'refusal' });      // the app's own error line (errorLine in app-library.js)
      el.hidden = true;
      return el;
    }
    const say = (el, text) => { el.textContent = text; el.hidden = !text; };

    // ---------------------------------------------------------------------------------------- #/admin/community
    async function reportsView() {
      const error = errorBox(), msg = messageLine();
      const out = h('div', { 'data-key': 'reports' }, h('p', { class: 'form-note' }, W.loading));
      let status = 'open';
      const filters = h('p', { class: 'inline-row', 'data-key': 'filters' });
      function drawFilters() {
        filters.replaceChildren(...FILTERS.map(([v, label]) => h('button', {
          class: `button secondary small${v === status ? ' is-chosen' : ''}`, type: 'button', 'aria-pressed': String(v === status), 'data-key': `filter-${v}`,
          onclick: async () => { status = v; drawFilters(); await load(); }
        }, label)));
      }
      async function load() {
        let rows, t;
        try { [rows, t] = await Promise.all([data.adminCommunityReports(status, 200), getTitles()]); } catch (err) { out.replaceChildren(); say(error, refusal(err)); return; }
        const items = new Map();                                     // one entry per item (kind + id); its reports below it
        for (const r of rows || []) {
          const key = `${r.item_kind}:${r.item_id}`;
          if (!items.has(key)) items.set(key, { kind: r.item_kind, id: r.item_id, hidden: false, reports: [] });
          const it = items.get(key);
          it.hidden = it.hidden || r.hidden === true;
          it.reports.push(r);
        }
        if (!items.size) { out.replaceChildren(h('p', { class: 'form-note', 'data-key': 'empty' }, W.none)); return; }
        out.replaceChildren(h('ul', { class: 'ops-list community-reports' }, [...items.values()].map(it => {
          const title = titleFor(t, it.kind, it.id);
          const decide = (decision, label, cls, key) => h('button', {
            class: `button ${cls} small`, type: 'button', 'data-key': `${key}-${it.kind}-${it.id}`,
            onclick: async event => {
              if (decision === 'take_down' && !ask(W.confirmTakeDown(title))) return;
              say(error, ''); say(msg, '');
              await busy(event.currentTarget, '\u2026', async () => {
                try { await data.adminCommunityDecide(it.kind, it.id, decision); say(msg, W.decided[decision]); } catch (err) { say(error, refusal(err)); }
                await load();                                       // redrawn after every call, refused or not
              });
            }
          }, label);
          return h('li', { 'data-key': `item-${it.kind}-${it.id}` },
            h('strong', { 'data-key': 'title' }, title), h('span', { class: 'meta' }, ` ${KIND[it.kind] || it.kind} \u00b7 ${it.id} \u00b7 `),
            h('span', { class: it.hidden ? 'badge warn' : 'badge', 'data-key': 'hidden' }, it.hidden ? W.hiddenNow : W.shownNow),
            h('ul', { class: 'community-report-rows' }, it.reports.map(r => h('li', { 'data-key': `report-${r.id}` },
              h('span', {}, `${REASON[r.reason] || r.reason} \u00b7 ${STATUS[r.status] || r.status} \u00b7 ${when(r.at)}`),
              r.note ? h('span', { class: 'meta' }, ` \u00b7 \u201c${r.note}\u201d`) : ''))),
            h('div', { class: 'inline-row' }, decide('keep', W.keep, 'secondary', 'keep'), ' ', decide('take_down', W.takeDown, 'primary', 'take_down')));
        })));
      }
      drawFilters();
      await load();
      return [h('a', { href: '#/admin', class: 'back' }, '\u2190 Admin'), h('h1', { tabindex: '-1' }, W.reportsTitle),
        h('p', { class: 'draft-line', 'data-key': 'draft' }, W.draft), h('p', { class: 'form-note' }, W.reportsAbout),
        h('p', {}, h('a', { href: '#/admin/community/copyright' }, W.toCopyright)), filters, msg, error, out];
    }

    // ---------------------------------------------------------------------------------------- #/admin/community/copyright
    async function copyrightView() {
      const error = errorBox(), msg = messageLine();
      const due = h('div', { 'data-key': 'due' }, h('p', { class: 'form-note' }, W.loading));
      const owners = h('div', { 'data-key': 'owners' });
      const field = (label, input) => [h('label', { for: input.getAttribute('id') }, label), input];      // label then input, as the app's other forms
      const f = {
        kind: h('select', { id: 'ca-hold-kind', 'data-key': 'hold-kind' }, h('option', { value: '' }, 'Choose'), h('option', { value: 'recipe' }, KIND.recipe), h('option', { value: 'media' }, KIND.media)),
        id: h('input', { type: 'text', id: 'ca-hold-id', maxlength: '64', autocomplete: 'off', 'data-key': 'hold-id' }),
        notice: h('input', { type: 'date', id: 'ca-hold-notice', 'data-key': 'hold-notice' }),
        complete: h('select', { id: 'ca-hold-complete', 'data-key': 'hold-complete' }, h('option', { value: '' }, 'Choose'), h('option', { value: 'yes' }, 'Yes: it holds every item the law asks for'), h('option', { value: 'no' }, 'No: something is missing')),
        report: h('input', { type: 'text', id: 'ca-hold-report', inputmode: 'numeric', maxlength: '12', autocomplete: 'off', 'data-key': 'hold-report' }),
        owner: h('input', { type: 'text', id: 'ca-hold-owner', maxlength: '36', autocomplete: 'off', 'data-key': 'hold-owner' }),
        why: h('input', { type: 'text', id: 'ca-hold-why', maxlength: '500', autocomplete: 'off', 'data-key': 'hold-why' })
      };
      const holdBtn = h('button', { class: 'button primary small', type: 'button', 'data-key': 'hold' }, W.hold);
      holdBtn.onclick = async () => {
        say(error, ''); say(msg, '');
        const kind = f.kind.value, id = f.id.value.trim();
        if (!kind || !id) { say(error, W.needItem); return; }
        if (!f.notice.value || !f.complete.value) { say(error, W.needNotice); return; }
        const reportId = f.report.value.trim() ? Number(f.report.value.trim()) : null;
        await busy(holdBtn, '\u2026', async () => {
          try {
            await data.adminCopyrightHold({ kind, id, noticeOn: f.notice.value, complete: f.complete.value === 'yes', reportId, ownerId: f.owner.value.trim() || null, why: f.why.value.trim() || null });
            say(msg, W.held);
            for (const k of ['id', 'notice', 'report', 'owner', 'why']) f[k].value = '';
          } catch (err) { say(error, refusal(err)); }
          await load();
        });
      };
      async function act(button, work, done) {
        say(error, ''); say(msg, '');
        await busy(button, '\u2026', async () => {
          try { await work(); say(msg, done); } catch (err) { say(error, refusal(err)); }
          await load();
        });
      }
      async function load() {
        let cases, counts, t;
        try { [cases, counts, t] = await Promise.all([data.adminCopyrightDue(), data.adminCopyrightOwners(), getTitles()]); } catch (err) { due.replaceChildren(); owners.replaceChildren(); say(error, refusal(err)); return; }
        due.replaceChildren(...(cases && cases.length ? [h('p', { class: 'form-note', 'data-key': 'dates-note' }, W.datesNote), h('ul', { class: 'ops-list copyright-cases' }, cases.map(c => {
          const title = titleFor(t, c.item_kind, c.item_id);
          const what = h('select', { 'data-key': `record-what-${c.case}`, 'aria-label': `What happened, case ${c.case}` }, RECORD.map(([v, label]) => h('option', { value: v }, label)));
          const on = h('input', { type: 'date', 'data-key': `record-on-${c.case}`, 'aria-label': `The day it happened, case ${c.case}` });
          const recordBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': `record-${c.case}` }, W.record);
          recordBtn.onclick = () => (on.value ? act(recordBtn, () => data.adminCopyrightRecord(c.case, what.value, on.value, null), W.recorded) : say(error, W.needDay));
          const restoreBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': `restore-${c.case}` }, W.restore);
          restoreBtn.onclick = () => act(restoreBtn, () => data.adminCopyrightRestore(c.case, null), W.restored);
          const downBtn = h('button', { class: 'button primary small', type: 'button', 'data-key': `take-down-${c.case}` }, W.takeDown);
          downBtn.onclick = () => (ask(W.confirmCaseTakeDown(title)) ? act(downBtn, () => data.adminCopyrightTakeDown(c.case, null), W.takenDown) : undefined);
          return h('li', { 'data-key': `case-${c.case}` },
            h('strong', {}, title), h('span', { class: 'meta' }, ` ${KIND[c.item_kind] || c.item_kind} \u00b7 ${c.item_id} \u00b7 case ${c.case}`),
            h('p', { class: c.state === 'late' ? 'form-error' : 'form-note', 'data-key': `state-${c.case}` }, CASE_STATE[c.state] || c.state),
            h('p', { class: 'form-note' }, [`Notice came ${day(c.notice_on)} (${c.notice_complete ? 'complete' : 'not complete'})`,
              c.uploader_told_on ? `told ${day(c.uploader_told_on)}` : 'not told yet',
              c.counter_notice_on ? `counter-notice ${day(c.counter_notice_on)}` : 'no counter-notice'].join(' \u00b7 ')),
            c.restore_from ? h('p', { class: 'form-note', 'data-key': `dates-${c.case}` }, `Restore from ${day(c.restore_from)}, restore by ${day(c.restore_by)} (earliest possible)`) : '',
            what, h('div', { class: 'inline-row' }, on, recordBtn),
            h('div', { class: 'inline-row' }, restoreBtn, ' ', downBtn));
        }))] : [h('p', { class: 'form-note', 'data-key': 'no-cases' }, W.noCases)]));
        owners.replaceChildren(h('h2', {}, W.ownersTitle), counts && counts.length ? h('ul', { class: 'ops-list copyright-owners' }, counts.map(o => h('li', { 'data-key': `owner-${o.owner_id || 'unknown'}` },
          h('strong', {}, o.owner_id || W.ownerUnknown), h('span', { class: 'meta' }, ` ${o.taken_down} taken down (${o.from_complete_notices} from complete notices) \u00b7 `),
          h('span', { class: o.at_threshold ? 'badge warn' : 'badge' }, o.at_threshold ? W.atThreshold(o.threshold) : W.belowThreshold(o.threshold))))) : h('p', { class: 'form-note' }, W.noOwners));
      }
      await load();
      return [h('a', { href: '#/admin/community', class: 'back' }, '\u2190 ' + W.toReports), h('h1', { tabindex: '-1' }, W.copyrightTitle),
        h('p', { class: 'draft-line', 'data-key': 'draft' }, W.draft), h('p', { class: 'form-note' }, W.copyrightAbout), msg, error,
        h('h2', {}, W.holdTitle), h('p', { class: 'form-note' }, W.holdAbout),
        h('div', { class: 'copyright-hold template-fields', 'data-key': 'hold-form' }, field('Recipe or media', f.kind), field('Item id', f.id), field('The day the notice came', f.notice),
          field('Does the notice hold every item the law asks for?', f.complete), field('Report number (optional)', f.report), field('Account id of the person who shared it (optional)', f.owner),
          field('Why (optional, for the record)', f.why), holdBtn),
        h('h2', {}, W.dueTitle), due, owners];
    }

    return { reportsView, copyrightView };
  }

  root.ryagramCommunityAdmin = Object.freeze({ create, titleIndex, titleFor, refusal, WORDS: W, REASON, STATUS, KIND, CASE_STATE, RECORD, FILTERS });
})(typeof window !== 'undefined' ? window : globalThis);
