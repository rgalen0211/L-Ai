// The one-tap Beta feedback control: "Tell us what broke / rate this result" (WEB 11-29, branch web-beta-feedback-1129).
// Server half: BUILDER's my_beta_feedback_add / my_beta_feedback_list (proposals/BUILDER-BETA-FEEDBACK-1129.md, branch builder-beta-feedback-1129; NOT applied, nothing live).
// Behind the switch 'betaFeedback' (assets/ryagram-config.js, OFF): while it is off, mount() returns null, draws nothing and makes no call. In mock mode (?mock) it shows, against the mock's fake core.
// It sends four closed choices and an optional note of at most 300 characters. Never a clip, a file name, a path, a link or an email address: the page refuses those before the call, with the server's own sentence.
// FOR RYAN'S YES: every public word is in WORDS and SENTENCES below, and the same numbered list is in docs/beta-feedback-words-1129.md (tests/beta-feedback-1129.test.mjs checks they match). No credits are promised.
// Other pages (games, editor, film results) call window.ryagramBetaFeedback.mount({ part, subject_kind, subject_id }) after the app has called init({ h, data }) once.
(() => {
  const BS = String.fromCharCode(92);
  const LIMITS = { note: 300, perDay: 30 };
  const CHOICES = ['worked', 'wrong_result', 'broke', 'too_slow'];
  const PARTS = ['compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];      // zoom_map: BUILDER 081b734b (GEO 11-29); karaoke, community: BUILDER b690ab9a (GAMES 12-06)
  const KINDS = ['none', 'compilation_run', 'project', 'game_room', 'geo_spot', 'map_view'];      // the two map subjects of BUILDER's table 081b734b, each built by its page, never typed

  // FOR RYAN'S YES: the words on the control.
  const WORDS = {
    tag: 'Beta',
    meansTitle: 'What Beta means',
    means: 'Beta means it works but is not finished. It can be wrong or break. Please tell us when it does.',
    heading: 'Tell us what broke / rate this result',
    choicesLabel: 'How did it go?',
    worked: 'It worked',
    wrong_result: 'The result is wrong',
    broke: 'It broke',
    too_slow: 'It was too slow',
    noteLabel: 'Say what happened (optional)',
    noteHelp: 'Your own words only: no file names, folders, links, email addresses or other personal details. We read what you send.',
    counter: '{n} of 300',
    send: 'Send',
    sending: 'Sending…',
    thanks: 'Sent. Thank you.',
    left: '{n} left today.',
    failed: 'Couldn’t send that. Try again in a minute.'
  };

  // FOR RYAN'S YES: BUILDER's fixed refusal sentences (proposals/BUILDER-BETA-FEEDBACK-1129.md, "Every refusal, in words"), word for word.
  const SENTENCES = {
    part: 'That part of Ryagram is not taking feedback.',
    choice: 'Pick one: it worked, the result is wrong, it broke, or it was too slow.',
    subject: 'That is not something feedback can be about.',
    build: 'That build is not one of yours.',
    project: 'That project is not one of yours.',
    room: 'That is not a game room code.',
    long: 'The note is at most 300 characters.',
    place: 'Leave out file names, folders and links: say what happened in your own words.',
    email: 'Leave out email addresses: we already know which account sent this.',
    daily: 'You have sent 30 notes today. Thank you: try again tomorrow.',
    worker: 'A worker account is not a person.'
  };

  // The server strips hidden characters first; so does the page.
  const INVISIBLE = /[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/g;
  // A place on a computer or a link: the same rule as the Compilations request (assets/app-compilations.js PLACE), plus a bare file name and a www link.
  const PLACE = new RegExp('[A-Za-z]:[' + BS + BS + '/]|' + BS + BS + BS + BS + '|(^|\\s)/[A-Za-z]|\\.\\.[' + BS + BS + '/]'
    + '|(^|\\s)~[a-z0-9_]*[' + BS + BS + '/]|%[a-z_]+%|\\$home\\b|%2f|%5c|%3a|[\\uff0f\\uff3c\\u2215\\uff1a]'
    + '|(^|[^a-z0-9._-])/(users|home|mnt|volumes|private|tmp|var|media|etc|srv|opt|root)/|[a-z][a-z0-9+.-]*://'
    + '|(^|[^a-z0-9])www\\.[a-z0-9-]+\\.[a-z]'
    + '|[a-z0-9_-]\\.(mp4|mov|mkv|avi|wmv|webm|m4v|rmvb|mp3|wav|flac|m4a|jpg|jpeg|png|gif|zip|txt|csv|xlsx|json|pdf|docx|exe|msi|srt|vtt)\\b', 'i');
  const EMAIL = /[^\s@\uff20]+[@\uff20][^\s@\uff20]+\.[a-z]{2,}/i;

  const fill = (t, n) => String(t).replace('{n}', String(n));

  // The note -> { note } (null for none) or { error } in the server's sentence. Nothing is saved or sent on an error.
  function checkNote(raw) {
    const t = String(raw == null ? '' : raw).replace(INVISIBLE, '');
    if (!t.trim()) return { note: null };
    if (t.length > LIMITS.note) return { error: SENTENCES.long };
    if (PLACE.test(t)) return { error: SENTENCES.place };
    if (EMAIL.test(t)) return { error: SENTENCES.email };
    return { note: t };
  }

  // What is being rated: { part, subject_kind, subject_id } -> the cleaned subject, or null when it does not fit (the control then shows nothing).
  function checkSubject(s) {
    if (!s || typeof s !== 'object' || !PARTS.includes(s.part) || !KINDS.includes(s.subject_kind)) return null;
    const id = s.subject_id;
    if (s.subject_kind === 'none') return (id === null || id === undefined) ? { part: s.part, subject_kind: 'none', subject_id: null } : null;
    if (typeof id !== 'string') return null;
    if (s.subject_kind === 'game_room') return /^[A-Z0-9]{4,8}$/.test(id) ? { part: s.part, subject_kind: 'game_room', subject_id: id } : null;
    if (s.subject_kind === 'map_view') return /^[0-9]{2}-[0-9]{5}-[0-9]{4}$/.test(id) ? { part: s.part, subject_kind: 'map_view', subject_id: id } : null;      // the server's own shape (081b734b)
    if (s.subject_kind === 'geo_spot') return /^[a-z0-9_]{1,40}-[a-z_]{1,30}-n?[0-9]{1,6}-n?[0-9]{1,6}$/.test(id) ? { part: s.part, subject_kind: 'geo_spot', subject_id: id } : null;
    return /^[A-Za-z0-9_-]{1,64}$/.test(id) ? { part: s.part, subject_kind: s.subject_kind, subject_id: id } : null;
  }

  // The call's arguments, or { error }.
  function buildArgs(subject, choice, noteText) {
    const s = checkSubject(subject);
    if (!s) return { error: SENTENCES.subject };
    if (!CHOICES.includes(choice)) return { error: SENTENCES.choice };
    const n = checkNote(noteText);
    if (n.error) return { error: n.error };
    return { args: { p_part: s.part, p_subject_kind: s.subject_kind, p_subject_id: s.subject_id, p_choice: choice, p_note: n.note } };
  }

  // A refusal from the server -> its fixed sentence. Anything it does not know reads as the one generic line (never the raw database text).
  function refusalLine(err) {
    const m = String((err && err.message) || '');
    for (const s of Object.values(SENTENCES)) if (m.includes(s)) return s;
    return WORDS.failed;
  }

  // The switch: on for an account the switch names (featureOn), or in mock mode. Anything else is off.
  function enabled() {
    const w = typeof window !== 'undefined' ? window : {};
    if (w.ryagramMock) return true;
    return !!(w.ryagramSwitches && w.ryagramSwitches.featureOn('betaFeedback') === true);
  }

  let ui = null;      // { h, data }, set once by the app (init)
  function init(deps) { ui = deps && typeof deps.h === 'function' && deps.data ? { h: deps.h, data: deps.data } : null; return !!ui; }

  // Build the control for one thing. Returns an element, or null when the switch is off, the app has not called init, or the subject does not fit. Off = no element and no call.
  function mount(opts) {
    if (!enabled() || !ui) return null;
    const subject = checkSubject(opts);
    if (!subject) return null;
    const { h, data } = ui;
    const uid = 'bfb' + Math.random().toString(36).slice(2, 8);
    let choice = null, sending = false;
    const buttons = CHOICES.map(c => {
      const b = h('button', { type: 'button', class: 'bfb-choice', 'data-choice': c, 'aria-pressed': 'false' }, WORDS[c]);
      b.addEventListener('click', () => { choice = c; for (const x of buttons) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); status.textContent = ''; error.hidden = true; });
      return b;
    });
    const note = h('textarea', { class: 'bfb-note', id: uid + '-note', rows: '2', 'aria-describedby': uid + '-help ' + uid + '-count', spellcheck: 'true' });
    const count = h('span', { class: 'bfb-count', id: uid + '-count' }, fill(WORDS.counter, 0));
    note.addEventListener('input', () => { count.textContent = fill(WORDS.counter, String(note.value).replace(INVISIBLE, '').length); count.classList.toggle('bfb-over', String(note.value).replace(INVISIBLE, '').length > LIMITS.note); });
    const error = h('p', { class: 'bfb-error', role: 'alert', hidden: '' });
    const status = h('p', { class: 'bfb-status', role: 'status', 'aria-live': 'polite' });
    const send = h('button', { type: 'button', class: 'bfb-send' }, WORDS.send);
    send.addEventListener('click', async () => {
      if (sending) return;
      error.hidden = true; status.textContent = '';
      const built = buildArgs(subject, choice, note.value);
      if (built.error) { error.textContent = built.error; error.hidden = false; return; }
      sending = true; send.disabled = true; send.textContent = WORDS.sending;
      try {
        const r = await data.addBetaFeedback(built.args);
        const left = r && Number.isInteger(r.left_today) ? ' ' + fill(WORDS.left, r.left_today) : '';
        status.textContent = WORDS.thanks + left;
        note.value = ''; count.textContent = fill(WORDS.counter, 0); choice = null;
        for (const x of buttons) x.setAttribute('aria-pressed', 'false');
      } catch (err) { error.textContent = refusalLine(err); error.hidden = false; }
      finally { sending = false; send.disabled = false; send.textContent = WORDS.send; }
    });
    return h('section', { class: 'bfb', 'data-bfb-part': subject.part, 'aria-labelledby': uid + '-h' },
      h('div', { class: 'bfb-top' },
        h('span', { class: 'bfb-tag' }, WORDS.tag),
        h('h3', { class: 'bfb-h', id: uid + '-h' }, WORDS.heading)),
      h('details', { class: 'bfb-means' }, h('summary', {}, WORDS.meansTitle), h('p', {}, WORDS.means)),
      h('div', { class: 'bfb-choices', role: 'group', 'aria-label': WORDS.choicesLabel }, buttons),
      h('label', { for: uid + '-note', class: 'bfb-label' }, WORDS.noteLabel), note,
      h('div', { class: 'bfb-meta' }, h('span', { id: uid + '-help', class: 'bfb-help' }, WORDS.noteHelp), count),
      h('div', { class: 'bfb-actions' }, send), error, status);
  }

  window.ryagramBetaFeedback = Object.freeze({ WORDS, SENTENCES, LIMITS, CHOICES, PARTS, KINDS, PLACE, EMAIL, checkNote, checkSubject, buildArgs, refusalLine, enabled, init, mount });
})();
