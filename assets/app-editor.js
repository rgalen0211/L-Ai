// The live editor page (#/editor/data and #/editor/compilation), behind `liveEditor` (off). NEXT-WEB 152; design: proposals\WEB-LIVE-EDITOR.md.
// This first head runs on the MOCK app with a stand-in drawing and a stand-in clip list: the real drawer (ENGINE 35), the shared draft (CONNECT's editor_apply_ops)
// and the render progress panel come later. Every edit is an op from app-editor-core.js (closed list, checked, undoable); nothing here is sent anywhere,
// nothing spends a credit, and text from anywhere goes in as text nodes. No inline styles in the markup (the page's policy forbids them); positions are set from script.
(() => {
  const E = window.ryagramEditor;
  const SVG = 'http://www.w3.org/2000/svg';
  const sv = (tag, attrs = {}) => { const el = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(attrs)) if (v != null) el.setAttribute(k, String(v)); return el; };
  const mmss = t => `${Math.floor(t / 60)}:${(Math.floor(t % 60) + '').padStart(2, '0')}.${Math.floor((t * 10) % 10)}`;
  const YEARS = [1985, 1990, 1995, 2000, 2005, 2010];                       // the stand-in film runs 1985 to 2010
  const FIRST = YEARS[0], LAST = YEARS[YEARS.length - 1];
  const LOOK_ROWS = [                                                         // the rows the worker accepts today, in the order the panel shows them
    ['network.color', 'Line colour'], ['network.base_color', 'Base lines'], ['network.context_color', 'Background lines'], ['state.fill', 'Land colour'], ['page.background', 'Page colour']
  ];
  const WAITING = ['Theme', 'Border width', 'Glow'];   // the stand-in editor's rows the draft or engine will take later; Marker shape and Labels are NOT here: ENGINE 11-20 says neither exists
  let CARD_LOOK = {};                                                          // the film's own colours from its look card (the chat editor only), over the editor's starting colours
  const DATA_BASE = () => ({ look: { 'network.color': '#6fd1bd', 'network.base_color': '#c9a66b', 'network.context_color': '#5a5a66', 'state.fill': '#23232d', 'page.background': '#0d0d11', ...CARD_LOOK }, clips: [], duration: 0 });
  const CLIPS_BASE = () => ({ look: {}, duration: 12, clips: [
    { id: 'v1', track: 'video', start: 0, len: 2, label: 'great news everyone' }, { id: 'v2', track: 'video', start: 2, len: 2, label: 'we built a thing' },
    { id: 'v3', track: 'video', start: 4, len: 3, label: 'great news for the weekend' }, { id: 'v4', track: 'video', start: 7, len: 2.5, label: 'great news again', ai_altered: true, ai_altered_by: 'face tool' },
    { id: 'v5', track: 'video', start: 9.5, len: 2.5, label: 'nobody saw that coming' },
    { id: 'p1', track: 'pictures', start: 1.5, len: 2, label: 'house price' }, { id: 'p2', track: 'pictures', start: 6.2, len: 2.2, label: 'rent chart' },
    { id: 't1', track: 'text', start: 0.2, len: 3.5, label: 'Title', text: 'Housing, 2019 to 2024' }, { id: 't2', track: 'text', start: 9, len: 3, label: 'Thanks', text: 'Thanks for watching' },
    { id: 'music', track: 'music', start: 0, len: 12, label: 'your music file (stays on your computer)', source: 'song.wav', source_start: 0, level_db: -12, fade_in_s: 0, fade_out_s: 1, snap: false }],
    rules: [{ id: 'r1', phrase: 'great news', picture: 'img-1', seconds: 2, mode: 'corner', fade_s: 0.2 }], pictures: [{ id: 'img-1', name: 'house.png' }, { id: 'img-2', name: 'chart.png' }],
    look: { theme: 'dark', text_color: '#f2f2f2', box_color: '#14141a', box_opacity: 0.75, letterbox: '#000000' } });
  const TRACK_NAMES = { video: 'Video', pictures: 'Pictures', text: 'Text', music: 'Music' };
  // Keeping the keyboard's place (CLOUD-SITE 11-02): paint() rebuilds the panels, which threw away the control that had focus, so after pressing a button (a ready-made look, Up, Shorter ...)
  // a keyboard or screen-reader user was dropped at the top of the page. The control is now found again by what it is (its label, its preset, its clip) and focused; if it is gone or
  // disabled (Up on the first clip), its panel's heading takes focus instead.
  const focusKey = el => (!el || !el.getAttribute) ? null : el.getAttribute('aria-label') ? 'label:' + el.getAttribute('aria-label') : el.getAttribute('data-preset') ? 'preset:' + el.getAttribute('data-preset')
    : el.getAttribute('data-id') ? 'clip:' + String(el.className).split(' ')[0] + ':' + el.getAttribute('data-id') : el.id ? 'id:' + el.id : 'text:' + el.tagName + ':' + String(el.textContent || '').trim();
  function keepFocus(root, doc, repaint) {
    const was = doc.activeElement && root.contains(doc.activeElement) ? doc.activeElement : null;
    const key = focusKey(was), panel = was && was.closest ? was.closest('section,[class~="le-panel"],.le-look,.le-rules,.le-clip-panel,.le-list,.le-flook') : null;
    const headingId = panel && panel.querySelector ? (panel.querySelector('h2[id]') || {}).id : null;
    repaint();
    if (!key) return null;
    const now = doc.activeElement;
    if (now && now !== doc.body && now.isConnected !== false && root.contains(now)) return now;                // still in place (or moved on purpose)
    const all = [...root.querySelectorAll('button,input,select,textarea,a[href]')], twin = all.find(e => focusKey(e) === key);
    const row = twin && twin.disabled && twin.closest ? twin.closest('.le-item,.le-row,li') : null;                          // e.g. Up on what is now the first clip: its row's next control
    const same = twin && !twin.disabled ? twin : row ? [...row.querySelectorAll('button,input,select,textarea,a[href]')].find(e => !e.disabled) || null : null;
    const target = same || (headingId ? root.querySelector('#' + headingId) : null);
    if (target) { if (!same && !target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1'); target.focus(); }
    return target || null;
  }

  function create({ h, data = null, feedback = null }) {
    const btn = (label, cls, onclick, attrs = {}) => h('button', { type: 'button', class: `button ${cls || 'secondary'}`.trim(), onclick, ...attrs }, label);

    function editorView(kind, onStop, routeProject) {
      const isData = kind === 'data';
      const onPc = !!window.ryagramLiveHost;                                   // on the person's own computer: no demo film, no stand-in; only what the maker's draft holds
      // Data-film mode with the engine's own drawer (NEXT-WEB 154): when the page can get the film's look bundle (the host's bundle(project) call; in mock mode a synthetic one) and
      // ENGINE's look-draw.js is loaded, the preview IS the engine's drawing and the look panel offers the keys it honours. Without either, the stand-in drawing below stays.
      const DD = window.ryagramEditorData, RL = window.RyagramLook;
      const lookLoader = isData && DD && RL ? (window.ryagramLiveHost && typeof window.ryagramLiveHost.bundle === 'function' ? p => window.ryagramLiveHost.bundle(p) : typeof window.ryagramMockLookBundle === 'function' ? p => window.ryagramMockLookBundle(p) : null) : null;
      const bundleMode = !!lookLoader;
      let bundle = null, tl = null, bundleState = bundleMode ? 'opening' : 'none', bundleNote = '';
      let proPaint = null;                                                    // PRO mode (assets/app-editor-pro.js) asks to be told after every redraw
      // A person's own film on the website (a project in the address) NEVER gets the invented sketch (WEB 11-20, CLAUDE's launch-slice finding): its picture is its real frames, or a plain box that says so, with the film's own latest sheet or preview when it has one.
      const realFilm = isData && !!routeProject && !window.ryagramLiveHost && !bundleMode;
      let filmState = 'none', sheet = null, drawnKey = '';                  // filmState: none (no film API), opening, ready, failed; sheet: null (not known), 'none', or { src, kind, note }
      let streamLeft = 0, streamNote = '';                                   // a streamed film: how many chunks are still on their way, and why it stopped if it did
      const ed = new E.Editor(onPc || bundleMode ? { look: {}, clips: [], duration: 0 } : isData ? DATA_BASE() : CLIPS_BASE());
      // The shared draft: in mock mode (the only place it runs until CONNECT's SQL is applied) with the stand-in functions; otherwise the page edits locally, as before.
      // The host: on the website the app's data layer (mock mode only, until CONNECT's SQL is applied); on the maker's own page (tools/maker-live/) window.ryagramLiveHost, whose rpc talks to the PC.
      const host = window.ryagramLiveHost || null;
      // On the website a project in the address (#/editor/data/<project>) is the person's own film: the shared draft is the real one (CONNECT's editor_* functions, Q319). With no project in the address the page keeps the
      // test mock's project and only runs in mock mode, as before. The drawing data of a person's own film has no route yet, so the preview stays the stand-in (the page says so) until it does.
      const project = host ? host.project : (routeProject || window.RYAGRAM_MOCK_EDITOR_PROJECT);
      const hostRpc = host ? host.rpc : (data && data.editorRpc && (routeProject || window.ryagramMock) ? (n, a) => data.editorRpc(n, a) : null);
      const D = window.ryagramEditorDraft;
      let aiSaid = [], askedAt = 0, askTimer = 0;                               // what the person's AI changed (for the list), and when the person last sent it a note (0 = not waiting)
      const draft = hostRpc && project && D ? D.createDraft({ rpc: hostRpc, project, mode: kind, editor: ed, onChange: x => { if (x && ((x.applied && x.applied.length) || (x.skipped && x.skipped.length))) saved = false; if (x && x.ops && x.ops.length) { aiSaid.push(...x.ops); aiSaid = aiSaid.slice(-12); askedAt = 0; clearTimeout(askTimer); paintAiWait(false); } if (x && x.skipped && x.skipped.length) say(`${x.skipped.length} change${x.skipped.length === 1 ? '' : 's'} from your AI could not be applied here, so ${x.skipped.length === 1 ? 'it was' : 'they were'} left out.`); paint(); } }) : null;
      let position = bundleMode ? 0 : isData ? LAST : onPc ? 0 : 4.4;           // a year (stand-in), or a time in seconds
      let selected = isData ? null : onPc ? null : 'v3';
      let lastMotion = null, stopLastSketch = null, motionRun = null;                                                    // the last motion/title numbers the live play drew (a change plays once)
      let preview = null;                                                       // a colour being dragged in a chooser: shown, not yet an op
      let saved = true, message = '';
      const status = h('p', { class: 'form-note le-status', role: 'status' });
      const say = t => { message = t; status.textContent = t; };
      const plainSecs = v => String(Math.round((Number(v) || 0) * 10) / 10);   // 12.4, 46: plain words for a screen reader (no 0:12 clock)
      // What a trim or a move did, in words, for the polite status line (a screen-reader person gets no other confirmation). The clip is read after the change, so the numbers are the new ones.
      const doneWords = (op, before) => {
        const c = ed.state.clips.find(x => x.id === op.id); if (!c) return '';
        if (op.op === 'trim_clip') return `Trimmed the clip to ${plainSecs(c.len)} seconds.`;
        if (op.op === 'move_clip') return `Moved the clip to start at ${plainSecs(c.start)} seconds.`;
        if (op.op === 'reorder_clip') { const vs = ed.state.clips.filter(x => x.track === 'video'), at = vs.indexOf(c); return before >= 0 && at >= 0 && at !== before ? `Moved the clip ${at > before ? 'later' : 'earlier'}, now number ${at + 1} of ${vs.length}.` : ''; }
        return '';
      };

      // ---- the film's own look card (Editor Step A, CONNECT 11-09; contract proposals/CONNECT-EDITOR-STEP-A-CONTRACT-1109.md). In the AI chat the Ryagram computer draws the film's REAL colours and one real still from its SAVED story; the connector checks the
      // card and the chat host rebuilds the picture element by element (host.drawCard) before anything is shown. The panel asks once, then asks again while it waits (never faster than every 15 s, at most 40 times). The person's own changes always win.
      // Only the chat host sets host.filmCard, so the website's editor and the maker's page never run any of this.
      const cardOn = isData && !!host && host.filmCard === true && typeof hostRpc === 'function' && typeof host.drawCard === 'function' && !bundleMode;
      let card = null, cardState = '', cardWait = 0, cardMsg = '', cardStale = false, cardRefresh = '', cardHave = '', cardTimer = 0, cardPolls = 0, cardSlow = 0, cardQuiet = 0;
      let cardStopped = false; onStop(() => { cardStopped = true; clearTimeout(cardTimer); });       // GAMES review 11-18: a view the host has stopped asks the database for nothing more
      let cardCode = '', cardRetry = false, cardAge = -1, cardRefreshCode = '', cardRefreshRetry = false, cardRefreshAge = -1, cardBusy = false, cardNote = '';       // Try again (11-18): what failed, may it be asked again now (the database's answer), is a press out, and the sentence a press left
      const cardBox = h('section', { class: 'le-card', 'aria-labelledby': 'le-card-h', hidden: true });
      const cardLook = key => (card && card.look && typeof card.look[key] === 'string' ? card.look[key] : undefined);
      const cardWaiting = s => s === 'asked' || s === 'claimed';
      // GAMES finding 2 (11-19): when the database says how long ago it failed (failed_s), the quiet read is timed from the failure (620 s minus that age), not from when this panel looked; without it (an older database) the fixed 620 s
      const ageOf = (n) => (typeof n === 'number' && n >= 0 && n <= 600 ? n : -1);
      const quietMs = (age) => (age >= 0 ? 620000 - age * 1000 : 620000);
      // the words under the swatches: the film's own colours when a card has come, else the starting-colour sentence the editor has always said
      const lookNote = fallback => (!card ? fallback : cardStale ? 'These colours are from an earlier version of the film.'
        : LOOK_ROWS.every(([k]) => cardLook(k) !== undefined) ? "These are the film's own colours, as saved. A colour you change here is yours." : "A colour the picture did not name is shown in the editor's own starting colour.");
      function paintCard() {
        if (!cardOn) return;
        if (!card && !cardWaiting(cardState) && cardState !== 'failed') { cardBox.hidden = true; return; }
        cardBox.hidden = false;
        const kids = [h('h2', { id: 'le-card-h' }, 'How your film looks')];
        if (card) {
          const label = card.frame && typeof card.frame.label === 'string' ? card.frame.label : '';
          const el = host.drawCard(card.frame && card.frame.svg);
          if (el) kids.push(h('div', { class: 'le-cardpic', role: 'img', 'aria-label': `Your film as saved${label ? ', ' + label : ''}` }, el));
          else kids.push(h('p', { class: 'meta', role: 'status' }, 'The picture of your film could not be shown here.'));
          kids.push(h('p', { class: 'meta' }, `This is your film as saved${label ? ' (' + label + ')' : ''}. It does not move when you change a colour here.`));
          if (cardStale) kids.push(h('p', { class: 'meta', role: 'status' }, 'This picture is from an earlier version of the film.'));
          if (cardWaiting(cardRefresh)) kids.push(h('p', { class: 'meta', role: 'status' }, 'A newer picture is being drawn.'));
          else if (cardRefresh === 'failed') {
            kids.push(h('p', { class: 'meta', role: 'status' }, 'A newer picture could not be drawn.'));
            if (cardRefresh === 'failed' && cardRefreshCode === 'engine_error') kids.push(retryLine(cardRefreshRetry));
          }
        } else if (cardWaiting(cardState)) {
          kids.push(h('p', { class: 'meta', role: 'status' }, "Your film's own colours and picture are being drawn by the Ryagram computer. Until then the editor shows a simple stand-in." + (cardWait >= 120 ? ' It is taking a while: the Ryagram computer may be switched off.' : '')));
        } else {
          // with the Try again button the card says only that it did not work (the connector's longer words tell a person to open the editor again in about ten minutes, which the button replaces); a failure with no button keeps the connector's words
          const retryable = cardState === 'failed' && cardCode === 'engine_error';
          kids.push(h('p', { class: 'meta', role: 'status' }, retryable ? "Drawing the film's picture did not work this time." : (cardMsg || "The film's picture is not available.")));
          if (retryable) kids.push(retryLine(cardRetry));
        }
        cardBox.replaceChildren(...kids);
      }
      // Try again: only for a picture the engine failed to draw. The words say whether the database would take another ask now; the press is the same call as opening the editor (with p_ask), so the database's own
      // ten-minute rule decides and a press that is too early asks nothing. The panel never retries by itself.
      function retryLine(may) {
        return h('div', { class: 'le-cardretry' },
          h('p', { class: 'meta', role: 'status' }, cardNote || (may ? 'You can try again now.' : 'It can be tried again about ten minutes after it failed.')),
          h('button', { type: 'button', class: 'button secondary small le-cardtry', onclick: tryCardAgain, disabled: cardBusy }, 'Try again'));
      }
      async function tryCardAgain() {
        if (cardBusy) return;
        cardBusy = true; cardNote = ''; cardPolls = 0; cardSlow = 0; cardQuiet = 0; paintCard();
        await loadCard(true, true);
        cardBusy = false; paintCard();
        const again = cardBox.querySelector('.le-cardtry'), say = cardBox.querySelector('p[role=status]');
        if (again) again.focus(); else if (say) { say.setAttribute('tabindex', '-1'); say.focus(); }
      }
      async function loadCard(ask, pressed) {
        if (!cardOn || !project || cardStopped) return;
        let r = null;
        try { r = await hostRpc('editor_film_card', { p_project: project, ...(ask ? { p_ask: true } : {}), ...(cardHave ? { p_have: cardHave } : {}) }); } catch (e) { r = null; }
        if (cardStopped) return;
        const d = r && !r.error && r.data && typeof r.data === 'object' ? r.data : null;
        if (!d) {                                                                 // not available (an older database, a refusal): the stand-in stays, nothing is said that was not said before, EXCEPT after the person's own press
          if (pressed) { const e = r && r.error, m = e && typeof e.code === 'string' && /^PT\d{3}$/.test(e.code) && typeof e.message === 'string' ? e.message.slice(0, 160) : ''; cardNote = 'Could not ask just now.' + (m ? ' ' + m : ''); }       // the connector's own words only for the codes it writes for people (PT429 and the like), never raw database or network text
          return;
        }
        cardState = typeof d.state === 'string' ? d.state : ''; cardWait = Number(d.waited_seconds) || 0; cardMsg = typeof d.message === 'string' ? d.message : '';
        cardCode = typeof d.code === 'string' ? d.code : ''; cardRetry = d.retry === true; cardAge = ageOf(d.failed_s);
        if (pressed && cardState === 'failed') cardNote = 'Not yet. Please try again in a few minutes.';
        if (cardState === 'ready') {
          if (d.card && typeof d.card === 'object') {
            card = d.card; cardHave = typeof d.built_sha256 === 'string' ? d.built_sha256 : '';
            CARD_LOOK = {};
            for (const [k] of LOOK_ROWS) { const v = cardLook(k); if (v !== undefined) CARD_LOOK[k] = v; }
          }
          cardStale = d.stale === true; cardRefresh = d.refresh && typeof d.refresh.state === 'string' ? d.refresh.state : '';
          cardRefreshCode = d.refresh && typeof d.refresh.code === 'string' ? d.refresh.code : ''; cardRefreshRetry = !!(d.refresh && d.refresh.retry === true); cardRefreshAge = ageOf(d.refresh && d.refresh.failed_s);
          if (pressed && cardRefresh === 'failed') cardNote = 'Not yet. Please try again in a few minutes.';
        } else if (cardState === 'failed' && card) cardRefresh = 'failed';
        paintCard(); paint();
        // Step B (11-18): an open panel notices without a reload, with a few reads and never an ask. Still being drawn: 39 quick reads (15 s), then 10 slow ones (2 minutes), then stop. A failed picture that may not be retried yet:
        // ONE quiet read about ten minutes and twenty seconds on, so the words can turn to "You can try again now." A press starts the counts again.
        const waiting = cardWaiting(cardState) || (cardState === 'ready' && cardWaiting(cardRefresh));
        const tooSoon = (cardCode === 'engine_error' && cardState === 'failed' && !cardRetry) || (cardState === 'ready' && cardRefreshCode === 'engine_error' && cardRefresh === 'failed' && !cardRefreshRetry);
        if (waiting && ++cardPolls < 40) { clearTimeout(cardTimer); cardTimer = setTimeout(() => loadCard(false), 15000); }
        else if (waiting && cardSlow++ < 10) { clearTimeout(cardTimer); cardTimer = setTimeout(() => loadCard(false), 120000); }
        else if (tooSoon && cardQuiet++ < 1) { clearTimeout(cardTimer); cardTimer = setTimeout(() => loadCard(false), quietMs(cardState === 'failed' ? cardAge : cardRefreshAge)); }
      }

      // ---- the preview: a stand-in drawing (ENGINE 35's drawer replaces it); it redraws from the state at once
      const view = h('div', { class: 'le-view', role: 'img' });
      const pic = h('img', { class: 'le-svg', alt: '', draggable: 'false' });
      function drawBundle() {
        if (bundleState !== 'ready') {
          view.replaceChildren(h('p', { class: 'le-bundle-note', role: 'status' }, bundleState === 'opening' ? 'Opening the film…' : bundleNote));
          view.setAttribute('aria-label', bundleState === 'opening' ? 'Opening the film' : 'The film could not be opened');
          return;
        }
        const quick = (dragging || !!timer) && !DD.isBars(bundle);
        const r = DD.pictureFor(RL, bundle, position, { ...ed.state.look, ...(preview || {}) }, { draft });
        if (!r.error && !r.loading) pic.src = r.src;
        view.replaceChildren(pic);
        if (r.error) view.append(h('p', { class: 'le-bundle-note', role: 'status' }, r.error));
        if (r.loading) view.append(h('p', { class: 'le-bundle-note le-loading', role: 'status' }, streamNote || 'This part of the film is still loading. The picture below is the last one that was ready.'));
        else if (streamLeft > 0) view.append(h('p', { class: 'le-bundle-note le-loading', role: 'status' }, `Still loading the film: ${streamLeft} part${streamLeft === 1 ? '' : 's'} to come.`));
        else if (streamNote) view.append(h('p', { class: 'le-bundle-note', role: 'status' }, streamNote));
        if (quick && !r.error && !r.loading) view.append(h('p', { class: 'meta le-draft' }, 'A quick draft while you move. The full picture comes back when you let go.'));
        view.setAttribute('aria-label', `Preview of ${tl.label(position)}`);
      }
      function drawNoSketch() {
        const key = `${filmState}|${sheet && sheet.src ? sheet.src : sheet}`;
        if (key === drawnKey) return;                                          // a redraw from a slider or a draft change must not restart a playing preview
        drawnKey = key;
        const kids = [];
        if (filmState === 'opening') kids.push(h('p', { class: 'le-bundle-note', role: 'status' }, 'Opening your film’s own picture…'));
        else {
          kids.push(h('p', { class: 'le-bundle-note', role: 'status' }, 'Your film’s own frames cannot be drawn in this editor yet, so no drawing is shown: a made-up one would not be your film.'));
          if (sheet && sheet.src) {
            kids.push(sheet.kind === 'preview' ? h('video', { class: 'le-sheet', controls: true, preload: 'metadata', src: sheet.src, 'aria-label': 'Your film’s latest preview' }) : h('img', { class: 'le-sheet', src: sheet.src, alt: 'Your film’s latest contact sheet' }));
            kids.push(h('p', { class: 'meta' }, sheet.note));
          } else if (sheet === 'none') kids.push(h('p', { class: 'meta' }, 'This film has no contact sheet or preview yet.'));
          kids.push(h('p', { class: 'le-bundle-note' }, 'A contact sheet or a preview of your film is made, and kept, on the film’s own page.'));
          kids.push(h('p', { class: 'le-nosketch-link le-bundle-note' }, h('a', { class: 'button secondary small', href: `#/p/${routeProject}` }, 'Open this film’s page')));
        }
        view.setAttribute('role', 'group'); view.setAttribute('aria-label', 'Your film’s picture');
        view.replaceChildren(...kids);
      }
      // The film's own latest contact sheet (else preview, else thumbnail), newest version first, from the same reads the film's own page uses. Nothing is asked of the engine and nothing is made.
      async function loadSheet() {
        if (!data || typeof data.getProject !== 'function' || typeof data.getVersion !== 'function' || typeof data.fileUrl !== 'function') return;
        try {
          const versions = [...((await data.getProject(routeProject)).versions || [])].sort((a, b) => b.number - a.number).slice(0, 4);
          for (const v of versions) {
            const arts = (await data.getVersion(v.id)).artifacts || [];
            const a = arts.find(x => x.kind === 'contact_sheet') || arts.find(x => x.kind === 'preview') || arts.find(x => x.kind === 'thumbnail');
            if (!a) continue;
            const src = await data.fileUrl(a.storage_path);
            if (!src) continue;
            const kind = a.kind === 'preview' ? 'preview' : 'contact sheet';
            sheet = { src, kind, note: `This is your film’s latest ${kind}${a.created_at ? `, made ${String(a.created_at).slice(0, 10)}` : ''}, from version ${v.number}. It is not live: it does not show the changes you make here.` };
            break;
          }
          if (!sheet) sheet = 'none';
        } catch { sheet = null; }
        if (!destroyedEditor) drawData();
      }
      function drawData() {
        if (bundleMode) { drawBundle(); return; }
        if (realFilm) { drawNoSketch(); return; }
        const look = { ...DATA_BASE().look, ...ed.state.look, ...(preview || {}) };            // a sketch: a colour the film has not set is drawn in the editor's own default
        const reveal = (position - FIRST) / (LAST - FIRST);
        const svg = sv('svg', { viewBox: '0 0 160 90', class: 'le-svg' });
        svg.append(sv('rect', { width: 160, height: 90, fill: look['page.background'] }),
          sv('path', { d: 'M12 62 L30 30 L56 24 L78 36 L98 22 L126 30 L146 52 L120 70 L84 66 L52 74Z', fill: look['state.fill'], stroke: look['network.context_color'], 'stroke-width': 0.8 }),
          sv('path', { d: 'M60 70 L90 58 L130 56', fill: 'none', stroke: look['network.base_color'], 'stroke-width': 1.2 }));
        const road = sv('path', { d: 'M20 58 L38 36 L60 32 L80 44 L100 30 L124 40', fill: 'none', stroke: look['network.color'], 'stroke-width': 1.6, pathLength: 100, 'stroke-dasharray': `${Math.round(reveal * 100)} 100` });
        const title = sv('text', { x: 10, y: 14, fill: '#f2f2ef', 'font-size': 7, textLength: 140, lengthAdjust: 'spacingAndGlyphs' }); title.textContent = 'Stand-in drawing (the engine’s drawer comes later)';
        const yr = sv('text', { x: 150, y: 84, fill: '#b6b5ae', 'font-size': 9, 'text-anchor': 'end' }); yr.textContent = String(Math.round(position));
        svg.append(road, title, yr);
        view.replaceChildren(svg);
        view.setAttribute('aria-label', `Preview at ${Math.round(position)}`);
      }
      function drawClips() {
        const at = position, now = ed.state.clips.filter(c => at >= c.start && at < c.start + c.len);
        const vid = now.find(c => c.track === 'video'), txt = now.find(c => c.track === 'text'), pic = now.find(c => c.track === 'pictures');
        const svg = sv('svg', { viewBox: '0 0 160 90', class: 'le-svg' });
        svg.append(sv('rect', { width: 160, height: 90, fill: '#0d0d11' }));
        const t = sv('text', { x: 80, y: 44, 'text-anchor': 'middle', fill: '#f2f2ef', 'font-size': 9, 'font-weight': 700 }); t.textContent = vid ? vid.label : 'Nothing here yet';
        svg.append(t);
        if (pic) { const p = sv('text', { x: 80, y: 58, 'text-anchor': 'middle', fill: '#c9a66b', 'font-size': 6 }); p.textContent = `Picture: ${pic.label}`; svg.append(p); }
        if (txt && txt.text) { svg.append(sv('rect', { x: 14, y: 68, width: 132, height: 14, rx: 3, fill: '#000' })); const c = sv('text', { x: 80, y: 78, 'text-anchor': 'middle', fill: '#fff', 'font-size': 6 }); c.textContent = txt.text; svg.append(c); }
        view.replaceChildren(svg);
        view.setAttribute('aria-label', `Preview at ${mmss(at)}${vid ? ', ' + vid.label : ''}`);
      }

      // ---- on the person's computer the preview is the film itself: the host gives a small picture for the clip under the playhead (GET /api/live/frame), pictures laid over it
      // at their place, and the texts are laid out by BUILDER's text-layout.js from the film's own rules (GET /api/live/text-rules), the same numbers the engine uses.
      const hostPreview = !!(host && typeof host.frame === 'function' && !isData);
      let rules = null, drawSeq = 0, layoutProblem = '';
      const bitmaps = new Map();                                                 // `${clip id}|${tenth of a second}` -> Promise<ImageBitmap | null>; the last 80
      const GEOM = { full: [0, 0, 1, 1], centre: [0.25, 0.2, 0.5, 0.6], corner: [0.72, 0.05, 0.23, 0.26], lower_third: [0.08, 0.66, 0.84, 0.26] };
      const cv = hostPreview ? h('canvas', { class: 'le-canvas', width: 640, height: 360, role: 'img' }) : null;
      function frameOf(clipId, t) {
        const key = `${clipId}|${Math.round(t * 10)}`;
        if (!bitmaps.has(key)) {
          if (bitmaps.size >= 80) bitmaps.delete(bitmaps.keys().next().value);
          bitmaps.set(key, Promise.resolve().then(() => host.frame(clipId, Math.round(t * 10) / 10)).then(b => (b ? createImageBitmap(b) : null)).catch(() => null));
        }
        return bitmaps.get(key);
      }
      const contain = (ctx, bmp, x, y, w, hh) => { const k = Math.min(w / bmp.width, hh / bmp.height); ctx.drawImage(bmp, x + (w - bmp.width * k) / 2, y + (hh - bmp.height * k) / 2, bmp.width * k, bmp.height * k); };
      async function drawHost() {
        const R = ed.state.text_rules || rules;                                   // the summary's rules (the film's real canvas) first, then the host's own text-rules call
        const seq = ++drawSeq, at = position, W = R ? R.canvas[0] : 1280, H = R ? R.canvas[1] : 720;
        if (cv.height !== Math.round(640 * H / W)) cv.height = Math.round(640 * H / W);
        const ctx = cv.getContext('2d'), k = cv.width / W;
        const now = ed.state.clips.filter(c => at >= c.start && at < c.start + c.len);
        const vid = now.find(c => c.track === 'video');
        let bmp = null, bmpPics = [];
        if (vid && !(vid.slide === true && !vid.picture)) bmp = await frameOf(vid.id, at - vid.start);
        for (const p of now.filter(c => c.track === 'pictures')) bmpPics.push([p, await frameOf(p.id, 0)]);
        if (seq !== drawSeq) return;                                              // a newer playhead position took over
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        const fl = ed.state.look || {}, light = fl.theme === 'light';
        ctx.fillStyle = /^#[0-9a-fA-F]{6}$/.test(fl.letterbox) ? fl.letterbox : '#000'; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.setTransform(k, 0, 0, k, 0, 0);
        const slideText = vid && vid.slide === true && !vid.picture;
        if (slideText) { ctx.fillStyle = light ? '#f2f2f2' : '#14141a'; ctx.fillRect(0, 0, W, H); }   // a text slide is the words on a card in the film's theme (dark by default)
        else if (bmp) contain(ctx, bmp, 0, 0, W, H);
        else if (vid) { ctx.fillStyle = '#b6b5ae'; ctx.font = `${Math.round(H * 0.05)}px sans-serif`; ctx.textAlign = 'center'; ctx.fillText(`${vid.label} (no picture for this moment)`, W / 2, H / 2); ctx.textAlign = 'start'; }
        for (const [p, b] of bmpPics) { if (!b) continue; const g = GEOM[p.mode] || GEOM.full; contain(ctx, b, g[0] * W, g[1] * H, g[2] * W, g[3] * H); }
        layoutProblem = '';
        const L = window.RyagramText;
        const words = [];
        if (slideText && vid.text) words.push({ text: vid.text, style: null, card: true });
        for (const t of now.filter(c => c.track === 'text' && c.text)) words.push({ text: t.text, style: t.style || null });
        for (const w of words) {
          try {
            if (w.card) { ctx.fillStyle = light ? '#14141a' : '#f2f2f2'; ctx.font = `${Math.round(H * 0.07)}px Arial, sans-serif`; ctx.textAlign = 'center'; ctx.fillText(w.text, W / 2, H / 2); ctx.textAlign = 'start'; }
            else if (L && R && w.style) { const lay = L.layout(R, w.text, w.style, ctx); L.draw(ctx, R, lay, w.text, { text: /^#[0-9a-fA-F]{6}$/.test(fl.text_color) ? fl.text_color : '#f2f2f2', box: /^#[0-9a-fA-F]{6}$/.test(fl.box_color) ? fl.box_color : '#14141a', alpha: Number.isFinite(fl.box_opacity) ? fl.box_opacity : 0.75 }); }
            else { const sz = Math.round(H * 0.05); ctx.font = `${sz}px Arial, sans-serif`; const tw = ctx.measureText(w.text).width; const x = (W - tw) / 2, y = H * 0.86; ctx.fillStyle = 'rgba(20,20,26,.75)'; ctx.fillRect(x - sz / 3, y - sz, tw + 2 * sz / 3, sz * 1.5); ctx.fillStyle = '#f2f2f2'; ctx.fillText(w.text, x, y); }
          } catch (e) { layoutProblem = String((e && e.message) || 'That text does not fit.').slice(0, 200); }
        }
        view.setAttribute('aria-label', `Preview at ${mmss(at)}${vid ? ', ' + vid.label : ''}${words.length ? ', text: ' + words.map(w => w.text).join(' / ').slice(0, 120) : ''}`);
        paintWarns();
      }
      if (hostPreview) {
        view.replaceChildren(cv);
        if (typeof host.textRules === 'function') host.textRules().then(r => { if (r && r.canvas && r.styles) { rules = r; drawHost(); } }).catch(() => {});
      }

      // ---- the scrubber: a real range input (keyboard and screen reader for free)
      let dragging = false;                                                     // the slider is being moved: the page draws the engine's quicker DRAFT frame and the full picture comes back on release
      const range = h('input', { type: 'range', class: 'le-range', id: 'le-range', 'aria-label': isData ? (bundleMode ? 'Period of the film' : 'Year') : 'Time in the film' });
      const posText = h('b', { class: 'le-pos' });
      const setPos = v => { position = v; paintPreview();
        const shown = bundleMode ? (tl ? tl.label(position) : '') : String(Math.round(position));
        posText.textContent = isData ? shown : `${mmss(position)} / ${mmss(ed.state.duration)}`;
        range.setAttribute('aria-valuetext', isData ? (bundleMode ? shown : `Year ${Math.round(position)}`) : `${plainSecs(position)} seconds of ${plainSecs(ed.state.duration)}`); paintHead();
        if (whyOn && whyState === 'ready') { const c = WHY.clipAt(whyReport, position), n = c ? c.n : null; if (n !== whyNowN) paintWhy(); } };      // the panel is redrawn only when the clip at the playhead changes
      const paintPreview = () => (isData ? drawData() : hostPreview ? drawHost() : drawClips());
      const endDrag = () => { if (!dragging) return; dragging = false; if (bundleMode && bundleState === 'ready') paintPreview(); };
      range.addEventListener('pointerdown', () => { dragging = true; }); range.addEventListener('keydown', () => { dragging = true; }); range.addEventListener('keyup', endDrag); range.addEventListener('change', endDrag); range.addEventListener('blur', endDrag);
      window.addEventListener('pointerup', endDrag); window.addEventListener('pointercancel', endDrag);
      // Video-editor keys on the slider: Space or K play and pause, Shift+arrows or J and L jump a tenth of the film (assets/app-editor-timeline.js keyTarget).
      range.addEventListener('keydown', ev => {
        const kt = window.ryagramEditorTimeline && window.ryagramEditorTimeline.keyTarget(ev, { value: Number(range.value), min: Number(range.min), max: Number(range.max), step: Number(range.step) || 1 });
        if (!kt) return;
        ev.preventDefault();
        if (kt.toggle) { playBtn.click(); return; }
        stopPlay(); range.value = String(kt.value); range.dispatchEvent(new Event('input', { bubbles: true }));
      });
      range.addEventListener('input', () => setPos(bundleMode ? (tl ? tl.seconds(Number(range.value)) : 0) : isData ? Number(range.value) : Number(range.value) / 10));
      const playBtn = btn('Play', 'secondary', () => {
        if (timer) { stopPlay(); return; }
        playBtn.textContent = 'Pause';
        if (bundleMode) {                                                       // one frame per tick at the film's own frame rate (capped at 12 a second so a slow phone keeps up)
          if (!tl) return;
          const ms = Math.max(1000 / 12, 1000 / tl.fps);
          timer = setInterval(() => { const f = tl.frame(position) + 1; setPos(tl.seconds(f >= tl.frames ? 0 : f)); range.value = String(tl.frame(position)); }, ms);
          return;
        }
        timer = setInterval(() => { const step = isData ? 0.25 : 0.1, max = isData ? LAST : ed.state.duration; if (position + step > max) { setPos(isData ? FIRST : 0); } else setPos(position + step); range.value = String(isData ? position : Math.round(position * 10)); }, isData ? 60 : 100);
      });
      let timer = null;
      const stopPlay = () => { const was = !!timer; if (timer) clearInterval(timer); timer = null; playBtn.textContent = 'Play'; if (was && bundleMode && bundleState === 'ready') paintPreview(); };
      onStop(stopPlay);
      const scrub = h('div', { class: 'le-scrub' }, playBtn, range, posText);
      // The film strip (tiles, ruler, playhead) under the stand-in data editor; a film with real drawing data keeps its own slider until the strip can draw its pictures (assets/app-editor-timeline.js).
      const TLM = window.ryagramEditorTimeline;
      // The film's REAL frames (assets/app-editor-film.js): only when the page has a film API for this project (CONNECT's request_film_bundle on the live site, a fixture in the tests) and the editor is the
      // website's own stand-in data editor. Then the picture, slider, ruler and film lane are the film's; without one nothing here changes.
      const filmReady = isData && !bundleMode && !host && TLM && window.ryagramEditorFilm && window.ryagramEditorFrames;
      const filmApi = filmReady && typeof window.ryagramFilmApi === 'function' ? window.ryagramFilmApi(routeProject || null)
        : filmReady && routeProject && !window.ryagramMock && data && typeof data.filmApi === 'function' && window.ryagramFilmGlue && window.ryagramFilmApiTools ? data.filmApi(routeProject) : null;
      let destroyedEditor = false; onStop(() => { destroyedEditor = true; });
      const filmEd = filmApi ? window.ryagramEditorFilm.mount({ h, api: filmApi, onStop }) : null;
      if (filmEd) filmEd.el.hidden = true;                                       // the stand-in stays on screen until the film's own plan and first window have really opened
      let stripMax = TLM ? TLM.maxTilesFor(window.innerWidth) : 12;
      const makeStrip = () => (isData && !bundleMode && TLM ? TLM.build({ first: FIRST, last: LAST, max: stripMax, h, get: () => ({ min: FIRST, max: LAST, step: 1, value: position }),
        seek: v => { stopPlay(); range.value = String(v); range.dispatchEvent(new Event('input', { bubbles: true })); } }) : null);
      let strip = makeStrip();
      const stripHolder = h('div', { class: 'le-tl-holder' }, strip ? strip.el : null);
      // Rotating a phone or widening the panel changes how many tiles fit: rebuild the strip when the width crosses a tile-count breakpoint (GEO's LOW, 08:13).
      const onResize = () => {
        const next = TLM ? TLM.maxTilesFor(window.innerWidth) : stripMax;
        if (!strip || next === stripMax) return;
        stripMax = next; strip = makeStrip(); stripHolder.replaceChildren(strip.el); strip.paint(position);
      };
      window.addEventListener('resize', onResize); onStop(() => window.removeEventListener('resize', onResize));
      const ticks = isData ? h('div', { class: bundleMode ? 'le-ticks' : 'le-ticks le-ticks-flat', 'aria-hidden': 'true' }, bundleMode ? [] : YEARS.map(y => h('span', {}, String(y)))) : null;      // the stand-in's years have no position of their own: they sit in a row, not piled at the left

      // ---- the controls
      const pill = h('span', { class: 'le-pill' });
      let histBusy = false;
      const commitOpen = () => !renderBox.hidden;                                  // the 'What will render' panel: no undo or redo behind it
      const histRun = async fn => { if (histBusy || commitOpen() || locked) return; histBusy = true; paint(); try { stopPlay(); await fn(); saved = false; } catch (e) { say('Could not undo. Try again.'); } finally { histBusy = false; paint(); } };
      const undoBtn = btn('Undo', 'secondary', () => histRun(async () => { if (draft) { const r = await draft.undo(); say(r.ok ? (r.note || 'Undone.') : (r.reason || '')); } else { ed.undo(); say('Undone.'); } }));
      const redoBtn = btn('Redo', 'secondary', () => histRun(async () => { if (draft) { const r = await draft.redo(); say(r.ok ? 'Redone.' : (r.reason || '')); } else { const r = ed.redoStep(); say(r.ok ? 'Redone.' : (r.reason || '')); } }));
      const revertBtn = btn('Revert', 'secondary', () => { if (histBusy || commitOpen()) return; ed.revert(); saved = true; say('Back to the last save.'); paint(); });
      const saveBtn = btn('Save', 'secondary', () => { ed.base = ed.state; ed.log = []; ed.redo = []; saved = true; say(realFilm ? 'Your changes are already kept in this film’s draft.' : 'Saved as this film’s working version (mock: nothing is stored yet).'); paint(); });
      const aiBtn = btn('Ask my AI', 'secondary', () => { aiBox.hidden = !aiBox.hidden; if (!aiBox.hidden) { paintChips(); note.focus(); } }, { class: 'button secondary le-ai-btn' });
      // The shortcuts list (?): only keys that exist. Undo and redo work anywhere on the page except while typing in a field.
      const shortcutsBox = h('div', { class: 'le-keys', role: 'region', 'aria-label': 'Keyboard shortcuts', hidden: true });
      shortcutsBox.append(h('h2', {}, 'Shortcuts'), h('ul', {},
        h('li', {}, h('kbd', {}, 'Ctrl+Z'), ' undo'), h('li', {}, h('kbd', {}, 'Ctrl+Y'), ' or ', h('kbd', {}, 'Ctrl+Shift+Z'), ' redo (on a Mac, Cmd instead of Ctrl)'),
        h('li', {}, 'On the picture slider: ', h('kbd', {}, 'Space'), ' or ', h('kbd', {}, 'K'), ' play and pause; ', h('kbd', {}, '←'), ' ', h('kbd', {}, '→'), ' one step; ', h('kbd', {}, 'Shift'), ' with an arrow, or ', h('kbd', {}, 'J'), ' ', h('kbd', {}, 'L'), ', a tenth of the film'),
        h('li', {}, 'In Pro: ', h('kbd', {}, 'J'), ' ', h('kbd', {}, 'K'), ' ', h('kbd', {}, 'L'), ' shuttle; ', h('kbd', {}, ','), ' ', h('kbd', {}, '.'), ' one frame; ', h('kbd', {}, '['), ' ', h('kbd', {}, ']'), ' previous or next cut or marker; ', h('kbd', {}, 'M'), ' add a marker; ', h('kbd', {}, 'S'), ' split a clip (clip films)'),
        h('li', {}, h('kbd', {}, '?'), ' shows or hides this list')));
      const shortcutsBtn = btn('Shortcuts', 'secondary small le-keys-btn', () => { shortcutsBox.hidden = !shortcutsBox.hidden; shortcutsBtn.setAttribute('aria-expanded', String(!shortcutsBox.hidden)); }, { 'aria-label': 'Keyboard shortcuts (?)', 'aria-expanded': 'false' });
      const typingIn = el => el && (el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || (el.tagName === 'INPUT' && !['range', 'button', 'checkbox', 'radio', 'color'].includes(el.type)) || el.isContentEditable);
      const onEditorKey = ev => {
        if (typingIn(ev.target) || ev.altKey) return;
        const mod = ev.ctrlKey || ev.metaKey, k = String(ev.key).toLowerCase();
        if (mod && (k === 'z' || k === 'y') && (ev.repeat || histBusy || commitOpen() || locked)) { ev.preventDefault(); return; }
        if (mod && k === 'z' && !ev.shiftKey) { if (!undoBtn.disabled) { ev.preventDefault(); undoBtn.click(); } }
        else if (mod && (k === 'y' || (k === 'z' && ev.shiftKey))) { if (!redoBtn.disabled) { ev.preventDefault(); redoBtn.click(); } }
        else if (!mod && ev.key === '?') { ev.preventDefault(); shortcutsBtn.click(); }
      };
      document.addEventListener('keydown', onEditorKey); onStop(() => document.removeEventListener('keydown', onEditorKey));
      const finalBtn = btn(isData ? 'Render final film' : 'Build final film', 'primary', () => { stopPlay(); showCommit(); });
      const renderBox = h('div', { class: 'le-render', hidden: true });
      let locked = false;                                                       // locked: a render is using what was committed
      // What will render, in words (the look values or the clip list), then Start. Starting commits the draft (today's save and checks), then starts the job.
      function committedWords() {
        if (bundleMode) { const rows = DD.rowsFor(RL, bundle).filter(([k]) => ed.state.look[k] !== undefined); return rows.length ? ['The look you can see:', ...rows.map(([k, l]) => `${l}: ${ed.state.look[k]}`)] : ['The film\u2019s own look: nothing changed.']; }
        if (isData) { const rows = LOOK_ROWS.filter(([k]) => ed.state.look[k] !== undefined).concat(realFilm ? [['sequence.theme', 'Theme'], ['state.outline_width', 'Border width'], ['choropleth.low', 'Low colour'], ['choropleth.high', 'High colour']].filter(([k]) => ed.state.look[k] !== undefined) : []); return rows.length ? ['The look you can see:', ...rows.map(([k, l]) => `${l} ${ed.state.look[k]}`)] : ['The film’s own look: nothing changed.']; }
        const vids = ed.state.clips.filter(c => c.track === 'video');
        return [`${vids.length} video clips in this order: ${vids.map(c => c.label).join(', ')}.`, `${ed.state.clips.length - vids.length} pictures, text lines and music tracks, ${mmss(ed.state.duration)} long.`];
      }
      const closeRender = () => { renderBox.hidden = true; renderBox.replaceChildren(); if (typeof paint === 'function') paint(); };
      // Which render path is real HERE: the person's own computer (host.render), or nothing yet. startJob() below is a MADE-UP job (2,820 invented frames, then 'Your film is ready'): it runs ONLY in mock mode
      // (the test mock, ?mock on localhost), never for a real account on the website (WEB dead-end sweep row 4, 11-21). With no real path the panel says so in plain words and offers no Start button.
      const renderPath = () => (host && typeof host.render === 'function' ? 'host' : window.ryagramMock ? 'mock' : null);
      const NOT_IN_FILM = 'Changes made here are part of your film. The contact sheet, the preview and the final film made from the film’s page all carry them.';       // DRAFT FOR RYAN (RENDERER 12-18: true since migration 20261218000100)
      const NOT_IN_FILM_HEAD = 'Your changes (used when the film is made)';       // DRAFT FOR RYAN (RENDERER 12-18)
      const RENDER_SOON = 'Rendering the final film from here is coming soon. For now, make it from the film’s page.';       // DRAFT FOR RYAN (WEB 11-21)
      function showCommit() {
        const path = renderPath();
        renderBox.hidden = false;
        renderBox.replaceChildren(h('h2', {}, path ? 'What will render' : NOT_IN_FILM_HEAD), h('p', { class: 'meta', id: 'le-render-draft-note' }, path ? 'This exact draft is what the final film is made from. Nothing is added and nothing is dropped.' : NOT_IN_FILM),
          h('ul', {}, committedWords().map(t => h('li', {}, t))),
          ...(path ? [] : [h('p', { class: 'form-note', id: 'le-render-soon', role: 'status' }, RENDER_SOON)]),
          h('div', { class: 'le-actions' }, ...(path === 'host' ? [btn('Start the render', 'primary', startHostBuild)] : path === 'mock' ? [btn('Start the render', 'primary', startJob)] : []), btn(path ? 'Not yet' : 'Close', 'secondary', closeRender)));
        renderBox.querySelector('button').focus();
        if (typeof paint === 'function') paint();                           // Undo and Redo go grey behind this panel
      }
      // On the person's own computer the maker builds the film itself (POST /api/live/render, one at a time) and answers when it is made: there is no job row and no per-frame numbers to
      // read, so the panel says what is happening and how long it has been, and never invents a percentage or a time left.
      async function startHostBuild() {
        locked = true; saved = true; ed.base = ed.state; ed.log = []; ed.redo = [];
        const t0 = Date.now();
        const head = h('p', { class: 'le-prog-head', role: 'status' }, 'Building your film on this computer.');
        const sub = h('p', { class: 'meta' }, 'This can take a few minutes. It is made here; nothing is sent anywhere. Keep this window open.');
        const clock = h('p', { class: 'meta' }, 'Working for 0:00');
        const result = h('p', { class: 'form-note', role: 'status' });
        renderBox.hidden = false;
        renderBox.replaceChildren(h('h2', {}, 'Building your film'), h('p', { class: 'meta' }, 'What you committed is what is built.'), head, sub, clock, result);
        paint();
        const tick = setInterval(() => { const s = Math.floor((Date.now() - t0) / 1000); clock.textContent = `Working for ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; }, 1000);
        onStop(() => clearInterval(tick));
        let r;
        try { r = await host.render(); } catch (e) { r = { error: 'The Ryagram app on this computer did not answer. Is it still open?' }; }
        clearInterval(tick);
        locked = false;
        const words = t => String((t && (t.message || t.error)) || '').replace(/[\u0000-\u001f<>]/g, ' ').slice(0, 400);
        if (r && !r.error) { head.textContent = 'Your film is ready.'; result.textContent = [words(r), r.film ? `File: ${String(r.film).replace(/[^A-Za-z0-9 ._()-]/g, '').slice(0, 120)}` : ''].filter(Boolean).join(' '); }
        else { head.textContent = 'The film could not be built.'; result.textContent = `${words(r)} Your edit is as you left it; you can change it and try again.`; }
        renderBox.append(h('div', { class: 'le-actions' }, btn('Close', 'secondary', closeRender)));
        paint();
      }
      // The progress panel. Mock: a fake job walks through drawing, encoding and the checks; the real one reads jobs.progress_detail (the same fields).
      function startJob() {
        const PR = window.ryagramEditorProgress, tracker = new PR.Tracker();
        locked = true; saved = true; ed.base = ed.state; ed.log = []; ed.redo = [];
        const t0 = Date.now(); let skew = 0, frozen = false, lastReading = null;
        const bar = h('div', { class: 'le-meter', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-label': 'The render, whole job' });
        const fill = h('i', {});
        bar.append(fill);
        const head = h('p', { class: 'le-prog-head' }), eta = h('p', { class: 'meta' }), then = h('p', { class: 'meta' }), quiet = h('p', { class: 'le-warn', role: 'status', hidden: true });
        const stillsRow = h('div', { class: 'le-stills', role: 'list', 'aria-label': 'Pictures from the film so far' });
        const cancel = btn('Cancel', 'secondary', () => end('cancelled'));
        const mock = window.ryagramMock ? h('p', { class: 'meta' }, btn('(mock) go quiet for 3 minutes', 'secondary', () => { skew += 180000; frozen = true; tick(); })) : null;
        renderBox.hidden = false;
        renderBox.replaceChildren(h('h2', {}, isData ? 'Rendering your film' : 'Building your film'), h('p', { class: 'meta' }, 'What you committed is what renders.'), head, bar, eta, then, quiet, stillsRow, h('div', { class: 'le-actions' }, cancel), mock);
        // the fake worker: 2,820 frames over about 9 s, then encoding, then the checks; no time left until it has a rate
        const reading = () => {
          const sec = (Date.now() - t0) / 1000;
          if (sec < 9) { const n = Math.floor(sec / 0.9); return { stage: 'drawing', done: Math.round(2820 * sec / 9), total: 2820, unit: 'frames', eta_s: sec < 1.5 ? null : (9 - sec) * 40, eta_is_a_guess: true, total_is_provisional: false,
            stills: Array.from({ length: n }, (_, i) => ({ id: i + 1, label: `Year ${1985 + Math.round((i + 1) * 2.5)}` })) }; }
          if (sec < 11) return { stage: 'encoding', done: Math.round((sec - 9) * 50), total: 100, unit: 'frames', eta_s: 8, eta_is_a_guess: true };
          if (sec < 12.5) return { stage: 'checking', done: Math.round((sec - 11) * 2), total: 3, unit: 'checks', eta_s: 3, eta_is_a_guess: true };
          return null;
        };
        let jobTimer = null;
        function draw(v) {
          head.textContent = v.headline;
          fill.style.width = `${Math.round(v.fraction * 100)}%`;
          bar.setAttribute('aria-valuenow', String(Math.round(v.fraction * 100)));
          bar.setAttribute('aria-valuetext', v.headline);
          eta.textContent = v.state === 'running' ? v.eta : (v.then || '');
          then.textContent = v.state === 'running' ? (v.then || '') : '';
          quiet.hidden = !v.stalled;
          quiet.textContent = v.stalledText || '';
          if (v.state === 'running' && v.stills && v.stills.length !== stillsRow.childElementCount) stillsRow.replaceChildren(...v.stills.map(s => h('div', { class: 'le-still', role: 'listitem' }, h('span', {}, s.label || `Picture ${s.id}`))));
        }
        function end(state) {
          clearInterval(jobTimer);
          tracker.finish(state);
          draw(tracker.view(null, Date.now()));
          locked = false;
          paint();
          cancel.disabled = true;
          renderBox.append(h('div', { class: 'le-actions' }, btn('Close', 'secondary', closeRender)));
        }
        function tick() {
          const r = frozen ? lastReading : reading();
          if (r === null && !frozen) { end('complete'); return; }
          if (!frozen) lastReading = r;
          draw(tracker.feed(r, Date.now() + skew));
        }
        jobTimer = setInterval(tick, 400);
        onStop(() => clearInterval(jobTimer));
        tick();
        paint();
        cancel.focus();
      }

      const banner = h('div', { class: 'le-banner', role: 'status', hidden: true });
      const warns = h('div', { class: 'le-warns' });

      // ---- Ask my AI: a note, then the person's own AI in a NEW chat (no server; the note travels as plain text in the address)
      const note = h('textarea', { id: 'le-note', rows: 3, maxlength: 300, 'aria-label': 'What should your AI change?' });
      const aiLinks = h('div', { class: 'le-ai-links' });
      // names the film (the project id, when it is a plain id, and the title) so the AI does not have to guess which project's editor is open (CONNECT 12:44)
      const aiFilm = () => (typeof project === 'string' && /^[0-9A-Za-z-]{8,64}$/.test(project) ? ` The film is project ${project}${host && host.title ? ` ("${E.cleanText(String(host.title)).slice(0, 60)}")` : ''}.` : '');
      const aiLine = () => `I am editing my Ryagram film and want you to change it.${aiFilm()} My note: ${E.cleanText(note.value) || 'make it clearer'}. Use the Ryagram connector. Read my open editor draft first and change only the draft. Do not render, save or spend credits.`;
      const aiChips = h('div', { class: 'le-ai-chips', 'aria-label': 'Things you can ask for' });
      const aiWait = h('p', { class: 'meta le-ai-wait', role: 'status', 'aria-live': 'polite', hidden: true });
      const paintAiWait = (late) => { aiWait.hidden = !askedAt; aiWait.textContent = !askedAt ? '' : late ? 'Nothing has changed yet. Your AI may still be reading the draft, or it may have asked you something in its own chat.' : 'Sent. Waiting for your AI. When it changes the draft, the changes appear here within a few seconds and you can undo them.'; };
      const markAsked = () => { askedAt = Date.now(); clearTimeout(askTimer); paintAiWait(false); askTimer = setTimeout(() => { if (askedAt) paintAiWait(true); }, 90000); };
      const aiBox = h('div', { class: 'le-ai', hidden: true }, h('label', { for: 'le-note' }, 'What should your AI change?'), note, aiChips, aiLinks, aiWait,
        h('p', { class: 'meta' }, 'It opens a new chat in your own Claude or ChatGPT with this ready. Your AI can change the draft you see here; it cannot render, save, publish or spend credits.'));
      const paintAiLinks = () => {
        const S = window.ryagramStart, line = aiLine();
        aiLinks.replaceChildren(...['claude', 'chatgpt'].filter(() => S && S.chatUrl && S.APPS).map(app => { const u = S && S.chatUrl ? S.chatUrl(app, line) : null; return u ? h('a', { class: 'button secondary', href: u, target: '_blank', rel: 'noopener noreferrer', onclick: markAsked }, S.APPS[app].label) : null; }),
          btn('Copy', 'secondary', async () => { try { await navigator.clipboard.writeText(line); markAsked(); say('Copied. Paste it into your AI.'); } catch { say('Could not copy. Select the note and copy it by hand.'); } }));
      };
      note.addEventListener('input', paintAiLinks);
      const paintChips = () => { const s = bundleMode && bundle && DD.suggestions ? DD.suggestions(RL, bundle) : []; aiChips.replaceChildren(...s.map(t => btn(t, 'secondary', () => { note.value = t; paintAiLinks(); note.focus(); }, { class: 'button secondary small le-chip' }))); };
      const mockAi = window.ryagramMock ? btn('(mock) my AI changes the line colour', 'secondary', async () => {
        if (draft && window.ryagramMockEditor) {                                  // the person's AI, through the connector: onto the shared draft; this page sees it on its next look
          const aiOp = isData ? { op: 'set_look', key: 'network.color', value: '#ff9f6b' } : { op: 'set_clip_text', id: 't1', text: 'Changed by my AI' };
          const r = window.ryagramMockEditor.ai.apply(project, kind, draft.revision, [aiOp], 'Claude');
          say(r.error ? r.error.message : '');
          return;
        }
        const r = ed.receive([{ op: 'set_look', key: 'network.color', value: '#ff9f6b' }], ed.revision);
        say(r.ok ? '' : r.reason === 'stale' ? 'Your AI changed this just now. Try again.' : r.reason); saved = false; paint();
      }, { class: 'button secondary le-mock' }) : null;

      // ---- the look panel (data films)
      const lookPanel = h('section', { class: 'le-panel', 'aria-labelledby': 'le-look-h' });
      // Bundle mode: the rows the engine's drawer honours (it names the ones it does not), the six presets, and the keys still waiting for the worker. A colour dragged in a chooser
      // is only previewed; releasing it makes the op. Nothing here uses credits: 'Render final film' is the only button that does.
      // ---- Colour tools (WEB 11-27): a Background choice and "Use the film's own colours", made ONLY of ops the core already has (set_look page.background, unset_look). They never touch data, only colours.
      const BACKGROUNDS = [['Black', '#000000'], ['Dark', '#0d0d11'], ['White', '#ffffff']];
      const COLOUR_KEYS = ['network.color', 'network.base_color', 'network.context_color', 'state.fill', 'page.background', 'choropleth.low', 'choropleth.high'];
      function colourTools(keys) {
        const cur = ed.state.look['page.background'], out = [];
        if (keys.includes('page.background')) {
          out.push(h('div', { class: 'le-group', role: 'group', 'aria-labelledby': 'le-bg-h' }, h('h3', { id: 'le-bg-h' }, 'Background'),
            h('div', { class: 'le-bgchoices' }, BACKGROUNDS.map(([label, hex]) => btn(label, 'secondary', () => { if (cur === hex) { say('That background is already chosen.'); return; } apply({ op: 'set_look', key: 'page.background', value: hex }); }, { 'aria-pressed': cur === hex ? 'true' : 'false', 'data-bg': hex, disabled: locked }))),
            h('p', { class: 'meta' }, 'Only the page colour changes. Your data does not. Undo takes it back.')));
        }
        const set = COLOUR_KEYS.filter(k => keys.includes(k) && ed.state.look[k] !== undefined);
        out.push(h('div', { class: 'le-group', role: 'group', 'aria-labelledby': 'le-pal-h' }, h('h3', { id: 'le-pal-h' }, 'Colour palette'),
          btn('Use the film’s own colours', 'secondary', async () => { if (await applyMany(set.map(key => ({ op: 'unset_look', key })), true)) say('The film’s own colours are back. Undo takes your colours back.'); }, { 'data-reset-colours': '1', disabled: locked || set.length === 0 })));
        return out;
      }
      // ---- Film controls (RENDERER 12-15, Ryan's editor suite): layers, motion and titles, in the SAME Look panel, made only of set_look / unset_look (the ops the person's AI has too, through set_look).
      // Each row is a key the draft accepts (edit_look_keys) and a field the worker's story schema has; none touches the data. The map picture changes at once for borders and glow; the rest are saved in the
      // draft and the still picture cannot show them, which each row says. Place names and the colour key have no setting in the worker yet, so they are named, not offered.
      function filmControls() {
        if (!DD.FILM_ROWS) return [];
        const touched = new Set(ed.aiTouched()), look = ed.state.look;
        const mark = key => (touched.has('look:' + key) ? h('span', { class: 'le-aimark' }, ' \u00b7 by your AI') : null);
        const note = r => (r.where === 'glow' ? 'The picture changes when this film has a glow; the sketch above does not show it.' : 'Saved in your draft. The still picture cannot show this one; see the sketch above.');
        const rows = DD.FILM_ROWS.map(r => {
          const id = `le-film-${r.key.replace(/\./g, '-')}`;
          if (r.kind === 'toggle') {                                                // a layer is either the film's own or hidden by the person: only "hidden" is ever saved, and a click on it puts the film's own back
            const hidden = !DD.toggleOn(r, look);
            const b = btn(hidden ? 'Hidden. Show again' : 'Hide', 'secondary', () => apply(hidden ? { op: 'unset_look', key: r.key } : { op: 'set_look', key: r.key, value: r.off }), { id, 'aria-pressed': String(hidden), 'aria-label': `${r.label}: ${hidden ? 'hidden, press to show it again' : 'press to hide it'}`, disabled: locked });
            return h('div', { class: 'le-row le-row-has-note', 'data-key': r.key }, h('label', { for: id }, r.label, mark(r.key)), b, h('span', { class: 'meta' }, `${hidden ? 'Hidden by you.' : 'Not changed: the film\u2019s own.'} ${note(r)}`));
          }
          if (r.kind === 'choice') {
            const sel = h('select', { id, disabled: locked }, [['', 'The film\u2019s own'], ...r.choices].map(([v, t]) => h('option', { value: v }, t)));
            sel.value = look[r.key] !== undefined ? look[r.key] : '';
            sel.addEventListener('change', () => apply(sel.value === '' ? { op: 'unset_look', key: r.key } : { op: 'set_look', key: r.key, value: sel.value }));
            return h('div', { class: 'le-row le-row-has-note', 'data-key': r.key }, h('label', { for: id }, r.label, mark(r.key)), sel, h('span', { class: 'meta' }, note(r)));
          }
          const n = h('input', { type: 'number', id, min: String(r.min), max: String(r.max), step: String(r.step), placeholder: 'the film\u2019s own', value: look[r.key] !== undefined ? String(look[r.key]) : '', disabled: locked });
          n.addEventListener('change', () => {
            const raw = String(n.value).trim(), v = Number(raw), good = ed.state.look[r.key];
            if (raw === '') { apply({ op: 'unset_look', key: r.key }); return; }
            if (Number.isFinite(v) && v >= r.min && v <= r.max) { apply({ op: 'set_look', key: r.key, value: v }); return; }
            n.value = good !== undefined ? String(good) : ''; say(`${r.label} is from ${r.min} to ${r.max}.`);
          });
          return h('div', { class: 'le-row le-row-has-note', 'data-key': r.key }, h('label', { for: id }, r.label, mark(r.key)), n, h('span', { class: 'meta' }, `From ${r.min} to ${r.max}. ${note(r)}`));
        });
        // The live play (RENDERER 12-18): the opening title card fades in where the title is set, holds, then turns into the map scene over the transition seconds; it plays by itself once after a motion or title change.
        // Drawn with plain boxes from the same numbers the film is made from (DD.motionAt); never your data or your film. Reduced motion keeps it still and shows the end of the change.
        const sk = DD.sketchOf(look), still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        const page = look['page.background'] || (look['sequence.theme'] === 'light' ? '#ffffff' : '#14141a'), ink = look['sequence.theme'] === 'light' ? '#14141a' : '#f2f2ef';
        const lo = look['choropleth.low'] || '#2b4a7a', hi = look['choropleth.high'] || '#f0c23a';
        const stage = h('div', { class: 'le-sketch', role: 'img', 'aria-label': `Sketch only, not your film. Opening title: ${sk.align === 'left' ? 'on the left' : 'in the centre'}, fading in over ${sk.titleFade} seconds. Then the scene change: ${sk.kind === 'cut' ? 'a cut' : `${sk.kind === 'fade' ? 'a fade through black' : 'a crossfade'} over ${sk.seconds} seconds`}.` },
          h('div', { class: 'le-sk-b' }, 'Your map'), h('div', { class: 'le-sk-a' }), h('div', { class: `le-sk-t le-sk-${sk.align}` }, 'Title'));
        const [sB, sA, sT] = stage.children, clock = h('span', { class: 'meta le-sk-clock', 'aria-live': 'off' }, '');
        sA.style.background = page; sT.style.color = ink; sB.style.background = `linear-gradient(90deg, ${lo}, ${hi})`; sB.style.color = '#fff';
        stage.dataset.kind = sk.kind; const plan = DD.motionPlan(sk);
        const show = t => { const m = DD.motionAt(sk, t); sB.style.opacity = String(m.b); sA.style.opacity = String(m.a); sT.style.opacity = String(m.title); clock.textContent = `${t.toFixed(1)} s of ${plan.total.toFixed(1)} s: ${m.phase}`; stage.dataset.phase = m.phase; return m; };
        let raf = 0;
        if (stopLastSketch) stopLastSketch();
        const stopSketch = () => { if (raf) cancelAnimationFrame(raf); raf = 0; }; stopLastSketch = stopSketch;
        const run = (t0, key) => { stopSketch(); motionRun = { t0, key }; stage.classList.add('le-sk-go'); const step = now => { const t = Math.min(plan.total, (now - t0) / 1000); show(t); raf = t < plan.total ? requestAnimationFrame(step) : 0; }; raf = requestAnimationFrame(step); };
        const play = () => { stopSketch(); if (still) { show(plan.total); return; } run(performance.now(), JSON.stringify(sk)); };
        show(0); stage.sketchPlay = play; stage.sketchShow = show;
        const key = JSON.stringify(sk); if (still) show(lastMotion === null ? 0 : plan.total); else if (motionRun && motionRun.key === key && performance.now() - motionRun.t0 < plan.total * 1000) run(motionRun.t0, key); else if (lastMotion !== null && lastMotion !== key) play(); lastMotion = key;   // a change to the motion or the title plays once; the first paint of the panel stays still
        const sketch = h('div', { class: 'le-sketch-box' }, h('h3', {}, 'Play the opening and a scene change'), stage, clock,
          btn('Play', 'secondary small', play, { id: 'le-sk-play', 'aria-label': 'Play the opening title and one scene change' }),
          h('p', { class: 'meta' }, still ? 'Your device asks for less motion, so the play stays still and shows the end of the scene change.' : 'A sketch, not your film. It shows the title place and fade and the scene change speed you chose, and plays again whenever you change them. The map is only a colour band.'));
        const group = name => [h('h3', {}, name), ...DD.FILM_ROWS.map((r, i) => (r.group === name ? rows[i] : null)).filter(Boolean)];
        return [h('div', { class: 'le-film-controls', role: 'group', 'aria-label': 'Layers, motion and titles' }, sketch, ...group('Layers'), ...group('Motion'), ...group('Titles'),
          ...DD.FILM_WAITING.map(w => h('div', { class: 'le-row le-waiting' }, h('span', {}, w), h('span', { class: 'meta' }, 'waiting for the engine'))),
          h('p', { class: 'meta' }, 'None of these change your data. Undo takes any of them back.'))];
      }
      function paintBundleLook() {
        const touched = new Set(ed.aiTouched()), look = ed.state.look, dflt = DD.defaults(bundle, look), cur = DD.presetOf(look, bundle);
        const rows = DD.rowsFor(RL, bundle).map(([key, label, kind]) => {
          const id = `le-look-${key}`, val = look[key] !== undefined ? look[key] : dflt[key], mark = touched.has('look:' + key) ? h('span', { class: 'le-aimark' }, ' \u00b7 by your AI') : null;
          if (kind === 'theme') {
            const sel = h('select', { id, disabled: locked }, [['dark', 'Dark'], ['light', 'Light']].map(([v, w]) => h('option', { value: v, selected: val === v }, w)));
            sel.addEventListener('change', () => apply({ op: 'set_look', key, value: sel.value }));
            return h('div', { class: 'le-row' }, h('label', { for: id }, label, mark), sel);
          }
          if (kind === 'number') {
            const n = h('input', { type: 'number', id, min: '0', max: '4', step: '0.5', value: val, disabled: locked });
            n.addEventListener('change', () => apply({ op: 'set_look', key, value: Number(n.value) }));
            return h('div', { class: 'le-row' }, h('label', { for: id }, label, mark), n);
          }
          const input = h('input', { type: 'color', value: val, id, 'aria-label': label, disabled: locked });
          input.addEventListener('input', () => { preview = { [key]: input.value }; paintPreview(); });
          input.addEventListener('change', () => { preview = null; apply({ op: 'set_look', key, value: input.value }); });
          return h('div', { class: 'le-row' }, h('label', { for: id }, label, mark), input);
        });
        const presetRows = DD.PRESETS.map(p => {
          const on = cur && cur.id === p.id, notes = DD.cautions(p, bundle);
          return h('li', { class: `le-preset${on ? ' le-on' : ''}` },
            btn(p.label, 'secondary', async () => { const ops = DD.presetOps(p, ed.state.look, bundle); if (!ops.length) { say(DD.noRamp(bundle) && DD.presetOps(p, {}, null).length ? `${p.label} changes only the low and high colours, which this film does not use.` : `${p.label} is already applied.`); return; } if (await applyMany(ops, true)) say(`${p.label} is applied. Undo takes it back.`); }, { 'aria-pressed': on ? 'true' : 'false', 'data-preset': p.id, disabled: locked }),
            h('span', { class: 'meta' }, ` ${p.blurb}`), ...notes.map(t => h('span', { class: 'le-warn le-cau' }, t)));
        });
        lookPanel.replaceChildren(h('h2', { id: 'le-look-h' }, 'Look'),
          h('h3', {}, 'Ready-made looks'), h('ul', { class: 'le-presets' }, presetRows),
          h('p', { class: 'meta' }, 'A ready-made look sets the colours below; its middle colour waits for the worker and is not shown until it can be saved.'),
          ...(DD.isBars(bundle) ? [h('div', { class: 'le-bands', 'data-key': 'bars' }, h('p', { class: 'meta' }, `This film is a bar race. Its bars have one colour, so there are no low and high colours; the page colour${DD.hasLight(bundle) ? ' and the theme' : ''} work. Changing the bar colour waits for the worker.`),
            DD.barsPartial(bundle) ? h('p', { class: 'meta' }, `This preview holds only the first ${Math.round(bundle.frames / bundle.fps * 10) / 10} seconds of the film.`) : null)] : []),
          ...(DD.isBanded(bundle) ? [h('div', { class: 'le-bands', 'data-key': 'bands' }, h('p', { class: 'meta' }, DD.hasRamp(bundle) ? 'This film colours its areas in solid bands. The bands follow the low and high colours below; the swatches show the film’s own bands, and the picture shows yours.' : 'This film colours its areas in solid bands, so the low and high colours do not apply. The bands are shown here; changing them waits for the worker, and the moving dots keep their colour.'),
            h('div', { class: 'le-band-row' }, DD.bandColours(bundle).map((c, i) => { const sw = h('span', { class: 'le-swatch', role: 'img', 'aria-label': `Band ${i + 1}: ${c}` }); sw.style.background = c; return sw; })))] : []),
          ...colourTools(DD.rowsFor(RL, bundle).map(r => r[0])), h('h3', {}, 'Colours'), ...rows, ...filmControls(), ...DD.WAITING.map(w => h('div', { class: 'le-row le-waiting' }, h('span', {}, w), h('span', { class: 'meta' }, 'waiting for the worker'))),
          h('p', { class: 'le-free' }, 'Free. Nothing here uses credits. Only the final button does.'));
      }
      // The Look rows a person's own film on the website can really change (WEB 11-20, from ENGINE's LOOK-OPTIONS-1120): every row below is a key the shared draft ACCEPTS (edit_look_keys: sequence.theme, state.outline_width,
      // choropleth.low and .high next to the colour rows above) and the engine honours in the final film. Glow, Metal finish, Middle colour, Marker shape and Labels are NOT here: the draft takes no such key yet (or the engine has none), and a row that cannot take effect is not shown.
      function extraLookRows() {
        const SHOWS_IN_FILM = () => ' Shows in the final film.';
        // Each row says what it is NOT yet: nothing set means the film's OWN value is used (the draft starts empty), so an unset row never reads as the film's own colour or theme (GAMES LOW 2, CC1 MEDIUM 2).
        const touched = new Set(ed.aiTouched());
        const theme = ed.state.look['sequence.theme'], light = theme === 'light';
        const mark = key => (touched.has('look:' + key) ? h('span', { class: 'le-aimark' }, ' · by your AI') : null);
        const back = (key, label) => (ed.state.look[key] !== undefined ? btn('Use the film’s own', 'secondary small', () => apply({ op: 'unset_look', key }), { 'aria-label': `${String(label).replace(/ \(.*$/, '')}: use the film’s own`, disabled: locked }) : null);
        const row = (label, control, note, key) => h('div', { class: note ? 'le-row le-row-has-note' : 'le-row' }, h('label', { for: control.id }, label, key ? mark(key) : null), control, note ? h('span', { class: 'meta le-row-note' }, note) : null, key ? back(key, label) : null);
        const sel = h('select', { id: 'le-look-theme', disabled: locked }, [['', 'The film’s own'], ['dark', 'Dark'], ['light', 'Light']].map(([v, t]) => h('option', { value: v }, t)));
        sel.value = theme || '';
        sel.addEventListener('change', () => apply(sel.value === '' ? { op: 'unset_look', key: 'sequence.theme' } : { op: 'set_look', key: 'sequence.theme', value: sel.value }));
        const bw = ed.state.look['state.outline_width'];
        const num = h('input', { type: 'number', id: 'le-look-border', min: '0', max: '4', step: '0.5', placeholder: 'the film’s own', value: bw !== undefined ? String(bw) : '', disabled: locked });
        num.addEventListener('change', () => {
          const raw = String(num.value).trim(), v = Number(raw), good = ed.state.look['state.outline_width'];
          if (raw !== '' && Number.isFinite(v) && v >= 0 && v <= 4) { apply({ op: 'set_look', key: 'state.outline_width', value: v }); return; }
          num.value = good !== undefined ? String(good) : '';                    // an empty or out-of-range box puts the last good value back and says so (never a '9' left standing over a draft that holds 2)
          if (raw !== '') say('Border width is from 0 to 4.');
        });
        const colour = (key, label, dflt) => {
          const input = h('input', { type: 'color', id: `le-look-${key.replace(/\./g, '-')}`, value: ed.state.look[key] !== undefined ? ed.state.look[key] : dflt, disabled: locked });
          input.addEventListener('change', () => apply({ op: 'set_look', key, value: input.value }));
          return row(label, input, ed.state.look[key] === undefined ? 'Not set: the film’s own colour is used. This swatch is only a starting point.' : null, key);
        };
        return [row('Theme', sel, theme ? 'Dark or light page and text.' : 'Not set: the film’s own theme is used.', 'sequence.theme'),
          row('Border width', num, bw !== undefined ? 'From 0 to 4.' + SHOWS_IN_FILM() : 'From 0 to 4. Not set: the film’s own width is used.' + SHOWS_IN_FILM(), 'state.outline_width'),
          colour('choropleth.low', 'Low colour (flat-colour maps)', light ? '#eef1f6' : '#232838'), colour('choropleth.high', 'High colour (flat-colour maps)', light ? '#16233f' : '#e8eefb'),
          h('p', { class: 'meta le-defaults' }, 'Low and high colour show only on a map drawn in flat colour: a map drawn in textures, a bar race or a living map ignores them, and this page cannot tell which yours is, so a change here may not show in the film. These are saved to your film’s draft.' + (renderPath() ? ' The film above changes when the final film is made.' : ' The final film made from the film’s page does not use them yet.'))];
      }
      function paintLook() {
        if (bundleMode) { paintBundleLook(); return; }
        const touched = new Set(ed.aiTouched());
        lookPanel.replaceChildren(h('h2', { id: 'le-look-h' }, 'Look'),
          ...colourTools(LOOK_ROWS.map(r => r[0])), h('h3', {}, 'Colours'),
          ...LOOK_ROWS.map(([key, label]) => {
            const input = h('input', { type: 'color', value: ed.state.look[key] !== undefined ? ed.state.look[key] : DATA_BASE().look[key], id: `le-look-${key}`, 'aria-label': label, disabled: locked });
            input.addEventListener('input', () => { preview = { [key]: input.value }; paintPreview(); });
            input.addEventListener('change', () => { preview = null; apply({ op: 'set_look', key, value: input.value }); });
            return h('div', { class: 'le-row' }, h('label', { for: input.id }, label, touched.has('look:' + key) ? h('span', { class: 'le-aimark' }, ' · by your AI') : null), input);
          }),
          ...(LOOK_ROWS.some(([k]) => ed.state.look[k] === undefined) ? [h('p', { class: 'meta le-defaults' }, lookNote("A colour this film has not changed is shown in the editor's own starting colour. The film's own colours are not shown here yet."))] : []),
          ...(realFilm ? extraLookRows() : WAITING.map(w => h('div', { class: 'le-row le-waiting' }, h('span', {}, w), h('span', { class: 'meta' }, 'waiting for the engine')))), ...filmControls(),
          h('p', { class: 'le-free' }, 'Free. Nothing here uses credits. Only the final button does.'));
      }

      // ---- the tracks (compilation): lanes on a wide screen, a list on a phone; both from the same state, both make the same ops
      const open = track => !ed.state.lanes || ed.state.lanes.includes(track);          // the lanes the maker can build today (the track summary says); the others are shown, not editable
      const lanes = h('div', { class: 'le-lanes', role: 'group', 'aria-label': 'Tracks' });
      const rulerHolder = h('div', { class: 'le-ruler-holder' });

      // ---- the film's own settings (CONNECT 13:12): the phrase rules ("every time a word is said, show a picture") and the look of the film's text and cards
      const rulesPanel = h('section', { class: 'le-panel', 'aria-labelledby': 'le-rules-h', hidden: true });
      const filmLookPanel = h('section', { class: 'le-panel', 'aria-labelledby': 'le-flook-h', hidden: true });
      let editingRule = null;
      const MODE_WORDS = { full: 'full frame', centre: 'centre', corner: 'corner', lower_third: 'lower third' };
      const field = (id, label, control) => h('div', { class: 'le-row' }, h('label', { for: id }, label), control);
      function paintRules() {
        const rules = ed.state.rules, pics = ed.state.pictures || [];
        rulesPanel.hidden = !Array.isArray(rules) || isData;
        if (rulesPanel.hidden) return;
        const picName = id => (pics.find(p => p.id === id) || {}).name || id;
        const cur = rules.find(r => r.id === editingRule) || null;
        const phrase = h('input', { type: 'text', id: 'le-r-phrase', maxlength: 60, value: cur ? cur.phrase : '' });
        const pic = h('select', { id: 'le-r-pic' }, pics.map(p => h('option', { value: p.id, selected: cur && cur.picture === p.id }, p.name)));
        const secs = h('input', { type: 'number', id: 'le-r-secs', min: '0.5', max: '10', step: '0.5', value: cur ? cur.seconds : 2 });
        const mode = h('select', { id: 'le-r-mode' }, Object.entries(MODE_WORDS).map(([v, w]) => h('option', { value: v, selected: cur ? cur.mode === v : v === 'corner' }, w)));
        const fade = h('input', { type: 'number', id: 'le-r-fade', min: '0', max: '1', step: '0.1', value: cur && cur.fade_s !== undefined ? cur.fade_s : 0.2 });
        const save = async () => {
          const op = { op: 'set_rule', phrase: phrase.value, picture: pic.value, seconds: Number(secs.value), mode: mode.value, fade_s: Number(fade.value) };
          if (cur) op.id = cur.id;
          if (await apply(op)) editingRule = null;
          paint();
        };
        rulesPanel.replaceChildren(h('h2', { id: 'le-rules-h' }, 'When a word is said'),
          h('p', { class: 'meta' }, 'Every time the film says the words, the picture shows for a few seconds. Add your pictures in the Ryagram app first.'),
          h('ul', { class: 'le-rule-list' }, rules.length ? rules.map(r => h('li', { class: 'le-item' },
            h('span', { class: 'le-itemtext' }, `"${r.phrase}": ${picName(r.picture)}, ${r.seconds} s, ${MODE_WORDS[r.mode] || r.mode}`),
            h('span', { class: 'le-mv' }, btn('Edit', 'secondary', () => { editingRule = r.id; paint(); }, { 'aria-label': `Edit the rule for ${r.phrase}` }),
              btn('Remove', 'secondary', async () => { await apply({ op: 'delete_rule', id: r.id }); if (editingRule === r.id) editingRule = null; paint(); }, { 'aria-label': `Remove the rule for ${r.phrase}` })))) : [h('li', { class: 'meta' }, 'No rules yet.')]),
          pics.length ? h('div', { class: 'le-rule-form', role: 'group', 'aria-label': cur ? 'Change this rule' : 'Add a rule' },
            field('le-r-phrase', 'When this is said', phrase), field('le-r-pic', 'Show this picture', pic), field('le-r-secs', 'For (seconds)', secs), field('le-r-mode', 'Where', mode), field('le-r-fade', 'Fade (seconds)', fade),
            h('div', { class: 'le-actions' }, btn(cur ? 'Save this rule' : 'Add this rule', 'primary', save), cur ? btn('Cancel', 'secondary', () => { editingRule = null; paint(); }) : null))
            : h('p', { class: 'meta' }, 'You have no pictures yet. Add one in the Ryagram app, then it appears here.'));
      }
      const FILM_LOOK_ROWS = [['theme', 'Page and text'], ['text_color', 'Text colour'], ['box_color', 'Text box colour'], ['box_opacity', 'Text box strength'], ['letterbox', 'Bars around the picture']];
      function paintFilmLook() {
        const lk = ed.state.look || {};
        const LC = window.ryagramLyricCards, lcOn = !!(LC && LC.enabled());
        filmLookPanel.hidden = isData || !(lcOn || FILM_LOOK_ROWS.some(([k]) => k in lk));
        if (filmLookPanel.hidden) return;
        const set = (key, value) => apply({ op: 'set_film_look', key, value });
        const colour = (key, label) => { const i = h('input', { type: 'color', id: `le-fl-${key}`, value: /^#[0-9a-fA-F]{6}$/.test(lk[key]) ? lk[key] : '#000000', 'aria-label': label, disabled: locked }); i.addEventListener('change', () => set(key, i.value)); return field(i.id, label, i); };
        const theme = h('select', { id: 'le-fl-theme', disabled: locked }, [['dark', 'Dark'], ['light', 'Light']].map(([v, w]) => h('option', { value: v, selected: lk.theme === v }, w)));
        theme.addEventListener('change', () => set('theme', theme.value));
        const op = h('input', { type: 'number', id: 'le-fl-box_opacity', min: '0', max: '1', step: '0.05', value: Number.isFinite(lk.box_opacity) ? lk.box_opacity : 0.75, disabled: locked });
        op.addEventListener('change', () => set('box_opacity', Number(op.value)));
        filmLookPanel.replaceChildren(h('h2', { id: 'le-flook-h' }, 'Look of the film'),
          field('le-fl-theme', 'Page and text', theme), colour('text_color', 'Text colour'), colour('box_color', 'Text box colour'), field('le-fl-box_opacity', 'Text box strength (0 to 1)', op), colour('letterbox', 'Bars around the picture'),
          ...(lcOn ? [LC.panel(h, lk, v => set('lyric_card', v), locked)] : []),
          h('p', { class: 'le-free' }, 'These settings change how every text and card in the film looks. Free, like everything here.'));
      }
      const list = h('div', { class: 'le-list', role: 'group', 'aria-label': 'Clips' });
      const clipPanel = h('section', { class: 'le-panel', 'aria-labelledby': 'le-clip-h' });
      const head = h('span', { class: 'le-head', 'aria-hidden': 'true' });
      let rulerPaint = null;                                                     // the time ruler above the compilation's tracks (assets/app-editor-timeline.js)
      function paintHead() { if (rulerPaint) rulerPaint(Math.min(1, position / Math.max(1, ed.state.duration))); if (strip) strip.paint(position); if (!isData) head.style.left = `${Math.min(100, (position / Math.max(1, ed.state.duration)) * 100)}%`; }
      const pct = t => `${(t / Math.max(1, ed.state.duration)) * 100}%`;
      async function apply(op) {
        stopPlay();
        if (locked) { say('A render is using what you committed. Cancel it to edit.'); return false; }
        const before = op.op === 'reorder_clip' ? ed.state.clips.filter(x => x.track === 'video').findIndex(x => x.id === op.id) : -1;
        const r = draft ? await draft.send([op]) : ed.do(op);                    // with a draft the server decides first; the screen follows only an accepted change
        if (r.ok) saved = false;
        say(r.ok ? doneWords(op, before) : r.reason);
        paint();
        return r.ok;
      }
      let groupSeq = 0;
      async function applyMany(ops, grouped = false) {                                           // a preset: several look ops, each checked; with a draft they travel as one batch
        stopPlay();
        if (locked) { say('A render is using what you committed. Cancel it to edit.'); return false; }
        let ok = true, why = '';
        const group = grouped ? 'preset-' + (++groupSeq) : null;
        if (draft) { const r = await draft.send(ops, group); ok = r.ok; why = r.reason; }
        else for (const op of ops) { const r = ed.do(op, 'you', group); if (!r.ok) { ok = false; why = r.reason; break; } }
        if (ok) saved = false;
        say(ok ? '' : why);
        paint();
        return ok;
      }
      // The pace choice (compilation mode, its own switch clipPace, off): the panel is rebuilt with the clips as they are; applying sends the preset as ordinary trim ops, batch by batch (the server takes 20 at a time).
      const PACE = window.ryagramClipPace, paceOn = !!PACE && PACE.enabled() && !isData;
      let paceChoice = 'standard';
      const paceHolder = h('div', { class: 'le-pace-holder' });
      function paintPace() {
        if (!paceOn) return;
        paceHolder.replaceChildren(PACE.view(h, E, ed.state, { current: paceChoice, locked, onChoose: id => { paceChoice = id; paintPace(); },
          onApply: async groups => { let ok = true; for (const g of groups) { if (!(await applyMany(g))) { ok = false; break; } } if (ok) say(`The pace is ${PACE.find(paceChoice).label.toLowerCase()}. Undo takes it back, one step at a time.`); paceChoice = 'standard'; paintPace(); } }));
      }
      // Why this clip (compilation mode, its own switch whyClip, off): the maker's report of why each clip is what it is, drawn as it is given. The report comes from host.whyClip() (the maker) or, in the test mock,
      // window.ryagramMockWhyClip(); the website itself has none and the panel says so. The clip at the playhead is marked.
      const WHY = window.ryagramWhyClip, whyOn = !!WHY && WHY.enabled() && !isData;
      let whyReport = null, whyState = 'idle', whyFilter = 'all', whyNowN = null;
      const whyHolder = h('div', { class: 'le-why-holder' });
      const whySource = () => (host && typeof host.whyClip === 'function' ? () => host.whyClip() : typeof window.ryagramMockWhyClip === 'function' ? () => window.ryagramMockWhyClip() : null);
      function paintWhy() {
        if (!whyOn) return;
        if (whyState === 'idle') { const src = whySource(); if (!src) { whyState = 'none'; } else { whyState = 'loading'; Promise.resolve().then(src).then(r => { whyReport = r; whyState = 'ready'; paintWhy(); }, () => { whyState = 'failed'; paintWhy(); }); } }
        if (whyState === 'ready') { const c = WHY.clipAt(whyReport, position); whyNowN = c ? c.n : null; }
        if (whyState === 'ready') whyHolder.replaceChildren(WHY.view(h, whyReport, { at: position, filter: whyFilter, onFilter: id => { whyFilter = id; paintWhy(); } }));
        else whyHolder.replaceChildren(h('section', { class: 'le-why' }, h('h2', {}, 'Why this clip'), h('p', { class: 'form-note', role: 'status' },
          whyState === 'loading' ? 'Asking the maker why each clip is what it is…' : whyState === 'failed' ? 'The explanation could not be read just now.' : 'This page has no explanation of the cut. It comes from the Ryagram app on your computer.')));
      }
      let refocus = null;                                                       // a keyboard edit rebuilds the lanes: focus goes back to the clip that was edited
      function keyOn(c) {
        return ev => {
          const step = ev.altKey ? 1 : 0.1, k = ev.key;
          if (k === 'Delete' || k === 'Backspace') { ev.preventDefault(); apply({ op: 'delete_clip', id: c.id }); return; }
          if (k === 'ArrowLeft' || k === 'ArrowRight') refocus = c.id;
          if (k !== 'ArrowLeft' && k !== 'ArrowRight') return;
          ev.preventDefault();
          const dir = k === 'ArrowRight' ? 1 : -1, vids = ed.state.clips.filter(x => x.track === 'video');
          if (ev.shiftKey) apply({ op: 'trim_clip', id: c.id, edge: 'end', to: Math.round((c.start + c.len + dir * step) * 10) / 10 });
          else if (c.track === 'video') apply({ op: 'reorder_clip', id: c.id, index: Math.max(0, Math.min(vids.length - 1, vids.indexOf(c) + dir)) });
          else apply({ op: 'move_clip', id: c.id, start: Math.max(0, Math.round((c.start + dir * step) * 10) / 10) });
        };
      }
      // Dragging: one op per drag, on release. A picture, text or music clip moves in time (snapping); a video clip is reordered by where it lands.
      function dragOn(el, c, bar) {
        el.addEventListener('pointerdown', ev => {
          if (ev.button !== 0) return;
          const grab = ev.target.dataset && ev.target.dataset.edge ? 'trim' : 'move', box = bar.getBoundingClientRect(), x0 = ev.clientX;
          selected = c.id; el.setPointerCapture(ev.pointerId); let moved = false, to = null;
          const secs = px => (px / box.width) * ed.state.duration;
          const mv = e2 => {
            moved = true;
            if (grab === 'trim') { to = Math.round((c.start + c.len + secs(e2.clientX - x0)) * 10) / 10; el.style.width = pct(Math.max(E.MIN_LEN, to - c.start)); }
            else if (c.track !== 'video') { to = E.snap(ed.state, c.id, c.start + secs(e2.clientX - x0), { playhead: position }); el.style.left = pct(to); }
            else { to = Math.max(0, Math.min(ed.state.clips.filter(x => x.track === 'video').length - 1, Math.round(((e2.clientX - box.left) / box.width * ed.state.duration - c.len / 2) / Math.max(0.5, c.len)))); }
          };
          const up = () => {
            el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up); el.removeEventListener('pointercancel', up);
            if (!moved || to === null) { paint(); return; }
            if (grab === 'trim') apply({ op: 'trim_clip', id: c.id, edge: 'end', to });
            else if (c.track !== 'video') apply({ op: 'move_clip', id: c.id, start: to });
            else apply({ op: 'reorder_clip', id: c.id, index: to });
          };
          el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
        });
      }
      function paintLanes() {
        const touched = new Set(ed.aiTouched());
        const rl = TLM ? TLM.ruler({ h, duration: ed.state.duration, seek: s => { stopPlay(); range.value = String(Math.round(s * 10)); range.dispatchEvent(new Event('input', { bubbles: true })); } }) : null;
        rulerPaint = rl ? rl.paint : null; if (rl) rl.paint(Math.min(1, position / Math.max(1, ed.state.duration)));
        rulerHolder.replaceChildren(...(rl ? [rl.lane] : []));        // the ruler sits ABOVE the tracks box, not inside it: the tracks keep their own count and order
        lanes.replaceChildren(...E.TRACKS.map(track => {
          const bar = h('div', { class: 'le-bar' });
          if (!open(track)) return h('div', { class: 'le-lane' }, h('b', {}, TRACK_NAMES[track]), h('div', { class: 'le-bar le-off' }, h('span', { class: 'meta' }, 'Not available yet')));
          for (const c of ed.state.clips.filter(x => x.track === track)) {
            const el = h('button', { type: 'button', class: `le-clip le-c-${track}${selected === c.id ? ' le-sel' : ''}`, 'data-id': c.id,
              'aria-label': `${TRACK_NAMES[track]} clip ${c.label}${E.isMarked(ed.base, c) ? ', altered by an AI tool' : ''}, starts ${mmss(c.start)}, ${c.len} seconds. Arrow keys move it, Shift and arrows trim it, Delete removes it.` }, c.label + (touched.has('clip:' + c.id) ? ' · AI' : '') + (E.isMarked(ed.base, c) ? ' · AI-altered' : ''),
              h('span', { class: 'le-edge', 'data-edge': 'end', 'aria-hidden': 'true' }));
            el.style.left = pct(c.start); el.style.width = pct(c.len);
            el.addEventListener('click', () => { selected = c.id; refocus = c.id; paint(); });
            el.addEventListener('keydown', keyOn(c));
            el.addEventListener('focus', () => { if (selected === c.id) return; selected = c.id; for (const o of lanes.querySelectorAll('.le-clip')) o.classList.toggle('le-sel', o.dataset.id === c.id); paintClipPanel(); });
            dragOn(el, c, bar);
            bar.append(el);
          }
          if (track === 'video') bar.append(head);
          return h('div', { class: 'le-lane' }, h('b', {}, TRACK_NAMES[track]), bar);
        }));
      }
      function paintList() {
        const touched = new Set(ed.aiTouched());
        list.replaceChildren(...ed.state.clips.filter(c => open(c.track)).map(c => {
          const vids = ed.state.clips.filter(x => x.track === 'video'), i = vids.indexOf(c);
          const moves = c.track === 'video'
            ? [btn('Up', 'secondary', () => apply({ op: 'reorder_clip', id: c.id, index: i - 1 }), { 'aria-label': `Move ${c.label} earlier`, disabled: i === 0 }),
               btn('Down', 'secondary', () => apply({ op: 'reorder_clip', id: c.id, index: i + 1 }), { 'aria-label': `Move ${c.label} later`, disabled: i === vids.length - 1 })]
            : [btn('Earlier', 'secondary', () => apply({ op: 'move_clip', id: c.id, start: Math.max(0, Math.round((c.start - 0.1) * 10) / 10) }), { 'aria-label': `Start ${c.label} earlier` }),
               btn('Later', 'secondary', () => apply({ op: 'move_clip', id: c.id, start: Math.round((c.start + 0.1) * 10) / 10 }), { 'aria-label': `Start ${c.label} later` })];
          return h('div', { class: `le-item le-c-${c.track}${selected === c.id ? ' le-sel' : ''}` },
            h('span', { class: 'le-dot', 'aria-hidden': 'true' }),
            h('button', { type: 'button', class: 'le-itemtext', 'data-id': c.id, onclick: () => { selected = c.id; paint(); } }, `${TRACK_NAMES[c.track]}: ${c.label} · ${mmss(c.start)} · ${c.len} s${touched.has('clip:' + c.id) ? ' · by your AI' : ''}${E.isMarked(ed.base, c) ? ' · AI-altered' : ''}`),
            h('span', { class: 'le-mv' }, moves,
              btn('Shorter', 'secondary', () => apply({ op: 'trim_clip', id: c.id, edge: 'end', to: Math.round((c.start + c.len - 0.1) * 10) / 10 }), { 'aria-label': `Make ${c.label} shorter` }),
              btn('Longer', 'secondary', () => apply({ op: 'trim_clip', id: c.id, edge: 'end', to: Math.round((c.start + c.len + 0.1) * 10) / 10 }), { 'aria-label': `Make ${c.label} longer` })));
        }));
      }
      function paintClipPanel() {
        const c = ed.state.clips.find(x => x.id === selected);
        if (!c) { clipPanel.replaceChildren(h('h2', { id: 'le-clip-h' }, 'Clip'), h('p', { class: 'meta' }, 'Pick a clip to change it here.')); return; }
        const num = (id, label, value, onchange, dis) => { const i = h('input', { type: 'number', id, step: '0.1', min: '0', value, disabled: dis }); i.addEventListener('change', () => onchange(Number(i.value))); return h('div', { class: 'le-row' }, h('label', { for: id }, label), i); };
        const rows = [num('le-start', 'Starts (seconds)', c.start, v => apply({ op: 'move_clip', id: c.id, start: v }), c.track === 'video'),
                      num('le-len', 'Length (seconds)', c.len, v => apply({ op: 'trim_clip', id: c.id, edge: 'end', to: Math.round((c.start + v) * 10) / 10 }))];
        if (c.track === 'text' || (c.track === 'video' && c.slide === true && !c.picture)) { const t = h('input', { type: 'text', id: 'le-text', maxlength: (ed.state.limits && ed.state.limits.text_chars) || 200, value: c.text || '' }); t.addEventListener('change', () => apply({ op: 'set_clip_text', id: c.id, text: t.value })); rows.push(h('div', { class: 'le-row' }, h('label', { for: 'le-text' }, 'Text'), t)); }

        if (c.track === 'music') {
          const mnum = (key, label, lo, hi, step) => { const i = h('input', { type: 'number', id: `le-m-${key}`, min: String(lo), max: String(hi), step: String(step), value: Number.isFinite(c[key]) ? c[key] : 0 }); i.addEventListener('change', () => apply({ op: 'set_music', [key]: Number(i.value) })); return h('div', { class: 'le-row' }, h('label', { for: i.id }, label), i); };
          const snap = h('input', { type: 'checkbox', id: 'le-m-snap', checked: c.snap === true }); snap.addEventListener('change', () => apply({ op: 'set_music', snap: snap.checked }));
          rows.push(mnum('level_db', 'Loudness (dB, -30 to 6)', -30, 6, 1), mnum('fade_in_s', 'Fade in (seconds)', 0, 5, 0.5), mnum('fade_out_s', 'Fade out (seconds)', 0, 5, 0.5), mnum('source_start', 'Start this far into the song (seconds)', 0, 86400, 1),
            h('div', { class: 'le-row' }, h('label', { for: 'le-m-snap' }, 'Cut on the beat'), snap));
        }
        if (c.track === 'text' || (c.track === 'video' && c.slide === true && !c.picture)) {
          const st = h('select', { id: 'le-style', 'aria-label': 'Text style' }, [h('option', { value: '', selected: !c.style, disabled: true }, c.style ? 'Style' : 'Position as before')].concat(
            [['title', 'Title (top)'], ['caption', 'Caption (bottom)'], ['lower_third', 'Lower third']].map(([v, w]) => h('option', { value: v, selected: c.style === v }, w))));
          st.addEventListener('change', () => { if (st.value) apply({ op: 'set_clip_style', id: c.id, style: st.value }); });
          rows.push(h('div', { class: 'le-row' }, h('label', { for: 'le-style' }, 'Text style'), st));
        }
        clipPanel.replaceChildren(h('h2', { id: 'le-clip-h' }, `${TRACK_NAMES[c.track]}: ${c.label}`), ...rows,
          btn('Remove this clip', 'secondary', () => { selected = null; apply({ op: 'delete_clip', id: c.id }); }),
          h('p', { class: 'le-free' }, 'Your videos never leave your computer. This page edits the list; your computer draws it.'));
      }

      function paintBanner() {
        const n = ed.log.filter(e => e.by === 'ai').length;
        banner.hidden = n === 0;
        if (n) banner.replaceChildren(h('span', {}, h('b', {}, `Your AI changed ${n} thing${n === 1 ? '' : 's'}.`), ' They are marked below. What you did yourself in the Ryagram panel of your AI chat is yours, so undoing the AI changes keeps it.'), ...(isData && DD.describeOps && aiSaid.length ? [h('ul', { class: 'le-ai-list' }, DD.describeOps(aiSaid).map(t => h('li', {}, t)))] : []), btn('Undo my AI’s changes', 'secondary', async () => { if (draft) await draft.undoAi(); else ed.undoAi(); saved = false; say('Your AI’s changes are undone.'); paint(); }));
      }
      function paintWarns() {
        const out = [];
        if (layoutProblem) out.push(layoutProblem);
        if (bundleMode) { if (bundleState === 'ready') out.push(...DD.warnings(bundle, ed.state.look)); }
        else if (isData) {
          // a film that has never had its look changed (or an older one) holds none of these keys: a missing colour is no warning, never a crash
          const lk = ed.state.look || {};
          const hue = k => (typeof lk[k] === 'string' ? lk[k].toLowerCase() : '');
          const same = (a, b) => hue(a) !== '' && hue(a) === hue(b);
          if (same('network.color', 'page.background')) out.push('The lines are the same colour as the page, so you cannot see them. You can still render; the final checks decide if it is publishable.');
          if (same('state.fill', 'page.background')) out.push('The land is the same colour as the page.');
        } else {
          for (const c of ed.state.clips) if (c.track === 'text' && c.text && ed.state.clips.some(v => v.track === 'video' && v.start < c.start + c.len && c.start < v.start + v.len) === false) out.push(`The text "${c.text}" is not over any video clip.`);
        }
        warns.replaceChildren(...out.map(t => h('p', { class: 'le-warn', role: 'status' }, t)));
      }

      function paint() { const at = document.querySelector('.le'); if (at) keepFocus(at, document, paintNow); else paintNow(); }
      function paintNow() {
        pill.textContent = onPc ? 'Kept on this computer' : saved ? 'Saved' : 'Draft, not saved';
        if (onPc) { saveBtn.hidden = true; revertBtn.hidden = true; }                // the maker keeps every change as it happens: there is nothing to save or revert to
        const empty = onPc && !isData && !ed.state.clips.length;
        emptyNote.hidden = !empty;
        if (!isData && position > ed.state.duration) position = Math.max(0, ed.state.duration);   // never 0:04.4 of 0:01.1
        undoBtn.disabled = locked || histBusy || commitOpen() || ed.log.length === 0; redoBtn.disabled = locked || histBusy || commitOpen() || ed.redo.length === 0; revertBtn.disabled = locked || histBusy || commitOpen() || (ed.log.length === 0 && saved); finalBtn.disabled = locked; saveBtn.disabled = locked;
        if (bundleMode) { range.min = '0'; range.max = String(tl ? tl.frames - 1 : 0); range.step = '1'; range.value = String(tl ? tl.frame(position) : 0); range.disabled = !tl; playBtn.disabled = !tl; if (bundleState === 'ready') paintLook(); }
        else if (isData) { range.min = String(FIRST); range.max = String(LAST); range.step = '1'; range.value = String(Math.round(position)); paintLook(); }
        else { range.min = '0'; range.max = String(Math.round(ed.state.duration * 10)); range.step = '1'; range.value = String(Math.round(position * 10)); paintLanes(); paintList(); paintClipPanel(); paintRules(); paintFilmLook(); }
        paintBanner(); paintWarns(); paintAiLinks(); paintPace(); paintWhy(); setPos(position);
        if (refocus) { const el = [...lanes.querySelectorAll('.le-clip')].find(e => e.dataset.id === refocus); refocus = null; if (el) el.focus(); }
        if (proPaint) proPaint();
      }

      // A forecast for a data film (CC1 for Claude 15:30 item 2), behind forecastToggle (OFF): ENGINE's forecast hand-over drawn by app-forecast.js with RENDERER's look rules. It comes from the
      // film's own data (bundle.forecast); the mock shows a MADE-UP example (tests/fixtures). A film without one says so. Nothing is computed here, so the page can never invent a forecast.
      const FC = window.ryagramForecast;
      const fcOn = isData && !!FC && FC.onHere();                                  // (the switch is read inside app-forecast.js; the maker's PC page does not load it, so it stays off there)
      const fcBody = h('div', { class: 'le-forecast-body', id: 'le-fc-body' });
      let fcShown = false;
      // the button is made ONCE and kept, so keyboard focus stays on it when the chart opens or closes; aria-expanded says which (the label changes too)
      const fcBtn = h('button', { class: 'button secondary small', type: 'button', id: 'le-fc-toggle', 'aria-expanded': 'false', 'aria-controls': 'le-fc-body', onclick: () => { fcShown = !fcShown; paintForecast(); } }, 'Show a forecast');
      const fcHolder = h('section', { class: 'le-forecast', 'aria-labelledby': 'le-fc-h' }, h('h2', { id: 'le-fc-h' }, 'Forecast'), h('p', {}, fcBtn), fcBody);
      // asked again on every show (never kept as "none"), so a film whose data arrives later is not stuck on "no forecast yet"
      function forecastSeries() {
        if (bundle && bundle.forecast) return bundle.forecast;
        if (window.ryagramMock && window.RYAGRAM_MOCK_FORECAST) return window.RYAGRAM_MOCK_FORECAST;        // the made-up series the mock carries (the app page may fetch only from its own database host)
        return null;
      }
      function paintForecast() {
        if (!fcOn) return;
        fcBtn.textContent = fcShown ? 'Hide the forecast' : 'Show a forecast'; fcBtn.setAttribute('aria-expanded', String(fcShown));
        const series = fcShown ? forecastSeries() : null;
        fcBody.replaceChildren(...[                                                                          // (replaceChildren(null) would print the word "null": drop the empty parts)
          fcShown ? (series ? FC.render(series, { h }) : h('p', { class: 'form-note', role: 'status' }, 'This film has no forecast yet.')) : null,
          fcShown && series && !(bundle && bundle.forecast) && window.ryagramMock ? h('p', { class: 'meta' }, 'A made-up example series, not real data.') : null].filter(Boolean));
      }

      const title = h('h1', { tabindex: '-1' }, host ? String(host.title || 'Edit your film').slice(0, 80) : routeProject ? 'Edit your film' : isData ? 'Edit your film: obesity and fast food' : 'Edit your film: housing montage');
      const emptyNote = h('p', { class: 'le-warn', role: 'status', hidden: true }, 'There is no film to edit yet. In the Ryagram app, choose your clips and press Plan, then open this page again.');
      const standin = h('div', { class: 'le-standin' }, ...(realFilm ? [view] : [view, cardOn ? cardBox : null, scrub, stripHolder, ticks, h('p', { class: 'meta le-keys' }, 'Keys on the slider: arrows step, Shift+arrows or J and L jump a tenth of the film, Space or K plays and pauses, Home and End go to the ends.')]));
      if (realFilm && filmEd) filmState = 'opening';
      if (realFilm && filmEd) filmEd.ready.then(ok => { filmState = ok ? 'ready' : 'failed'; if (!destroyedEditor) drawData(); });
      if (filmEd) filmEd.ready.then(ok => { if (ok && !destroyedEditor) { standin.hidden = true; filmEd.el.hidden = false; } });         // the film opened for real: its own picture takes the place of the stand-in; if it did not, the stand-in stays
      const root = h('div', { class: 'le' },
        host ? null : h('p', {}, h('a', { href: '#/' }, '← All projects')),
        h('div', { class: 'le-top' }, title, pill, undoBtn, redoBtn, revertBtn, aiBtn, saveBtn, finalBtn, shortcutsBtn),
        shortcutsBox,
        status, emptyNote, aiBox, banner, renderBox,
        h('div', { class: 'le-cols' },
          h('div', { class: 'le-main' }, ...(filmEd ? [filmEd.el] : []), standin, warns, fcOn ? fcHolder : null, isData ? null : [rulerHolder, lanes, list, ...(paceOn ? [paceHolder] : []), ...(whyOn ? [whyHolder] : [])]),
          isData ? lookPanel : h('div', { class: 'le-side' }, clipPanel, filmLookPanel, rulesPanel)),
        mockAi ? h('p', { class: 'meta' }, mockAi) : null,
        host ? h('p', { class: 'meta' }, 'Everything here is drawn and kept on your computer. Nothing uses credits until you press the final button.') : h('p', { class: 'meta' }, routeProject ? (realFilm ? 'No drawing is made up for your film. ' : 'The picture is a stand-in: the drawing data of your own film is not available here yet. ') + 'The changes you make are saved to this film’s draft, which your AI can see, and nothing uses credits until you press the final button. ' : bundleMode ? 'The picture is drawn by the engine’s own drawer from a made-up sample film; nothing here is stored or sent, and nothing uses credits. ' : 'Stand-in preview for the design; nothing here is stored or sent, and nothing uses credits. ', routeProject ? null : h('a', { href: isData ? '#/editor/compilation' : '#/editor/data' }, isData ? 'See the compilation editor' : 'See the data film editor')));
      // The shared Beta tag and the one-tap feedback control (assets/beta-feedback.js; Site Beta D, WEB 11-30), part 'editor'. Only on the website (the maker's PC page and the chat page pass no feedback), and only when the 'betaFeedback' switch is on
      // (or mock mode): otherwise mount() returns null and nothing is drawn or sent. About the film when the address names its project (the server checks it is the person's own), else about nothing in particular.
      if (!host && feedback && typeof feedback.mount === 'function') {
        const fbId = typeof routeProject === 'string' && /^[A-Za-z0-9-]{1,64}$/.test(routeProject) ? routeProject : null;
        const fbEl = feedback.mount(fbId ? { part: 'editor', subject_kind: 'project', subject_id: fbId } : { part: 'editor', subject_kind: 'none', subject_id: null });
        if (fbEl) root.appendChild(fbEl);
      }
      paint();
      paintForecast();
      if (cardOn) setTimeout(() => loadCard(true), 0);
      if (realFilm) loadSheet();
      if (bundleMode) {                                                         // fetch the film's drawing data once; the page stays usable (the title, Ask my AI) while it opens
        const problem = t => { bundleState = 'failed'; bundleNote = t; paint(); };
        Promise.resolve().then(() => lookLoader(project)).then(b => {
          if (b && b.stream && typeof b.stream.next === 'function') {            // a STREAMED film: the head opens the page at once, the chunks fill the periods in as they arrive
            const bad = DD.streamProblem(b.stream.head);
            if (bad) { problem(bad); return; }
            bundle = RL.progressive(b.stream.head); tl = DD.timeline(RL, bundle); bundleState = 'ready'; streamLeft = bundle.periods.length; position = 0;
            ticks.replaceChildren(...tl.ticks.map(m => { const t = h('span', {}, String(m.period)); t.style.left = `${m.at * 100}%`; return t; }));
            paint();
            (async () => {
              try { for (;;) { const n = await b.stream.next(); if (!n) break; RL.addPeriod(bundle, n.period, n.chunk); streamLeft = Math.max(0, streamLeft - 1); paint(); } streamLeft = 0; }
              catch { streamLeft = 0; streamNote = 'Some of the film could not be loaded, so parts of the preview stay blank. Try again in a minute.'; }
              paint();
            })();
            return;
          }
          const why = DD.bundleProblem(b);
          if (why) { problem(why); return; }
          bundle = b; tl = DD.timeline(RL, b); bundleState = 'ready';
          position = tl.seconds(tl.frames - 1);                                 // open on the last period: the film's finished picture
          ticks.replaceChildren(...tl.ticks.map(m => { const t = h('span', {}, String(m.period)); t.style.left = `${m.at * 100}%`; return t; }));
          paint();
        }).catch(() => problem('The film\u2019s drawing data could not be opened. Try again in a minute.'));
      }
      if (draft) {                                                              // read the draft, then look for the AI's changes every two seconds while this page is open and visible
        draft.open().then(r => { if (!r.ok) say(r.reason); paint(); });
        const pollTimer = setInterval(async () => { if (document.hidden || locked) return; const r = await draft.poll(); if (r.ok && (r.applied.length || r.skipped.length)) { saved = false; paint(); } }, 2000);
        const beat = setInterval(() => { if (!document.hidden) draft.heartbeat(); }, 15000);
        onStop(() => { clearInterval(pollTimer); clearInterval(beat); });
      }
      if (window.ryagramEditorPro && !host) {                                   // PRO mode: the technical layer beside the simple page (paper proposals/WEB-PRO-EDITOR-1120.md); with no such file the page is as before
        const proTransport = () => {
          const fs = filmEd && filmEd.state ? filmEd.state() : null, fr = fs && fs.plan ? filmEd.el.querySelector('input[type=range]') : null;
          if (fr) { const fps = fs.plan.fps, last = fs.plan.totalFrames - 1; return { fps, total: () => last / fps, pos: () => filmEd.state().position, seek: sec => { fr.value = String(Math.max(0, Math.min(last, Math.round(sec * fps)))); fr.dispatchEvent(new Event('input', { bubbles: true })); } }; }
          if (bundleMode && tl) return { fps: tl.fps, total: () => (tl.frames - 1) / tl.fps, pos: () => position, seek: sec => { range.value = String(tl.frame(sec)); range.dispatchEvent(new Event('input', { bubbles: true })); } };
          if (!isData) return { fps: 10, total: () => ed.state.duration, pos: () => position, seek: sec => { range.value = String(Math.round(sec * 10)); range.dispatchEvent(new Event('input', { bubbles: true })); } };
          return null;
        };
        window.ryagramEditorPro.mount({ h, root, ed, isData, project, transport: proTransport, lanes, rulerHolder, stopPlay, applyMany, draft, paint, selected: () => selected, locked: () => locked, histBusy: () => histBusy, commitOpen, setHistBusy: v => { histBusy = v; paint(); },
          markUnsaved: () => { saved = false; }, onPaint: f => { proPaint = f; }, onStop, filmEl: () => (filmEd ? filmEd.el : null) });
      }
      return root;
    }
    return { editorView };
  }

  window.ryagramEditorPage = { create, YEARS, LOOK_ROWS, WAITING, DATA_BASE, CLIPS_BASE, focusKey, keepFocus };
})();
