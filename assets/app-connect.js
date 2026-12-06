// Connecting an AI to a Ryagram account: the hosted consent page (#/connect/consent?request=<id>) and the account page's "Connected AIs" list with Disconnect.
//
// The authorization server is CONNECT's (the connect Edge Function and the connect_* SQL); this page is only where the SIGNED-IN PERSON decides. It shows who is asking (the app's
// name), the EXACT address the person will be sent back to, what the AI will be able to do, and that a connection cannot spend credits. Nothing is sent before a button is pressed.
// The page never sees a token or a code: connect_consent_decide returns the address to go to, and the page follows it only if it starts with the address it showed.
// Everything from the server goes in as text nodes, never as HTML.
(() => {
  const REQUEST = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;           // connect_requests.id, a UUID
  // The scope ids are CONNECT's (read, write, render_free). There is deliberately no wording for a full-render scope: a connection cannot spend credits, so an unknown id is shown as what it is. `edit` is the live preview editor: drafts only.
  const SCOPE_WORDS = {
    read: 'See your projects, films and credit balance',
    write: 'Create projects and change your film stories',
    render_free: 'Make contact sheets and previews. These are free: a connection cannot spend credits, so if one would ever cost any, your AI is refused and you start it yourself in Ryagram.',
    edit: 'Change the look and the clip list in your open editor, as drafts you can undo. It cannot render, spend credits, publish or save for you.',
    fetch_data: 'Ask the Ryagram app on your computer to download a public data file. Nothing is downloaded until you press Download on your computer, and you can say no. It cannot read your files.',
    submit_data: 'Hand Ryagram a table of data your AI prepared (with its sources, licence and units). It waits for you in the Ryagram app: you see it, see what your AI says it did to it, and press Accept. Nothing uses it before you do, and Ryagram labels it unverified.'
  };
  const ALWAYS = ['Your AI acts as your Ryagram account.', 'It cannot spend your credits.', 'You can disconnect it any time: Account, then Connected AIs.'];
  // How to connect an AI, on the Account page (NEXT-WEB 156, Ryan 20:05). The steps are the reviewed ones on the public connect guide (CONNECT), shortened; that guide has the full
  // version and the other assistants (it is deliberately not linked from here: only the AI-first door may link it, tests/connect-page.test.mjs). The address is the site's own Supabase address plus the connector path, so it can never differ from the one the consent page talks to.
  const CONNECT_PATH = '/functions/v1/connect/mcp';
  function connectorAddress(config) {
    const base = String((config && config.supabaseUrl) || '').replace(/\/+$/, '');
    return /^https:\/\/[a-z0-9-]+\.supabase\.co$/.test(base) ? base + CONNECT_PATH : '';
  }
  const CONNECT_STEPS = {
    claude: { label: 'Claude', note: 'Claude on the web, Desktop or your phone. On a Free, Pro or Max plan you add it yourself (a Free plan can have one custom connector). On Team or Enterprise an administrator adds it first.',
      steps: ['Open Customize, then Connectors. Press + Add, then Add custom connector.', 'Name it Ryagram. For the address, paste the address above. Leave any client id and secret empty. If Claude asks how it should identify itself, choose Register automatically.',
        'Press Add, then Connect. Sign in to Ryagram, check the page says Claude, then press Allow.', 'In a chat, turn the Ryagram connector on and try: “Using Ryagram, show my credits.”'] },
    chatgpt: { label: 'ChatGPT', note: 'This works only on plans that allow custom MCP connectors. Look in Settings, then Apps or Connectors: if there is an option to add a custom MCP server (sometimes behind Developer mode), you can use it. If there is not, ChatGPT cannot connect to Ryagram on your plan.',
      steps: ['In Settings, Apps or Connectors, choose Create (custom MCP). Name it Ryagram, paste the address above, and choose OAuth for authentication.', 'Accept the notice about custom servers, then Create and Connect.',
        'Sign in to Ryagram, check the address, and press Allow.', 'ChatGPT asks you to confirm actions that save or start something. Read what it will do before you confirm.'] }
  };
  const AFTER_ALLOW = 'After you press Allow, your AI appears in the list above.';
  const ADDRESS_TIP = 'Use the whole address. The /mcp at the end is the part people miss.';
  const NOT_ALLOWED = 'This AI can’t be connected.';
  const INVITE_ONLY = 'Connecting an AI is not open to your account yet. To ask for it, write to hello@ryagram.com.';
  const ADMIN_REASON = /^Administrator accounts cannot be connected/;

  // ---------------------------------------------------------------- pure helpers (tested in node)
  const requestFromHash = hash => { const m = /^#\/connect\/consent\?request=([^&]+)$/.exec(hash || ''); return m && REQUEST.test(m[1]) ? m[1] : null; };
  // CONNECT's connect_consent_decide grants only what was picked AND requested AND offered. So the boxes are the scopes the assistant ASKED for that Ryagram OFFERS;
  // an assistant that asked for nothing is given 'read' (the function's default). The page never promises more than the function can return.
  function shownScopes(c) {
    const offered = Array.isArray(c && c.offered_scopes) ? c.offered_scopes : [];
    const asked = (Array.isArray(c && c.requested_scopes) ? c.requested_scopes : []).filter(id => offered.includes(id));
    const set = [...new Set(asked)];
    return set.length ? set : offered.includes('read') ? ['read'] : [];
  }
  const UNKNOWN_ADDRESS = 'An address Ryagram does not recognise';
  const scopeWord = id => (Object.hasOwn(SCOPE_WORDS, id) && SCOPE_WORDS[id]) || `Use the tool called ${String(id).slice(0, 40)}`;       // an assistant can ask for any name, even "constructor"
  // The page follows the server's answer ONLY if it goes to the address it showed (exact start, same scheme and host): a changed destination is an error, never followed.
  function safeRedirect(shown, target) {
    try {
      const a = new URL(shown), b = new URL(target);
      if (a.origin !== b.origin || a.pathname !== b.pathname) return false;
      return String(target).startsWith(String(shown));
    } catch { return false; }
  }
  const hostOf = uri => { try { return new URL(uri).host; } catch { return ''; } };
  const ago = (iso, now = Date.now()) => {
    if (!iso) return 'never';
    if (!Number.isFinite(Date.parse(iso))) return 'at a time Ryagram could not read';          // never "NaN days ago"
    const d =Math.max(0, Math.round((now - Date.parse(iso)) / 86400000));
    return d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  };
  // A sign-in request lives 30 minutes (CONNECT). The page says when it ends, warns with 5 minutes left, and turns Approve off once it has ended.
  const EXPIRED = 'This sign-in request has expired. Start again from your assistant.';
  function expiry(iso, now = Date.now()) {
    const end = Date.parse(iso);
    if (!Number.isFinite(end)) return { state: 'unknown', text: '' };
    const left = end - now;
    if (left <= 0) return { state: 'expired', text: EXPIRED };
    const at = new Date(end).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    if (left <= 5 * 60000) return { state: 'soon', text: `This sign-in expires at ${at}, in ${Math.max(1, Math.ceil(left / 60000))} minute${Math.ceil(left / 60000) <= 1 ? '' : 's'}. Decide now, or start again from your assistant.` };
    return { state: 'ok', text: `This sign-in expires at ${at}.` };
  }
  const callsLine = n => (n === 1 ? 'used 1 time in the last 30 days' : `used ${Number(n) || 0} times in the last 30 days`);

  // ---------------------------------------------------------------- the screens
  function create(ctx) {
    const { h, data, busy, showError, errorLine, date, navigate = url => location.assign(url) } = ctx;

    // ---- the consent page
    // WHICH Ryagram account this would connect (NEXT-WEB 162, PUNCH P1), in words, with a way out: 'Not you? Switch account' signs out and leaves the address alone, so signing in as the other account
    // lands on the SAME consent request (the request id is in the address; switching approves and denies nothing). The email goes in as text.
    async function signedInEmail() {
      try { const s = window.ryagramApp && window.ryagramApp.client ? (await window.ryagramApp.client.auth.getSession()).data.session : null; return s && s.user && typeof s.user.email === 'string' ? s.user.email.slice(0, 200) : ''; } catch { return ''; }
    }
    function switchButton() {
      const out = h('button', { class: 'button secondary', type: 'button', 'data-key': 'consent-switch' }, 'Not you? Switch account');
      out.addEventListener('click', async () => {
        out.disabled = true;
        try { await window.ryagramApp.client.auth.signOut(); } catch { out.disabled = false; }                 // the address is left as it is; the sign-in screen comes back to this same request
      });
      return out;
    }
    async function accountStrip() {
      const email = await signedInEmail();
      if (!email) return null;
      const out = switchButton();
      return h('section', { class: 'consent-account', 'data-key': 'consent-account' },
        h('p', {}, 'You are signed in as ', h('strong', { 'data-key': 'consent-email' }, email), '. Approving connects THIS Ryagram account.'),
        h('p', { class: 'form-note' }, 'Administrator accounts cannot be connected to an AI. If this is not the account you meant, switch.'), out);
    }
    async function consentView(requestId) {
      const back = h('a', { href: '#/', class: 'back' }, '← All projects');
      const strip = await accountStrip();
      let c;
      try { c = await data.connectConsentCheck(requestId); } catch (err) { return [back, h('h1', { tabindex: '-1' }, 'Connect an AI'), strip, h('p', { class: 'app-error', role: 'alert' }, err.message)]; }
      if (!c || c.allowed !== true) {
        return [back, h('h1', { tabindex: '-1' }, 'Connect an AI'), strip, h('p', { class: 'app-error', role: 'alert' }, c && c.invited === false && !/^Administrator accounts cannot be connected/.test(c.reason || '') ? INVITE_ONLY : c && c.reason ? c.reason : NOT_ALLOWED),
                h('p', { class: 'form-note' }, 'Nothing was connected. You can close this page.')];
      }
      const error = errorLine();
      // redirect_label is the label RYAN controls for the return address (or 'A program on this computer'): it is who the person is trusting, so it comes first.
      // client_name is whatever the assistant chose to call itself: untrusted, shown small and only as text.
      const who = c.redirect_label || UNKNOWN_ADDRESS;                 // never the assistant's own name: it is untrusted text
      const scopes = shownScopes(c);
      const spending = new Set(c.credit_scopes || []);
      const boxes = scopes.map(id => h('input', { type: 'checkbox', id: `cs-${id.replace(/[^a-z0-9]/gi, '-')}`, value: id, checked: true }));
      const expiryLine = h('p', { class: 'form-note consent-expiry', role: 'status' });
      const approve = h('button', { class: 'button primary', type: 'button' }, 'Approve');
      const deny = h('button', { class: 'button secondary', type: 'button' }, 'Deny');
      let sent = false;
      const decide = async (button, yes) => {
        error.hidden = true;
        const picked = boxes.filter(b => b.checked).map(b => b.value);
        if (yes && !picked.length) { showError(error, new Error('Choose at least one thing, or press Deny.')); return; }
        await busy(button, yes ? 'Approving…' : 'Denying…', async () => {
          try {
            const r = await data.connectConsentDecide(requestId, yes, yes ? picked : []);
            if (!r || typeof r.redirect_to !== 'string' || !safeRedirect(c.redirect_uri, r.redirect_to)) throw new Error('The answer did not go back to the place shown above, so nothing was done. Close this page and start again from the AI.');
            sent = true; approve.disabled = deny.disabled = true;
            navigate(r.redirect_to);
          } catch (err) { showError(error, err); }
        });
        // busy() gives the pressed button back when the answer comes: an answer already sent leaves both closed, and a request that ended meanwhile leaves Approve closed
        if (sent) approve.disabled = deny.disabled = true;
        if (tick() === 'expired') approve.disabled = true;
      };
      approve.addEventListener('click', () => decide(approve, true));
      deny.addEventListener('click', () => decide(deny, false));
      const tick = () => {
        const e = expiry(c.expires_at);
        expiryLine.textContent = e.text;
        expiryLine.className = `form-note consent-expiry${e.state === 'soon' || e.state === 'expired' ? ' consent-expiry-warn' : ''}`;
        if (e.state === 'expired') { approve.disabled = true; approve.title = EXPIRED; }
        return e.state;
      };
      if (tick() !== 'expired' && c.expires_at) {
        const timer = setInterval(() => { if (!expiryLine.isConnected || tick() === 'expired') clearInterval(timer); }, 15000);
      }
      return [back, h('h1', { tabindex: '-1', class: 'consent-who' }, `Connect ${who} to Ryagram?`),
        h('p', { class: 'form-intro' }, `${who} is asking to work with your Ryagram account.`), strip,
        c.client_name ? h('p', { class: 'form-note consent-calls-itself' }, 'It calls itself: ', c.client_name) : '',
        h('section', { class: 'consent-where' }, h('h2', {}, 'Where you will be sent'), h('p', {}, 'After you choose, you go back to:'),
          h('p', { class: 'consent-uri' }, h('strong', {}, c.redirect_host || hostOf(c.redirect_uri)), h('br'), h('code', {}, c.redirect_uri)),
          h('p', { class: 'form-note' }, 'If that is not where you expect to go back to, press Deny.')),
        h('section', { class: 'consent-can' }, h('h2', {}, 'What it will be able to do'),
          h('ul', { class: 'consent-scopes' }, scopes.map((id, i) => h('li', {}, h('label', { class: 'choice', for: boxes[i].id }, boxes[i], ' ', scopeWord(id), spending.has(id) ? h('span', { class: 'meta' }, ' (spends credits)') : null)))),
          h('p', { class: 'form-note' }, 'Untick anything you do not want to allow.')),
        h('section', { class: 'consent-always' }, h('h2', {}, 'Always true'), h('ul', {}, ALWAYS.map(t => h('li', {}, t)))),
        expiryLine, h('div', { class: 'actions-row' }, approve, deny), error];
    }

    // ---- the account page's list
    // Disconnect asks IN the page: the Claude app's pane and chat panels answer window.confirm with No before a person sees it, so the button did nothing there (the same fix as askConfirm in app-library.js, 11-18).
    // One box at a time under the button, focus starts on No, Escape answers No. Resolves true on Yes only.
    let closeAsk = null, askId = 0;
    function askDisconnect(button, name) {
      if (closeAsk) closeAsk(false);
      return new Promise(resolve => {
        const id = `disconnect-ask-${++askId}`;
        const yes = h('button', { class: 'button primary small', type: 'button' }, 'Yes, disconnect');
        const no = h('button', { class: 'button secondary small', type: 'button' }, 'No, go back');
        const box = h('div', { class: 'inpage-confirm', role: 'alertdialog', 'aria-labelledby': id }, h('p', { id }, `Disconnect ${name}? It stops working with your account straight away.`), h('div', { class: 'actions-row' }, yes, no));
        const onKey = e => { if (e.key === 'Escape') { e.stopPropagation(); done(false); } };
        const done = answer => { closeAsk = null; box.removeEventListener('keydown', onKey); box.remove(); resolve(answer); if (button.isConnected) button.focus(); };
        box.addEventListener('keydown', onKey);
        yes.addEventListener('click', () => done(true));
        no.addEventListener('click', () => done(false));
        closeAsk = done;
        button.parentElement.append(box);
        no.focus();
      });
    }
    async function connectedSection(opts = {}) {
      const error = errorLine();
      const list = h('div');
      async function draw() {
        let rows;
        try { rows = await data.myConnectedAis(); } catch (err) { list.replaceChildren(h('p', { class: 'form-note' }, err.message)); return; }
        list.replaceChildren(rows.length ? h('ul', { class: 'project-list connected-list' }, rows.map(r => h('li', {},
          h('strong', {}, r.client_name || r.client_id), r.redirect_label ? h('span', { class: 'meta' }, ` (${r.redirect_label})`) : '', h('span', { class: 'meta' }, ` connected ${date(r.connected_at)}, last used ${ago(r.last_used_at)}, ${callsLine(r.calls_30d)}`),
          h('p', { class: 'form-note' }, (r.scopes || []).map(scopeWord).join('; ') || 'No permissions.'),
          h('button', { class: 'button secondary small', type: 'button', onclick: async event => {
            const button = event.currentTarget;
            if (!(await askDisconnect(button, r.client_name || 'this AI'))) return;
            error.hidden = true;
            await busy(button, 'Disconnecting…', async () => {
              try { await data.disconnectAi(r.client_id); await draw(); const said = h('p', { class: 'form-note', role: 'status', tabindex: '-1' }, `${r.client_name || 'The AI'} is disconnected.`); list.prepend(said); said.focus(); }
              catch (err) { showError(error, err); }
            });
          } }, 'Disconnect')))) : h('p', { class: 'form-note' }, 'No AI is connected to your account.'));
      }
      await draw();
      // Connect an AI: a button that opens the steps. The list refreshes when the person comes back to this tab, so a new AI shows up after Allow without a reload.
      const address = connectorAddress(window.ryagramConfig), how = h('div', { class: 'connect-how', hidden: true });
      const copyNote = h('p', { class: 'form-note', role: 'status' });
      const want = opts.open === 'chatgpt' ? 'chatgpt' : 'claude';                // the door sends people here with ?connect=claude|chatgpt: the steps open on that assistant
      const toggle = h('button', { class: 'button secondary', type: 'button', 'aria-expanded': 'false', 'data-key': 'connect-an-ai', onclick: () => {
        how.hidden = !how.hidden; toggle.setAttribute('aria-expanded', String(!how.hidden));
      } }, 'Connect an AI');
      const group = k => { const g = CONNECT_STEPS[k]; return h('details', { class: 'connect-app', open: k === want }, h('summary', {}, g.label),
        h('p', { class: 'form-note' }, g.note), h('ol', {}, g.steps.map(t => h('li', {}, t)))); };
      how.append(
        address ? h('div', { class: 'connect-address' }, h('p', {}, h('strong', {}, 'Ryagram’s connector address')),
          h('p', {}, h('code', { 'data-key': 'connector-address' }, address), ' ', h('button', { class: 'button secondary small', type: 'button', 'data-key': 'copy-address', onclick: async () => {
            try { await navigator.clipboard.writeText(address); copyNote.textContent = 'Copied. Paste it where the steps say “the address”.'; } catch { copyNote.textContent = 'Could not copy. Select the address and copy it by hand.'; }
          } }, 'Copy')), h('p', { class: 'form-note' }, ADDRESS_TIP), copyNote)
          : h('p', { class: 'form-note' }, 'The connector address is not available on this page. Write to hello@ryagram.com and we will send it.'),
        group('claude'), group('chatgpt'),
        h('p', { class: 'form-note' }, AFTER_ALLOW));
      const again = () => {
        if (!list.isConnected) { window.removeEventListener('focus', again); document.removeEventListener('visibilitychange', again); return; }        // the page moved on
        if (!how.hidden && !document.hidden) draw();
      };
      window.addEventListener('focus', again); document.addEventListener('visibilitychange', again);
      const sec = h('section', { class: 'account-section', 'aria-labelledby': 'acct-ais' }, h('h2', { id: 'acct-ais' }, 'Connected AIs'),
        h('p', { class: 'form-note' }, 'An AI you connect acts as your Ryagram account. It cannot spend your credits. Disconnecting stops it at once.'), list, h('p', {}, toggle), how, error);
      if (opts.open) { how.hidden = false; toggle.setAttribute('aria-expanded', 'true'); setTimeout(() => { if (sec.isConnected) sec.scrollIntoView({ block: 'start' }); }, 80); }
      return sec;
    }

    // An account that is not invited and follows a consent link: one plain line, not a blank page (CC1 LOW-2). The server has already refused it; this only says why.
    // The gate says no for several reasons and the generic line fits all but one: an ADMINISTRATOR account can never be connected (by design, connect_person_ok), and "write to us to ask for it" is wrong for it.
    // So the page asks the server for its own reason once, for this request, and shows the server's true sentence only when it is the administrator one; any other answer, or an error, keeps the plain line.
    // (CONNECT 12-06: Ryan, signed in as his administrator account, was told "not open to your account yet" on ryagram.com; the sentence below was always meant to be shown and the gate answered first.)
    async function inviteOnlyView(requestId) {
      let line = INVITE_ONLY, note = null;
      const email = await signedInEmail();                                                                  // WHICH account was refused, in words, with the way out (the same button as the consent page: sign out, same request address)
      if (requestId) {
        try {
          const c = await data.connectConsentCheck(requestId);
          if (c && typeof c.reason === 'string' && ADMIN_REASON.test(c.reason)) { line = c.reason; note = 'Sign in with a regular account to connect an AI.'; }
        } catch { /* the plain line stays */ }
      }
      return [h('a', { href: '#/', class: 'back' }, '← All projects'), h('h1', { tabindex: '-1' }, 'Connect an AI'), h('p', { class: 'form-intro', role: 'status' }, line), note ? h('p', { class: 'form-note' }, note) : null,
        email ? h('section', { class: 'consent-account', 'data-key': 'consent-account' }, h('p', {}, 'You are signed in as ', h('strong', { 'data-key': 'consent-email' }, email), '.'), switchButton()) : null].filter(Boolean);
    }

    return { consentView, connectedSection, inviteOnlyView };
  }

  window.ryagramConnect = { CONNECT_STEPS, connectorAddress, AFTER_ALLOW, ADDRESS_TIP, INVITE_ONLY, shownScopes, UNKNOWN_ADDRESS, expiry, EXPIRED, create, SCOPE_WORDS, ALWAYS, requestFromHash, scopeWord, safeRedirect, hostOf, ago, callsLine, REQUEST };
})();
