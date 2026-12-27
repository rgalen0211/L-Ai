// The Community page's report button and hidden-card filter (WEB 12-21, CC1's Community option 1; HOLD: nothing live until the one combined release).
// It reads the sign-in with the SAME supabase-js (pinned, integrity-checked in the page) and the SAME config as /app/ (assets/ryagram-config.js), so there is no second sign-in.
// What it does, and nothing else:
//   1. HIDING: calls community_hidden_list() (callable signed out too) and removes every card whose kind AND id it lists. If the call fails, every card stays and the
//      failure is logged: it never hides everything.
//   2. REPORTING: on every card with data-community-kind ('recipe' or 'media') and an id, a signed-in person gets "Report this": a small form with the seven reasons from
//      community-rules.js (REPORT_REASONS) and an optional note, checked first with checkReport(), then the rpc my_community_report_add(p_item_kind, p_item_id, p_reason, p_note).
//      The answer's words are community-rules.js WORDS (report_urgent, report_copyright, report_queued); a server error is shown as the server wrote it.
//      A signed-out visitor gets "Sign in to report" (to /app/) and the copyright notice link, and no form.
// It collects no name, address or contact: only a reason and an optional note. No script of its own talks to anything but Supabase through that client.
// EVERY WORD BELOW IS DRAFT, PENDING LEGAL REVIEW (listed with file and line in proposals/WEB-ATTORNEY-PACKET-STATUS.md, "Community report and copyright words (12-21)").
(() => {
  const WORDS = Object.freeze({
    open: 'Report this',
    legend: 'Why are you reporting this?',
    note_label: 'A note, if you want (up to 500 characters, with no link or address)',
    send: 'Send report',
    cancel: 'Cancel',
    close: 'Close',
    sending: 'Sending...',
    region: 'Report this item',
    signed_out: 'Sign in to report',
    copyright_link: 'Copyright notice',
    copyright_next: 'Open the copyright notice page',
    failed: 'The report could not be sent. Try again later.',
  });
  const REASON_LABELS = Object.freeze({
    copyright: 'It copies my work (copyright)',
    private_person: 'It shows a private person',
    sexual_real_person: 'It has sexual content of a real person',
    minor: 'It harms or exploits a child',
    impersonation: 'Someone is pretending to be a real person',
    harassment: 'It is harassment',
    other: 'Something else',
  });
  const KINDS = ['recipe', 'media'];
  const APP_URL = '/app/';
  const COPYRIGHT_URL = '/copyright/';

  const el = (doc, tag, attrs, ...kids) => {
    const n = doc.createElement(tag);
    for (const k of Object.keys(attrs || {})) n.setAttribute(k, attrs[k]);
    for (const c of kids) n.append(typeof c === 'string' ? doc.createTextNode(c) : c);
    return n;
  };

  // ------------------------------------------------------------------------------------------------------------------ hiding
  function hiddenKeys(list) {
    if (!Array.isArray(list)) return null;
    const keys = new Set();
    for (const x of list) if (x && typeof x === 'object' && typeof x.kind === 'string' && typeof x.id === 'string') keys.add(x.kind + ':' + x.id);
    return keys;
  }

  async function hideListed(doc, client, log, root) {
    try {
      if (!client) throw new Error('no connection to read the hidden list');
      const r = await client.rpc('community_hidden_list');
      if (r && r.error) throw new Error(r.error.message || 'the hidden list was refused');
      const keys = hiddenKeys(r && r.data);
      if (!keys) throw new Error('the hidden list was not a list');
      let n = 0;
      for (const card of (root || doc).querySelectorAll('[data-community-kind]')) {
        if (keys.has(card.getAttribute('data-community-kind') + ':' + card.getAttribute('id'))) { card.remove(); n += 1; }
      }
      return n;
    } catch (e) {
      log('Community: could not read the hidden list, so every card is shown.', e && e.message ? e.message : e);
      return -1;
    }
  }

  // ------------------------------------------------------------------------------------------------------------------ the person's session
  async function signedIn(client) {
    try {
      if (!client || !client.auth) return false;
      const r = await client.auth.getSession();
      return !!(r && r.data && r.data.session);
    } catch (e) { return false; }
  }

  function signedOutRow(doc) {
    return el(doc, 'p', { class: 'report-row form-note', 'data-report': 'signed-out' },
      el(doc, 'a', { class: 'recipe-tap', href: APP_URL }, WORDS.signed_out), ' ',
      el(doc, 'a', { class: 'recipe-tap', href: COPYRIGHT_URL }, WORDS.copyright_link));
  }

  // ------------------------------------------------------------------------------------------------------------------ the form
  function buildForm(doc, card, kind, id, client, rules, log) {
    const status = el(doc, 'p', { class: 'form-note report-status', role: 'status', 'aria-live': 'polite' });
    const radios = rules.REPORT_REASONS.map(r => {
      const input = el(doc, 'input', { type: 'radio', name: 'reason-' + id, value: r });
      return { r, input, label: el(doc, 'label', { class: 'choice' }, input, ' ' + REASON_LABELS[r]) };
    });
    const note = el(doc, 'textarea', { id: 'report-note-' + id, rows: '3', autocomplete: 'off' });
    const send = el(doc, 'button', { type: 'submit', class: 'button primary small' }, WORDS.send);
    const cancel = el(doc, 'button', { type: 'button', class: 'button small' }, WORDS.cancel);
    const form = el(doc, 'form', { class: 'report-form', novalidate: '', 'aria-label': WORDS.region },
      el(doc, 'fieldset', {}, el(doc, 'legend', {}, WORDS.legend), ...radios.map(x => x.label)),
      el(doc, 'div', {}, el(doc, 'label', { for: 'report-note-' + id }, WORDS.note_label), note),
      status, el(doc, 'p', { class: 'report-actions' }, send, ' ', cancel));
    let busy = false;
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      if (busy) return;
      const picked = radios.find(x => x.input.checked);
      const text = String(note.value || '').trim();
      const report = { schema: rules.REPORT_SCHEMA, item_id: id, reason: picked ? picked.r : undefined };
      if (text) report.note = text;
      const checked = rules.checkReport(report);
      if (!checked.ok) { status.textContent = checked.problems.map(p => p.words).join(' '); return; }
      busy = true; send.setAttribute('disabled', ''); send.textContent = WORDS.sending; status.textContent = '';
      try {
        const r = await client.rpc('my_community_report_add', { p_item_kind: kind, p_item_id: id, p_reason: report.reason, p_note: text || null });
        if (r && r.error) {
          status.textContent = r.error.message || WORDS.failed;                        // the server's own sentence, as it is (already reported, 20 today, a waiting account, a connected AI)
        } else {
          status.textContent = checked.words;
          if (checked.next === 'review_and_copyright_page') status.append(' ', el(doc, 'a', { href: COPYRIGHT_URL }, WORDS.copyright_next));
          form.setAttribute('data-sent', 'yes');
          for (const x of radios) x.input.setAttribute('disabled', '');
          note.setAttribute('disabled', ''); send.setAttribute('hidden', ''); cancel.textContent = WORDS.close;
          card.setAttribute('data-reported', 'yes');
          return;
        }
      } catch (e) {
        log('Community: the report call failed.', e && e.message ? e.message : e);
        status.textContent = WORDS.failed;
      }
      busy = false; send.removeAttribute('disabled'); send.textContent = WORDS.send;
    });
    // a dialog over the page: Cancel, Escape and a click outside it close it; what was chosen and typed is still there when it is opened again
    const dialog = el(doc, 'dialog', { class: 'report-dialog', 'aria-labelledby': 'report-title-' + id }, el(doc, 'h2', { id: 'report-title-' + id }, WORDS.region), form);
    return { dialog, form, cancel, status };
  }

  const openDialog = d => { if (typeof d.showModal === 'function') d.showModal(); else d.setAttribute('open', ''); };
  const closeDialog = d => { if (typeof d.close === 'function') d.close(); else d.removeAttribute('open'); };

  async function addReportRow(doc, card, client, rules, log) {
    const kind = card.getAttribute('data-community-kind'), id = card.getAttribute('id');
    if (!KINDS.includes(kind) || !id) return;
    if (!(await signedIn(client))) { card.append(signedOutRow(doc)); return; }
    const open = el(doc, 'button', { type: 'button', class: 'community-act report-open', 'aria-haspopup': 'dialog', 'aria-expanded': 'false' }, WORDS.open);
    const row = el(doc, 'p', { class: 'report-row', 'data-report': 'signed-in' }, open);
    card.append(row);
    let built = null;
    open.addEventListener('click', async () => {
      if (!(await signedIn(client))) { row.remove(); card.append(signedOutRow(doc)); return; }      // signed out in another tab since the page loaded
      if (!built) {
        built = buildForm(doc, card, kind, id, client, rules, log); card.append(built.dialog);
        const closed = () => open.setAttribute('aria-expanded', 'false');
        const shut = () => { closeDialog(built.dialog); closed(); };
        built.cancel.addEventListener('click', shut);
        // outside the box: the dialog itself has no padding. A drag that starts inside and is let go outside also "clicks" the dialog, so the press is remembered
        let outside = false;
        built.dialog.addEventListener('pointerdown', ev => { outside = ev.target === built.dialog; });
        built.dialog.addEventListener('click', ev => { if (outside && ev.target === built.dialog) shut(); outside = false; });
        built.dialog.addEventListener('close', closed);                                                  // Escape
      }
      openDialog(built.dialog); open.setAttribute('aria-expanded', 'true');
    });
  }

  // root: only the cards inside it (the page keeps the feed's cards apart from the Beta 1 cards it falls back to)
  async function run({ document: doc, client, rules, log, root }) {
    const say = log || (() => {});
    await hideListed(doc, client, say, root);
    for (const card of (root || doc).querySelectorAll('[data-community-kind]')) await addReportRow(doc, card, client, rules, say);
  }

  const api = { WORDS, REASON_LABELS, run, hideListed, signedIn, hiddenKeys, addReportRow };
  window.ryagramCommunityReport = Object.freeze(api);
  // The page script that owns the page (assets/community-v1.js) makes the one client and calls run() or addReportRow(): this file starts nothing by itself.
})();
