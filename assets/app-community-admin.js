// COMMUNITY REPORTS AND COPYRIGHT, the admin screens (BUILDER 12-21, Ryan's Community option 1). #/admin/community and #/admin/community/copyright, gated in
// assets/app-library.js like #/admin/ops (opsOn() and data.isAppAdmin()); the SERVER is the gate (require_admin in migrations 20261206000300 and 000600).
// This file only draws and calls: every decision is the server's, and every refusal is shown AS THE SERVER SAID IT (a held copyright case refuses both Keep
// and Take down on the reports screen; the restore refuses before business day 10; and so on). Nothing is decided here.
// EVERY SENTENCE AND STATE NAME BELOW IS A DRAFT, PENDING LEGAL REVIEW (listed for counsel in proposals/BUILDER-COUNSEL-PACKET-1207.md, "Admin community
// screens (12-21)" and "Community v1 (12-21)"); each screen says so in a line at its top.
// #/admin/community/posts (BUILDER 12-21, Community version 1; migration 20261221000100, NOT APPLIED): people's posts, waiting ones first, with Approve, Hide
// (with a reason) and Show; the seed of Ryagram's own posts; a Ryagram video by its YouTube link; the posting switch; blocked names. The post's owner goes to
// the copyright hold form from its row.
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
    refusedEmpty: 'That was refused, and the server gave no reason.',
    // Community version 1: the Posts tab (BUILDER 12-21)
    toPosts: 'Posts',
    postsTitle: 'Community posts',
    postsAbout: 'What people posted to Community. Posts waiting for review come first: Approve shows one, Hide takes it off Community with a reason, Show puts a hidden one back.',
    noPosts: 'No posts here.',
    waitingFirst: n => `${n} waiting for review.`,
    approve: 'Approve',
    confirmApprove: title => `Approve \u201c${title}\u201d? It shows on Community at once, to everyone.`,
    hide: 'Hide',
    hideWhy: 'Why it is hidden (shown to no one but admins)',
    needWhy: 'Say why it is hidden first.',
    show: 'Show',
    approved: 'Approved: the post is on Community.',
    hiddenDone: 'Hidden: the post is off Community.',
    shownDone: 'Shown: the post is on Community again.',
    toHold: 'Copyright notice\u2026',
    holdFilled: 'The post and the account that posted it are filled in below.',
    switchTitle: 'Posting',
    switchOpen: 'Posting is OPEN: people with a profile can post.',
    switchClosed: 'Posting is CLOSED: only Ryagram posts.',
    switchUnknown: 'The posting switch could not be read.',
    openPosting: 'Open posting',
    closePosting: 'Close posting',
    confirmOpen: 'Open posting to everyone with a profile? Open it only after Ryagram\u2019s DMCA agent is registered with the U.S. Copyright Office: without it, Ryagram has no safe harbor for what people post.',
    opened: 'Posting is open.',
    closed: 'Posting is closed.',
    seedTitle: 'Ryagram\u2019s own posts',
    seedAbout: 'Adds Ryagram\u2019s recipes and videos from the site\u2019s seed file. Running it again skips what is already there.',
    seed: 'Add Ryagram\u2019s posts',
    seedMissing: 'The seed file could not be read.',
    seeded: r => `Added ${r.added}, skipped ${r.skipped} already there, ${r.waiting_review} waiting for review.`,
    videoTitle: 'Add a Ryagram video',
    videoAbout: 'One of Ryagram\u2019s own videos on YouTube (a Short or a full video). It is posted as Ryagram, with its credit.',
    videoLink: 'YouTube link',
    videoName: 'Title',
    videoSummary: 'Summary (optional)',
    videoCredit: 'Credit (who made it, and the data it uses)',
    videoAdd: 'Add the video',
    noPicture: 'Its picture could not be stored, so it shows without one. Press Add the video again to retry.',
    badLink: 'That is not a YouTube video link. Paste the link from the video\u2019s Share button.',
    blockedTitle: 'Blocked names',
    blockedAbout: 'A post that uses a blocked name is refused. Names match whole words, whatever the case or punctuation.',
    blockedName: 'Name',
    blockedAdd: 'Block it',
    blockedRemove: 'Unblock it',
    needName: 'Type the name first.',
    blockedCount: n => `Done. ${n} ${n === 1 ? 'name is' : 'names are'} blocked.`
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
  const POST_FILTERS = [['all', 'All'], ['waiting_review', 'Waiting'], ['public', 'Public'], ['hidden_by_admin', 'Hidden by admin'], ['withdrawn', 'Taken down by owner']];
  const POST_STATUS = { public: 'Public', waiting_review: 'Waiting for review', hidden_by_admin: 'Hidden by admin', withdrawn: 'Taken down by its owner' };
  const POST_KIND = { film: 'Film', recipe: 'Recipe', video: 'Ryagram video' };
  const RULE = { review_quote: 'a quoted title', review_mark: 'a trademark or copyright sign', review_word: 'a word shows and films use', review_names: 'capitalised names' };
  const RECORD = [['uploader_told', 'Person who shared it was told'], ['counter_notice', 'Counter-notice received'], ['court_action', 'Court action reported']];

  // Titles from community-source/community.json: recipes by listing.title, media (the examples) by item.title. A missing title shows the bare id.
  function titleIndex(json) {
    const out = { recipe: {}, media: {} };
    for (const r of (json && Array.isArray(json.recipes) ? json.recipes : [])) if (r && typeof r.id === 'string' && r.listing && typeof r.listing.title === 'string') out.recipe[r.id] = r.listing.title;
    for (const e of (json && Array.isArray(json.examples) ? json.examples : [])) if (e && typeof e.id === 'string' && e.item && typeof e.item.title === 'string') out.media[e.id] = e.item.title;
    return out;
  }
  const titleFor = (index, kind, id) => (index && index[kind] && Object.hasOwn(index[kind], id) ? index[kind][id] : id);

  // A YouTube link (watch, youtu.be, shorts, embed, live) or a bare id -> the 11-character video id, or null. Only youtube.com and youtu.be hosts.
  function youtubeId(text) {
    const t = String(text || '').trim();
    if (/^[A-Za-z0-9_-]{11}$/.test(t)) return t;
    let u;
    try { u = new URL(/^https?:\/\//i.test(t) ? t : `https://${t}`); } catch { return null; }
    const host = u.hostname.toLowerCase().replace(/^(www\.|m\.|music\.)/, '');
    let id = null;
    if (host === 'youtu.be') id = u.pathname.split('/')[1] || null;
    else if (host === 'youtube.com' || host === 'youtube-nocookie.com') {
      const parts = u.pathname.split('/').filter(Boolean);
      if (parts[0] === 'watch') id = u.searchParams.get('v');
      else if (['shorts', 'embed', 'live', 'v'].includes(parts[0])) id = parts[1] || null;
    }
    return id && /^[A-Za-z0-9_-]{11}$/.test(id) ? id : null;
  }
  // Waiting for review first, then newest first (the server lists newest first).
  const waitingFirst = rows => [...(rows || [])].sort((a, b) => (a.status === 'waiting_review' ? 0 : 1) - (b.status === 'waiting_review' ? 0 : 1) || String(b.at).localeCompare(String(a.at)));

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
    const loadSeed = opts.seed || (() => root.fetch('/community-source/community-seed-1221.json', { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null)));
    const go = opts.go || (hash => { root.location.hash = hash; });
    let holdPrefill = null;                                        // set by a post's "Copyright notice" button; read once by the copyright screen
    const tabs = here => h('p', { class: 'inline-row', 'data-key': 'tabs' }, ...[['#/admin/community', W.toReports], ['#/admin/community/posts', W.toPosts], ['#/admin/community/copyright', W.toCopyright]]
      .map(([href, label]) => (href === here ? h('strong', { 'aria-current': 'page' }, label) : h('a', { href }, label))).flatMap((el, i) => (i ? [' \u00b7 ', el] : [el])));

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
        tabs('#/admin/community'), filters, msg, error, out];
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
      const filled = holdPrefill;
      holdPrefill = null;
      if (filled) { f.kind.value = filled.kind; f.id.value = filled.id; f.owner.value = filled.owner || ''; }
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
      if (filled) say(msg, W.holdFilled);
      return [h('a', { href: '#/admin/community', class: 'back' }, '\u2190 ' + W.toReports), h('h1', { tabindex: '-1' }, W.copyrightTitle),
        h('p', { class: 'draft-line', 'data-key': 'draft' }, W.draft), tabs('#/admin/community/copyright'), h('p', { class: 'form-note' }, W.copyrightAbout), msg, error,
        h('h2', {}, W.holdTitle), h('p', { class: 'form-note' }, W.holdAbout),
        h('div', { class: 'copyright-hold template-fields', 'data-key': 'hold-form' }, field('Recipe or media', f.kind), field('Item id', f.id), field('The day the notice came', f.notice),
          field('Does the notice hold every item the law asks for?', f.complete), field('Report number (optional)', f.report), field('Account id of the person who shared it (optional)', f.owner),
          field('Why (optional, for the record)', f.why), holdBtn),
        h('h2', {}, W.dueTitle), due, owners];
    }

    // ---------------------------------------------------------------------------------------- #/admin/community/posts (Community version 1)
    async function postsView() {
      const error = errorBox(), msg = messageLine();
      // the video form's own two lines, under its button: the screen's top lines are out of sight from down there
      const videoMsg = messageLine(), videoError = errorBox();
      videoMsg.setAttribute('data-key', 'video-result');
      videoError.setAttribute('data-key', 'video-refusal');
      const out = h('div', { 'data-key': 'posts' }, h('p', { class: 'form-note' }, W.loading));
      const counts = h('p', { class: 'form-note', 'data-key': 'waiting-count' });
      let status = 'all';
      const filters = h('p', { class: 'inline-row', 'data-key': 'post-filters' });
      function drawFilters() {
        filters.replaceChildren(...POST_FILTERS.map(([v, label]) => h('button', {
          class: `button secondary small${v === status ? ' is-chosen' : ''}`, type: 'button', 'aria-pressed': String(v === status), 'data-key': `post-filter-${v}`,
          onclick: async () => { status = v; drawFilters(); await load(); }
        }, label)));
      }
      // One call, its sentence or the server's refusal, then everything is read again (refused or not).
      const clearLines = () => { for (const el of [error, msg, videoError, videoMsg]) say(el, ''); };
      async function act(button, work, done, ok = msg, no = error) {
        clearLines();
        await busy(button, '\u2026', async () => {
          let r;
          try { r = await work(); say(ok, typeof done === 'function' ? done(r) : done); } catch (err) { say(no, refusal(err)); }
          await Promise.all([load(), readSwitch()]);
        });
      }
      async function load() {
        let rows;
        try { rows = await data.adminCommunityPosts(status, 200); } catch (err) { out.replaceChildren(); counts.textContent = ''; say(error, refusal(err)); return; }
        const list = waitingFirst(rows);
        const n = list.filter(p => p.status === 'waiting_review').length;
        counts.textContent = n ? W.waitingFirst(n) : '';
        if (!list.length) { out.replaceChildren(h('p', { class: 'form-note', 'data-key': 'no-posts' }, W.noPosts)); return; }
        out.replaceChildren(h('ul', { class: 'ops-list community-posts' }, list.map(p => {
          const title = p.title || p.id;
          const why = h('input', { type: 'text', maxlength: '500', autocomplete: 'off', 'data-key': `hide-why-${p.id}`, 'aria-label': `${W.hideWhy}: ${title}`, placeholder: W.hideWhy });
          const buttons = [];
          if (p.status === 'waiting_review') {
            const b = h('button', { class: 'button primary small', type: 'button', 'data-key': `approve-${p.id}` }, W.approve);
            b.onclick = () => (ask(W.confirmApprove(title)) ? act(b, () => data.adminCommunityPostSet(p.id, 'public', null), W.approved) : undefined);
            buttons.push(b);
          }
          if (p.status === 'hidden_by_admin') {
            const b = h('button', { class: 'button primary small', type: 'button', 'data-key': `show-${p.id}` }, W.show);
            b.onclick = () => act(b, () => data.adminCommunityPostSet(p.id, 'public', null), W.shownDone);
            buttons.push(b);
          }
          if (p.status === 'waiting_review' || p.status === 'public') {
            const b = h('button', { class: 'button secondary small', type: 'button', 'data-key': `hide-${p.id}` }, W.hide);
            b.onclick = () => (why.value.trim() ? act(b, () => data.adminCommunityPostSet(p.id, 'hidden_by_admin', why.value.trim()), W.hiddenDone) : say(error, W.needWhy));
            buttons.push(why, b);
          }
          const hold = h('button', { class: 'button secondary small', type: 'button', 'data-key': `to-hold-${p.id}` }, W.toHold);
          hold.onclick = () => { holdPrefill = { kind: p.item_kind, id: p.id, owner: p.owner_id || '' }; go('#/admin/community/copyright'); };
          const review = Array.isArray(p.review) ? [...new Set(p.review.map(r => RULE[r && r.rule] || (r && r.rule)).filter(Boolean))] : [];
          return h('li', { 'data-key': `post-${p.id}` },
            h('strong', { 'data-key': 'title' }, title), h('span', { class: 'meta' }, ` ${POST_KIND[p.kind] || p.kind} \u00b7 ${p.handle || p.owner_id} \u00b7 ${when(p.at)}${p.seed ? ' \u00b7 seed' : ''}${p.youtube_id ? ' \u00b7 YouTube ' + p.youtube_id : ''} \u00b7 `),
            h('span', { class: p.status === 'public' && !p.hidden ? 'badge' : 'badge warn', 'data-key': `status-${p.id}` }, POST_STATUS[p.status] || p.status),
            p.hidden ? h('span', { class: 'badge warn', 'data-key': `held-${p.id}` }, ` ${W.hiddenNow} (report or copyright)`) : '',
            p.summary ? h('p', { class: 'form-note' }, p.summary) : '',
            review.length ? h('p', { class: 'form-note', 'data-key': `review-${p.id}` }, `For review: ${review.join(', ')}.`) : '',
            p.status_why ? h('p', { class: 'form-note', 'data-key': `why-${p.id}` }, `Note: ${p.status_why}`) : '',
            h('div', { class: 'inline-row' }, ...buttons.flatMap(el => [el, ' ']), hold));
        })));
      }

      // the posting switch: its state from my_community_posts (any admin may read it); Open asks first
      const switchState = h('p', { class: 'form-note', 'data-key': 'posting-state' }, W.loading);
      async function readSwitch() {
        try { const r = await data.myCommunityPosts(); switchState.textContent = r && r.posting_open === true ? W.switchOpen : r && r.posting_open === false ? W.switchClosed : W.switchUnknown; }
        catch { switchState.textContent = W.switchUnknown; }
      }
      const openBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': 'posting-open' }, W.openPosting);
      openBtn.onclick = () => (ask(W.confirmOpen) ? act(openBtn, () => data.adminCommunityPostingSet(true), W.opened) : undefined);
      const closeBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': 'posting-close' }, W.closePosting);
      closeBtn.onclick = () => act(closeBtn, () => data.adminCommunityPostingSet(false), W.closed);

      // the seed: the site's own file, sent as it is; the counts are the server's
      const seedBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': 'seed' }, W.seed);
      seedBtn.onclick = () => act(seedBtn, async () => {
        let items;
        try { items = await loadSeed(); } catch { items = null; }
        if (!Array.isArray(items) || !items.length) throw new Error(W.seedMissing);
        return data.adminCommunitySeed(items);
      }, W.seeded);

      // a Ryagram video: link -> id, sent through the seed with kind video (a second add of the same video is skipped by the server)
      const v = {
        link: h('input', { type: 'url', id: 'cp-video-link', maxlength: '200', autocomplete: 'off', 'data-key': 'video-link' }),
        title: h('input', { type: 'text', id: 'cp-video-title', maxlength: '60', autocomplete: 'off', 'data-key': 'video-title' }),
        summary: h('textarea', { rows: '3', id: 'cp-video-summary', maxlength: '300', autocomplete: 'off', 'data-key': 'video-summary', 'aria-describedby': 'cp-video-summary-count', oninput: () => recount() }),
        credit: h('input', { type: 'text', id: 'cp-video-credit', maxlength: '200', autocomplete: 'off', 'data-key': 'video-credit', 'aria-describedby': 'cp-video-credit-count', oninput: () => recount() })
      };
      // on the label's line; aria-hidden keeps it out of the label's name, the box's aria-describedby still reads it
      const countLine = name => h('span', { class: 'meta', id: `cp-video-${name}-count`, 'data-key': `video-${name}-count`, 'aria-hidden': 'true' });
      const counted = { summary: countLine('summary'), credit: countLine('credit') };
      const recount = () => { for (const [k, el] of Object.entries(counted)) el.textContent = `${v[k].value.length}\u00a0/\u00a0${v[k].getAttribute('maxlength')}`; };
      recount();
      const countedField = (label, name) => { const [l, input] = field(label, v[name]); l.append(' \u00b7 ', counted[name]); return [l, input]; };
      const videoBtn = h('button', { class: 'button secondary small', type: 'button', 'data-key': 'video-add' }, W.videoAdd);
      videoBtn.onclick = () => {
        const id = youtubeId(v.link.value);
        if (!id) { clearLines(); say(videoError, W.badLink); return undefined; }
        const item = { kind: 'video', key: id, title: v.title.value.trim(), summary: v.summary.value.trim(), credit: v.credit.value.trim() };
        // a refusal throws before the clearing, so what was typed stays
        // then the server keeps our own copy of its picture; if that fails the post is in all the same, and the fields stay so a second press tries the picture again
        return act(videoBtn, async () => {
          const r = await data.adminCommunitySeed([item]);
          let stored = true;
          try { await data.communityThumb(id); } catch { stored = false; }
          if (stored) { for (const k of Object.keys(v)) v[k].value = ''; recount(); }
          return { ...r, stored };
        }, r => (r.stored ? W.seeded(r) : `${W.seeded(r)} ${W.noPicture}`), videoMsg, videoError);
      };

      // blocked names: add and remove; the server says how many there are
      const name = h('input', { type: 'text', id: 'cp-blocked-name', maxlength: '120', autocomplete: 'off', 'data-key': 'blocked-name' });
      const nameBtn = (add, label, key) => {
        const b = h('button', { class: 'button secondary small', type: 'button', 'data-key': key }, label);
        b.onclick = () => (name.value.trim() ? act(b, async () => { const r = await data.adminCommunityBlockedName(name.value.trim(), add); name.value = ''; return r; }, r => W.blockedCount(r && r.names))
          : (clearLines(), say(error, W.needName)));
        return b;
      };
      const field = (label, input) => [h('label', { for: input.getAttribute('id') }, label), input];

      drawFilters();
      await Promise.all([load(), readSwitch()]);
      return [h('a', { href: '#/admin', class: 'back' }, '\u2190 Admin'), h('h1', { tabindex: '-1' }, W.postsTitle),
        h('p', { class: 'draft-line', 'data-key': 'draft' }, W.draft), tabs('#/admin/community/posts'), h('p', { class: 'form-note' }, W.postsAbout), msg, error,
        counts, filters, out,
        h('h2', {}, W.switchTitle), switchState, h('div', { class: 'inline-row' }, openBtn, ' ', closeBtn),
        h('h2', {}, W.seedTitle), h('p', { class: 'form-note' }, W.seedAbout), seedBtn,
        h('h2', {}, W.videoTitle), h('p', { class: 'form-note' }, W.videoAbout),
        h('div', { class: 'template-fields', 'data-key': 'video-form' }, h('div', {}, field(W.videoLink, v.link)), h('div', {}, field(W.videoName, v.title)),
          h('div', {}, countedField(W.videoSummary, 'summary')), h('div', {}, countedField(W.videoCredit, 'credit'))),
        videoBtn, videoMsg, videoError,
        h('h2', {}, W.blockedTitle), h('p', { class: 'form-note' }, W.blockedAbout),
        h('div', { class: 'inline-row', 'data-key': 'blocked-form' }, ...field(W.blockedName, name), ' ', nameBtn(true, W.blockedAdd, 'blocked-add'), ' ', nameBtn(false, W.blockedRemove, 'blocked-remove'))];
    }

    return { reportsView, copyrightView, postsView };
  }

  root.ryagramCommunityAdmin = Object.freeze({ create, titleIndex, titleFor, refusal, youtubeId, waitingFirst, WORDS: W, REASON, STATUS, KIND, CASE_STATE, RECORD, FILTERS, POST_FILTERS, POST_STATUS, POST_KIND, RULE });
})(typeof window !== 'undefined' ? window : globalThis);
