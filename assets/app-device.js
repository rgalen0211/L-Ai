// Signing a computer in to a Ryagram account: the device-approval page (#/device) and the account page's "Computers signed in" list with Remove.
//
// DRAFT against a MOCK backend (WEB, r9 M2, 2026-10-20): the real device-code functions are CONNECT's and WORKER's and do not exist yet, so the four data calls here
// (deviceRequestCheck, deviceDecide, myComputers, removeComputer) are placeholders whose names and shapes are proposals. The page is OFF (desktopApp: false) and live is untouched.
//
// What the page guarantees, from CC1's 13:20 and 13:34 reviews: it shows a code the person TYPED or followed from a link, and says to approve only a code that is on THEIR OWN screen right
// now (someone can start a code on their own computer and send the link); the computer's name comes from the app, so it is untrusted text, shown as "It calls itself"; it shows when the
// code was asked for and, if the server knows, roughly where; Approve turns off once the code has ended; nothing is sent when the page opens except a check; and the page never sees a token.
// Everything from the server goes in as text nodes, never as HTML.
(() => {
  // The user code: 8 characters from an alphabet with no look-alikes (no 0, O, 1, I or L), shown as XXXX-XXXX.
  const ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
  const CODE = new RegExp(`^[${ALPHABET}]{8}$`);
  const EXPIRED = 'This code has ended. Start again in the Ryagram app.';
  const BAD_CODE = "That code doesn't look right. Codes never use the letters O, I or L or the numbers 0 or 1. Check the app and try again.";
  // WORKER's rev2 draft (191fc78): device_request_check returns { state: 'unknown' | 'used' | 'expired' | 'pending', computer_name, requested_at, rough_location, expires_at } instead of raising.
  const STATE_WORDS = { unknown: 'That code was not found. Check the code in the app and type it again.', used: 'That code has already been used.', expired: 'This code has ended. Start again in the Ryagram app.' };
  const WARN = 'Approve only if this code is on YOUR screen right now, in the Ryagram app you just opened. If someone sent you this link or code, press Deny.';

  // ---------------------------------------------------------------- pure helpers (tested in node)
  const normalizeCode = text => {
    const s = String(text || '').toUpperCase().replace(/[\s-]+/g, '');
    return CODE.test(s) ? s : null;
  };
  const showCode = c => `${c.slice(0, 4)}-${c.slice(4)}`;
  // #/device or #/device?code=ABCD-2345 (hyphen optional, any case). Anything else is not this page.
  const codeFromHash = hash => {
    const m = /^#\/device(?:\?code=([A-Za-z0-9-]+))?$/.exec(hash || '');
    if (!m) return { page: false, code: null, bad: false };
    const code = m[1] ? normalizeCode(m[1]) : null;
    return { page: true, code, bad: !!m[1] && !code };               // a code in the link that is not a real code is said so, not silently dropped
  };
  // A computer just approved has not been heard from yet; that must not read like a failure (FACES 16:12 fix 4): "waiting for the app to finish signing in" for the first 3 minutes, "not seen yet" only after that.
  function seenWords(r, now = Date.now()) {
    if (r.last_used_at) return now - Date.parse(r.last_used_at) < 120000 ? 'last used just now' : 'last seen ' + ago(r.last_used_at, now);
    const minutes = (now - Date.parse(r.created_at)) / 60000;
    return Number.isFinite(minutes) && minutes < 3 ? 'waiting for the app to finish signing in' : 'not seen yet';
  }
  const ago = (iso, now = Date.now()) => {
    if (!iso) return 'never';
    const d = Math.max(0, Math.round((now - Date.parse(iso)) / 86400000));
    return d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  };
  // A code lives about 10 minutes (CC1). The page says when it ends, warns with 2 minutes left, and turns Approve off once it has ended.
  function expiry(iso, now = Date.now()) {
    const end = Date.parse(iso);
    if (!Number.isFinite(end)) return { state: 'unknown', text: '' };
    const left = end - now;
    if (left <= 0) return { state: 'expired', text: EXPIRED };
    const at = new Date(end).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    const mins = Math.max(1, Math.ceil(left / 60000));
    if (left <= 2 * 60000) return { state: 'soon', text: `This code ends at ${at}, in ${mins} minute${mins === 1 ? '' : 's'}. Decide now, or start again in the app.` };
    return { state: 'ok', text: `This code ends at ${at}.` };
  }

  // The release is ready only when it carries an https address, a file name and a 64-hex SHA-256 (Ryan fills assets/windows-release.js when he hosts the file).
  function windowsReady(rel) {
    return !!rel && typeof rel.url === 'string' && /^https:\/\/[^\s]+$/.test(rel.url) && typeof rel.fileName === 'string' && /^[A-Za-z0-9._ -]{1,80}$/.test(rel.fileName) && typeof rel.sha256 === 'string' && /^[0-9a-f]{64}$/.test(rel.sha256);
  }

  // How much room the unzipped app needs, said from the release record so it cannot go stale (CONNECT 20:02 found 'about 582 MB' on a 736 MB bundle). The record's unpackedMb is the app unzipped;
  // the listening model is separate (Balanced, 464 MB); the free-space figure is the two together in tenths of a GB, plus a tenth of headroom. With no usable unpackedMb it gives NO number, never a wrong one.
  const MODEL_MB = 464;
  const unpackedOk = rel => !!rel && Number.isInteger(rel.unpackedMb) && rel.unpackedMb >= 1 && rel.unpackedMb <= 20000;
  const freeGb = unpackedMb => (Math.ceil((unpackedMb + MODEL_MB) / 100) + 1) / 10;
  const spaceWords = rel => (unpackedOk(rel)
    ? `It needs about ${rel.unpackedMb} MB unpacked, plus the listening model (Balanced is about ${MODEL_MB} MB): about ${freeGb(rel.unpackedMb)} GB free in all.`
    : `It needs room for the unzipped app and the listening model (Balanced is about ${MODEL_MB} MB).`);

  // SETUP EXE RECORDS (WEB 11-28, CONNECT's installer plan 11-27 section 4 item 2 and section 6; Ryan 23:49: a direct download from our own site, UNSIGNED for now). A record whose file name is
  // Ryagram-Setup-<version>.exe is a setup program, not a zip: the card then shows the file name and SHA-256 beside the button and the six steps of "If Windows warns you" in place of the unzip steps.
  // A .zip record keeps the zip steps exactly as before.
  const SETUP_NAME = /^Ryagram-Setup-[A-Za-z0-9._-]+\.exe$/;
  // WEB 12-03: a record that carries the exact byte count (sizeBytes) shows it as the real file's size, e.g. "185.2 MB (194,187,072 bytes)" (MB as Windows shows it: bytes / 1,048,576); an older record shows "about N MB." as before.
  const sizeLine = rel => (Number.isInteger(rel.sizeBytes) && rel.sizeBytes > 0 ? `${(rel.sizeBytes / 1048576).toFixed(1)} MB (${String(rel.sizeBytes).replace(/\B(?=(\d{3})+(?!\d))/g, ',')} bytes)` : `about ${rel.sizeMb} MB.`);
  const isSetup = rel => !!rel && typeof rel.fileName === 'string' && SETUP_NAME.test(rel.fileName);

  // THE DOOR (WEB 11-28). The server's eligibility is already live (migration 000300: request_app_download also lets in an account with Compilations on, keeping tester and admin). What is NOT live is the FILE: BUILDER's migration
  // 20261128000300_app_setup_exe (app_releases.file_name may end in .exe) and CONNECT's release record. The card must not appear for a Compilations account until the node, the connector and this page are all live, so the button stays behind
  // this constant (testers keep theirs). Flip it to true only when an active .exe release row exists.
  // The one other way it is true is the mock: tests/fake-supabase.js sets window.ryagramAppDoorMock for ?appdoor (never in the live page, which does not load the mock).
  // 12-03 (launch, FOR RYAN'S YES): TRUE. The setup file is hosted (R2, CONNECT's PASS 22:05) and the committed record names it; with the Compilations flip every account sees the card, so the card now shows the plain file link. Undo: false.
  const APP_DOWNLOAD_COMPILATIONS_DOOR = true;
  const doorOpen = () => (typeof window !== 'undefined' && window.ryagramAppDoorMock === false) ? false : (APP_DOWNLOAD_COMPILATIONS_DOOR === true || (typeof window !== 'undefined' && window.ryagramAppDoorMock === true));      // the mock may also force it CLOSED (?doorshut, tests only) so the closed state stays tested
  // FOR RYAN'S YES (DRAFT, WEB 11-28): the honest line while the setup file is not released (BUILDER 11-28: the server's door for a Compilations account is already live, so this is about the FILE, not the account). It is the whole card
  // for an account the button is not on for: no button, no file, no steps.
  const NOT_OPEN = 'The Ryagram app is not ready to download yet.';
  // The screenshot of the real Windows warning: there is NONE yet and none is invented (the stranger's walk, plan section 7, takes it). When a real file is committed, put its address here and the card shows it.
  const WARNING_SHOT = null;

  // FOR RYAN'S YES (DRAFT): every sentence below is new public wording, copied from CONNECT's plan section 6 (proposals/CONNECT-INSTALLER-PLAN-1127.md) and listed in docs/app-download-card-words-1127.md.
  // It is true only while the setup is unsigned; the real dialog must be seen and screenshotted before these words are final.
  const WARN_INTRO = 'Windows may warn you before it opens the Ryagram setup, because the file is new and not yet widely downloaded. Check that the file name and size are the ones on this page, then go on.';
  // FOR RYAN'S YES (RENDERER 11-28 rules): SHA_NOTE says honestly what the SHA-256 is for (a damaged download, NOT a swapped file: this site serves both) and never calls it a signature; UPDATE_NOTE says the app updates only by installing a newer setup.
  const SHA_NOTE = 'The SHA-256 shows that the file was not damaged on its way to you. It cannot show who made the file, because this same site gives you both.';
  // FOR RYAN'S YES (coordinator's draft, Ryan 12-04 07:5x): the "Why an app?" line shown next to the download button, on this card and on /download/ (the same words, kept in step by tests/why-an-app-1204.test.mjs).
  const WHY_APP = "Ryagram's app does the heavy lifting on your own computer, so your videos never leave it: nothing is uploaded, there are no file-size limits, and it's free to run. Your AI plans the film; the app finds the moments in your own library and builds it.";
  const UPDATE_NOTE = 'Ryagram does not update itself and does not download new program code. To update it, install a newer setup from this page; it upgrades the Ryagram you already have in place.';
  const warnSteps = rel => {
    const file = rel && isSetup(rel) ? rel.fileName : 'Ryagram-Setup-<version>.exe';
    return [
      ['Download the setup from this page. Its file name and its SHA-256 are shown next to the button. To check them, open PowerShell in the folder you downloaded to and paste: ', { code: `Get-FileHash ${file} -Algorithm SHA256` }, '. The 64 characters must match the ones on this page. If they do not, delete the file and do not run it.'],
      ['When you open it, Windows may show a blue window, "Windows protected your PC". Press ', { strong: 'More info' }, '. It then shows the file name and "Publisher: Unknown publisher". If the file name is the one on this page, press ', { strong: 'Run anyway' }, '.'],
      ['If anyone else, anywhere else, ever asks you to press Run anyway for a different file, say no.'],
      ['Windows 11 has a feature called Smart App Control. If it is on, Windows may refuse to open the setup at all and show no Run anyway button. We do not ask you to turn a security feature off. If you see that message, write to us at the address on the Help page and we will help you another way.'],
      ['The setup puts Ryagram in a folder you choose (it suggests a D: drive if you have one), adds one Start-menu entry, and adds an entry to Windows\' list of installed apps. You can remove it from there at any time; the setup asks whether to keep your films.'],
      ['The first time you open Ryagram it shows a short code. You approve the code on ryagram.com while signed in there. No password is typed into the app. It then offers to download the listening model (about 464 MB, once).']
    ];
  };

  // THE INVITE-ONLY DOWNLOAD (CONNECT's app-download function, Cloudflare R2, Ryan 2026-10-26 20:26). A record whose url is the function's own address makes the card's link a BUTTON: pressing it asks the
  // function (with the person's session) for a short-lived link, and the browser is sent there. Nothing is asked until the button is pressed. The page follows ONLY an https link on R2's own address.
  const APP_DOWNLOAD_FN = /^https:\/\/[a-z0-9-]+\.supabase\.co\/functions\/v1\/app-download$/;
  const viaDownloadFunction = rel => windowsReady(rel) && APP_DOWNLOAD_FN.test(rel.url);
  const R2_HOST = /^[a-z0-9]+\.r2\.cloudflarestorage\.com$/;
  // The function's answer is data, not instructions: {url, expires_in?}. Anything that is not an https link on R2's own address, with no credentials in it, is refused.
  function parseDownloadAnswer(a) {
    const bad = () => { throw new Error('Couldn’t get the download link.'); };
    if (!a || typeof a !== 'object' || typeof a.url !== 'string' || a.url.length > 2048 || /[\s<>"']/.test(a.url)) bad();
    let u;
    try { u = new URL(a.url); } catch { bad(); }
    if (u.protocol !== 'https:' || u.username || u.password || !R2_HOST.test(u.hostname) || u.port) bad();
    const s = Number(a.expires_in);
    return { url: u.href, minutes: Number.isFinite(s) && s >= 60 && s <= 3600 ? Math.round(s / 60) : null };
  }
  // One plain sentence for each refusal the function can give (CONNECT 20:35). The function's own plain sentence is shown first (as text, trimmed); this table is the fallback when it sent none.
  const downloadErrorWords = status => ({
    401: 'Sign in again, then press the button.',
    403: 'This download is for invited tester accounts.',
    404: 'The download is not ready yet.',
    429: 'You have asked for this download several times today. Try again tomorrow, or write to us if you need it sooner.',
    503: 'The download is not switched on yet. Try again later.'
  }[Number(status)] || 'Couldn’t get the download link just now. Try again in a minute.');

  // The admin form's own pre-check (the server checks again; WORKER's draft needs 3 to 300 characters of reason). A courtesy, never the gate.
  const REASON_MIN = 3, REASON_MAX = 300;
  function checkTesterForm(email, reason) {
    const e = String(email || '').trim(), r = String(reason || '').trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e)) return 'Type the account email, like name@example.com.';
    if (r.length < REASON_MIN) return 'Say why, in a few words.';
    if (r.length > REASON_MAX) return `Keep the reason under ${REASON_MAX + 1} characters.`;
    return null;
  }

  // ---------------------------------------------------------------- the screens
  function create(ctx) {
    const { h, data, busy, showError, errorLine, date, whoami } = ctx;
    const navigate = ctx.navigate || (url => { window.location.assign(url); });             // the browser is sent to the download link (injected in tests)

    // ---- the approval page
    async function deviceView(prefill, bad) {
      const back = h('a', { href: '#/', class: 'back' }, '← All projects');
      const error = errorLine();
      const out = h('div', { class: 'device-out', 'aria-live': 'polite' });
      const input = h('input', { id: 'device-code', type: 'text', maxlength: '12', autocomplete: 'off', spellcheck: 'false', 'aria-describedby': 'device-code-note', value: prefill ? showCode(prefill) : '' });
      const check = h('button', { class: 'button primary', type: 'button' }, 'Check this code');
      const formBox = h('div', { class: 'device-form' });
      const heading = h('h1', { tabindex: '-1' }, 'Approve this computer?');

      async function show(code) {
        let c;
        // the server stores the code as XXXX-XXXX, so that is the form we send (found by the local end-to-end run)
        try { c = await data.deviceRequestCheck(showCode(code)); } catch (err) { out.replaceChildren(h('p', { class: 'app-error', role: 'alert' }, err.message)); return; }
        const named = c && (c.computer_name || c.device_name);
        if (!c || (c.state && c.state !== 'pending') || !named) {                                 // only a pending code shows facts; the others say why in words
          out.replaceChildren(h('p', { class: 'app-error', role: 'alert' }, (c && STATE_WORDS[c.state]) || 'That code can’t be used.'), h('p', { class: 'form-note' }, 'Nothing was approved. You can close this page.'));
          return;
        }
        let me = '';
        try { me = whoami ? String(await whoami() || '') : ''; } catch { me = ''; }                // which account the computer would join (CC1 13:48)
        const approve = h('button', { class: 'button primary', type: 'button' }, 'Approve this computer');
        const deny = h('button', { class: 'button secondary', type: 'button' }, 'Deny');
        const expiryLine = h('p', { class: 'form-note device-expiry', role: 'status' });
        const decide = async (button, yes) => {
          error.hidden = true;
          await busy(button, yes ? 'Approving…' : 'Denying…', async () => {
            try {
              const r = await data.deviceDecide(showCode(code), yes);
              approve.disabled = deny.disabled = true;
              formBox.hidden = true;                                                                  // the answer is given: no form left that looks unfinished
              const until = r && r.expires_at ? date(r.expires_at) : r && r.token_days ? date(new Date(Date.now() + Number(r.token_days) * 86400000).toISOString()) : null;
              heading.textContent = yes ? 'This computer is signed in' : 'Nothing was signed in';              // the answer replaces the question (FACES 16:12 fix 1)
              heading.focus();
              out.replaceChildren(yes
                ? h('div', { class: 'device-done', role: 'status' }, h('p', { class: 'device-consent' }, until ? `It works until ${until}.` : 'It works for 30 days.'),
                    h('p', { class: 'device-consent' }, 'Go back to the Ryagram app. You can close this tab.'), h('p', { class: 'form-note' }, 'You can remove this computer any time: Account, then Computers signed in.'))
                : h('div', { class: 'device-done', role: 'status' }, h('p', { class: 'device-consent' }, 'If you did not start this, you can ignore it.')));
            } catch (err) { showError(error, err); }
          });
        };
        approve.addEventListener('click', () => decide(approve, true));
        deny.addEventListener('click', () => decide(deny, false));
        const tick = () => {
          const e = expiry(c.expires_at);
          expiryLine.textContent = e.text;
          expiryLine.className = `form-note device-expiry${e.state === 'soon' || e.state === 'expired' ? ' device-expiry-warn' : ''}`;
          if (e.state === 'expired') { approve.disabled = true; approve.title = EXPIRED; }
          return e.state;
        };
        if (tick() !== 'expired' && c.expires_at) {
          const timer = setInterval(() => { if (!expiryLine.isConnected || tick() === 'expired') clearInterval(timer); }, 15000);
        }
        out.replaceChildren(
          h('p', { class: 'device-warn', role: 'note' }, h('strong', {}, 'Check before you approve. '), WARN),
          h('dl', { class: 'device-facts' },
            h('dt', {}, 'The name it gave itself (not checked)'), h('dd', {}, String(named).slice(0, 80)),
            h('dt', {}, 'Asked at'), h('dd', {}, (c.requested_at || c.asked_at) ? new Date(c.requested_at || c.asked_at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : 'not known'),
            h('dt', {}, 'Roughly where (a guess from its network)'), h('dd', {}, (c.rough_location || c.approx_place) ? String(c.rough_location || c.approx_place).slice(0, 80) : 'not known')),
          me ? h('p', { class: 'device-who' }, 'You are signed in as ', h('strong', {}, me.slice(0, 120)), '. This computer will join this account. Not you? Sign out first.') : '',
          h('p', { class: 'device-consent' }, 'If you approve, this computer can make films for you for 30 days. It cannot spend your credits or change your account. You can remove it any time.'),
          h('p', { class: 'form-note' }, 'Approve signs this computer in. Deny signs nothing in.'),
          expiryLine, h('div', { class: 'actions-row' }, approve, deny));
      }

      check.addEventListener('click', async () => {
        error.hidden = true;
        const code = normalizeCode(input.value);
        if (!code) { showError(error, new Error(BAD_CODE)); return; }
        await busy(check, 'Checking…', () => show(code));
      });
      input.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); check.click(); } });
      if (prefill) show(prefill);                    // a link carried the code: look it up (a check only; nothing is approved until a button is pressed)
      formBox.append(h('label', { for: 'device-code' }, 'The code shown in the app'), input,
        h('p', { id: 'device-code-note', class: 'form-note' }, 'Eight characters, like ABCD-2345.'), h('div', { class: 'actions-row' }, check));
      return [back, heading,
        // With a code (from the app's link): what is being asked. Without one: what this page is for, and the way out (live ride 10-26: a person landed here with an empty box and nothing to do).
        (prefill || bad ? h('p', { class: 'form-intro' }, 'The Ryagram app on a computer is asking to sign in to your account.')
          : [h('p', { class: 'form-intro' }, 'Only needed if the Ryagram desktop app showed you a code.'), h('p', {}, h('a', { class: 'button primary', id: 'device-back', href: '#/' }, 'Back to my films'))]),
        (bad ? h('p', { class: 'app-error', role: 'alert' }, BAD_CODE) : null),
        formBox, error, out];
    }

    // ---- the account page's list
    async function computersSection() {
      const error = errorLine();
      const list = h('div');
      const tester = data.myLocalCompute ? await data.myLocalCompute() : false;                  // a tester's films render on their own computer
      if (!tester) {                                                                           // CC1 16:24 point 5: only a flagged account (or one that already has a computer) sees this section
        let mine = [];
        try { mine = (await data.myComputers()).filter(r => !r.revoked_at); } catch { mine = []; }
        if (!mine.length) return null;
      }
      async function draw() {
        let rows;
        try { rows = (await data.myComputers()).filter(r => !r.revoked_at); } catch (err) { list.replaceChildren(h('p', { class: 'form-note' }, err.message)); return; }
        list.replaceChildren(rows.length ? h('ul', { class: 'project-list connected-list' }, rows.map(r => h('li', {},
          h('strong', {}, String(r.computer_name || r.device_name || r.name || 'A computer').slice(0, 80)),
          h('span', { class: 'meta' }, ` added ${date(r.created_at)}, ${seenWords(r)}, works until ${date(r.expires_at)}`),
          h('button', { class: 'button secondary small', type: 'button', onclick: async event => {
            if (!confirm(`Remove ${r.computer_name || r.device_name || r.name || 'this computer'}? It is signed out straight away.`)) return;
            error.hidden = true;
            await busy(event.currentTarget, 'Removing…', async () => {
              try { await data.removeComputer(r.id); await draw(); list.prepend(h('p', { class: 'form-note', role: 'status' }, `${r.computer_name || r.device_name || r.name || 'The computer'} is removed.`)); }
              catch (err) { showError(error, err); }
            });
          } }, 'Remove this computer')))) : h('p', { class: 'form-note' }, tester ? 'No computer is signed in. Your films wait until you sign one in with the Ryagram app.' : 'No computer is signed in to your account.'));
      }
      await draw();
      return h('section', { class: 'account-section', 'aria-labelledby': 'acct-computers' }, h('h2', { id: 'acct-computers' }, 'Computers signed in'),
        tester ? h('p', { class: 'device-tester', role: 'note' }, h('strong', {}, 'Your films are made on your own computer. '), 'It is a computer you sign in here, not Ryagram’s machine, and it costs you no credits. If none is signed in, your film waits.') : null,
        h('p', { class: 'form-note' }, 'Computers where you use the Ryagram app. Removing one signs it out at once.'), list, error);
    }

    // ---- who may see the app card, and who may press its button (WEB 11-28; CONNECT's installer plan section 4 item 2).
    // SEE it: a tester (the flag, as before) OR an account whose Compilations switch is on (the same signal the Compilations page uses: featureOn('compilations'), or my_departments() naming it as working).
    // PRESS the button: a tester (the server lets testers in today) OR a Compilations account once the server door is open (APP_DOWNLOAD_COMPILATIONS_DOOR). Every failure reads as "no".
    async function appAccess() {
      let tester = false;
      try { tester = data.myLocalCompute ? (await data.myLocalCompute()) === true : false; } catch { tester = false; }
      let compilations = !!(window.ryagramSwitches && window.ryagramSwitches.featureOn('compilations') === true);
      if (!compilations && typeof data.myDepartments === 'function') {
        try { const rows = await data.myDepartments(); compilations = Array.isArray(rows) && rows.some(r => r && r.id === 'compilations' && r.status === 'working'); } catch { compilations = false; }
      }
      return { tester, compilations, show: tester || compilations, button: tester || (compilations && doorOpen()) };
    }

    // ---- "Ryagram for Windows": the download card, for testers and for accounts with Compilations on (NEXT-WEB 118; Ryan 17:12 and 17:18: download, double-click, done; WEB 11-28: Compilations accounts).
    // Everything the card says about the file comes from window.ryagramWindowsApp (assets/windows-release.js): until Ryan hosts the file the button is OFF and says so. The card makes no network call
    // when it is drawn. A record pointing straight at a file gives a plain link; a record pointing at the app-download function gives a BUTTON that asks it for a short-lived link when pressed (invite-only, R2).
    // The personal-use notice has a slot (hidden until the lawyer's wording is put in; no session writes it).
    // An account with Compilations but no way in yet gets the heading and one honest line (NOT_OPEN), never a button the server would refuse.
    async function windowsAppSection() {
      const access = await appAccess();
      if (!access.show) return null;                                                          // neither a tester nor a Compilations account: no card
      if (!access.button) return h('section', { class: 'account-section windows-card', 'aria-labelledby': 'acct-windows' }, h('h2', { id: 'acct-windows' }, 'Ryagram for Windows'),
        h('p', { class: 'form-note windows-not-open', role: 'status', 'aria-live': 'polite' }, NOT_OPEN));
      const rel = (typeof window !== 'undefined' && window.ryagramWindowsApp) || {};
      const ready = windowsReady(rel);
      const setup = ready && isSetup(rel);
      const name = ready ? rel.fileName : 'the file';
      // The invite-only download: a button that asks the function for a short-lived link when pressed (and makes no request before). The plain-link mode below stays for a record that points straight at a file.
      const downloadStatus = h('p', { class: 'form-note windows-download-status', role: 'status', 'aria-live': 'polite' });
      const downloadButton = viaDownloadFunction(rel) ? h('button', { class: 'button primary', type: 'button', id: 'windows-download', onclick: async event => {
        downloadStatus.replaceChildren();
        await busy(event.currentTarget, 'Getting your link…', async () => {
          try {
            const got = parseDownloadAnswer(await data.requestAppDownload());
            downloadStatus.replaceChildren('Your download is starting. If it does not, use this link', got.minutes ? ` (it works for ${got.minutes} minutes)` : '', ': ',
              h('a', { href: got.url, rel: 'noopener', id: 'windows-download-link' }, 'Download Ryagram for Windows'), '.');
            navigate(got.url);
          } catch (err) { downloadStatus.replaceChildren(h('span', { class: 'app-error', role: 'alert' }, (err && err.serverWords) || downloadErrorWords(err && err.status))); }
        });
      } }, 'Download Ryagram for Windows') : null;
      const facts = h('dl', { class: 'windows-facts' },
        h('dt', {}, 'File'), h('dd', {}, ready ? h('code', {}, rel.fileName) : 'shown here when the file is ready'),
        h('dt', {}, 'Size'), h('dd', {}, ready && (rel.sizeMb || rel.sizeBytes) ? (setup ? sizeLine(rel) : `about ${rel.sizeMb} MB. The listening model is downloaded separately, the first time you run it.`) : 'shown here when the file is ready'),
        h('dt', {}, 'SHA-256'), h('dd', {}, ready ? h('code', { class: 'windows-sha' }, rel.sha256) : 'shown here when the file is ready'));
      const button = downloadButton ? h('div', {}, downloadButton, downloadStatus)
        : ready
        ? h('a', { class: 'button primary', href: rel.url, rel: 'noopener', download: rel.fileName }, 'Download Ryagram for Windows')
        : h('div', {}, h('button', { class: 'button primary', type: 'button', disabled: true }, 'Not ready yet'), h('p', { class: 'form-note' }, 'The download appears here when it is ready.'));
      const mac = window.ryagramMacNote && window.ryagramMacNote.on(window.ryagramConfig) ? [h('p', { class: 'form-note windows-mac-note', role: 'note' }, window.ryagramMacNote.LINES.join(' '))] : [];
      const notice = h('p', { class: 'form-note windows-notice', hidden: !(rel.personalUseNotice), 'data-slot': 'personal-use-notice' }, rel.personalUseNotice ? String(rel.personalUseNotice).slice(0, 1200) : '');
      if (setup) {                                                                            // a SETUP EXE: the six steps of "If Windows warns you" (FOR RYAN'S YES, DRAFT), no unzip
        const piece = x => (typeof x === 'string' ? x : x.code ? h('code', {}, x.code) : h('strong', {}, x.strong));
        return h('section', { class: 'account-section windows-card windows-setup', 'aria-labelledby': 'acct-windows' }, h('h2', { id: 'acct-windows' }, 'Ryagram for Windows'),
          h('p', { class: 'form-note' }, 'The Ryagram app for your Windows computer. Your films are made on it.'),
          ...mac, facts, h('p', { class: 'form-note windows-sha-note' }, SHA_NOTE), h('p', { class: 'form-note windows-why', 'data-slot': 'why-an-app' }, h('strong', {}, 'Why an app? '), WHY_APP), button,
          h('p', { class: 'windows-warn-intro' }, h('strong', {}, WARN_INTRO)),
          h('ol', { class: 'windows-steps windows-warn-steps' }, warnSteps(rel).map(parts => h('li', {}, ...parts.map(piece)))),
          ...(WARNING_SHOT ? [h('img', { class: 'windows-warn-shot', src: WARNING_SHOT, alt: 'The Windows window that says Windows protected your PC, with the More info link.', loading: 'lazy' })] : []),
          h('p', { class: 'form-note' }, 'Films from your own clips need nothing more. Films you order on the website and make on this computer also need Google Chrome installed and about 5 GB of free memory (Edge is untested).'),
          h('p', { class: 'form-note windows-update-note' }, UPDATE_NOTE),
          h('p', { class: 'form-note' }, 'To sign this computer out, press Remove this computer in the "Computers signed in" list just below this card.'),
          notice);
      }
      return h('section', { class: 'account-section windows-card', 'aria-labelledby': 'acct-windows' }, h('h2', { id: 'acct-windows' }, 'Ryagram for Windows'),
        h('p', { class: 'form-note' }, 'The Ryagram app for your Windows computer. Your films are made on it.'),
        ...mac, facts, button,
        h('ol', { class: 'windows-steps' },
          h('li', {}, h('strong', {}, 'Download '), `${name} and unzip it into a folder on a drive with room to spare (right-click, Extract all). ${spaceWords(rel)}`),
          h('li', {}, h('strong', {}, 'Check it. '), 'Optional, but do it: open PowerShell in the folder you downloaded to and paste this line: ', h('code', {}, `Get-FileHash ${ready ? rel.fileName : '<the file>'} -Algorithm SHA256`),
            '. The 64 characters it prints must equal the SHA-256 above.'),
          h('li', {}, h('strong', {}, 'Open it. '), 'In the unzipped folder, double-click ', h('strong', {}, 'Open Ryagram'), ' (it looks like a small window or gear icon, and it is the only file to double-click; the folder holds many). The first time, Windows may say "Windows protected your PC": press More info, then Run anyway, ',
            h('strong', {}, 'but only if the file name is exactly '), ready ? h('code', {}, rel.fileName) : 'the one shown above', ' and the SHA-256 matches. If anyone else ever asks you to press Run anyway, say no.'),
          h('li', {}, h('strong', {}, 'First run. '), 'Press ', h('strong', {}, 'Download the listening model'), ' (Balanced is already chosen for you, about 464 MB), then press ', h('strong', {}, 'Sign in to Ryagram'), ' and approve the code on this website.')),
        h('p', { class: 'form-note' }, 'Films from your own clips need nothing more. Films you order on the website and make on this computer also need Google Chrome installed and about 5 GB of free memory (Edge is untested).'),
        h('p', { class: 'form-note' }, 'To remove it, delete the folder. To sign this computer out, press Remove this computer in the "Computers signed in" list just below this card.'),
        notice);
    }

    // ---- admin: who is a tester (an admin-only page; the server is the gate, every change is written to an audit row)
    async function testerAdminView() {
      const back = h('a', { href: '#/', class: 'back' }, '← All projects');
      const error = errorLine();
      const email = h('input', { id: 'tester-email', type: 'email', autocomplete: 'off', maxlength: '200', spellcheck: 'false' });
      const reason = h('input', { id: 'tester-reason', type: 'text', autocomplete: 'off', maxlength: String(REASON_MAX), 'aria-describedby': 'tester-reason-note' });
      const status = h('p', { class: 'form-note', role: 'status' });
      const history = h('div', { class: 'tester-history' });
      const nowBox = h('div', { class: 'tester-now' });
      async function drawHistory() {
        let rows;
        try { rows = await data.adminLocalComputeAudit(); } catch (err) { history.replaceChildren(h('p', { class: 'form-note' }, err.message)); nowBox.replaceChildren(h('h2', {}, 'Currently on'), h('p', { class: 'form-note' }, 'Not loaded: the history could not be read.')); return; }
        const on = window.ryagramDevice.currentlyOn(rows);
        nowBox.replaceChildren(h('h2', {}, 'Currently on'), on.length ? h('ul', { class: 'project-list tester-now-list' }, on.map(o => {
          const off = h('button', { class: 'button secondary small', type: 'button', 'data-turn-off': o.email, 'aria-label': `Turn off tester mode for ${o.email}` }, 'Turn off');
          off.addEventListener('click', () => busy(off, 'Turning off…', async () => {
            try { await data.adminSetLocalCompute(o.email, false, 'Turned off from the Currently on list'); status.textContent = `${o.email} is no longer a tester. The change is in the history below.`; await drawHistory(); } catch (err) { showError(error, err); }
          }));
          return h('li', {}, h('strong', {}, o.email.slice(0, 120)), h('span', { class: 'meta' }, ` on since ${new Date(o.since).toLocaleString()}`), o.why ? h('p', { class: 'form-note' }, 'Why: ', o.why.slice(0, REASON_MAX)) : null, off);
        })) : h('p', { class: 'form-note' }, 'No account is a tester right now.'));
        history.replaceChildren(rows.length ? h('ul', { class: 'project-list' }, rows.map(r => h('li', {},
          h('strong', {}, String(r.user_email || 'an account').slice(0, 120)),
          h('span', { class: 'meta' }, ` ${r.was_on ? 'on' : 'off'} to ${r.turned_on ? 'on' : 'off'} by ${String(r.set_by_email || 'an admin').slice(0, 120)}, ${new Date(r.at).toLocaleString()}`),
          h('p', { class: 'form-note' }, 'Why: ', String(r.reason || '').slice(0, REASON_MAX))))) : h('p', { class: 'form-note' }, 'No changes yet.'));
      }
      const change = async (button, on) => {
        error.hidden = true; status.textContent = '';
        const problem = checkTesterForm(email.value, reason.value);
        if (problem) { showError(error, new Error(problem)); return; }
        await busy(button, on ? 'Turning on…' : 'Turning off…', async () => {
          try {
            await data.adminSetLocalCompute(email.value, on, reason.value);
            status.textContent = `${email.value.trim()} is ${on ? 'now' : 'no longer'} a tester. The change is in the history below.`;
            reason.value = '';
            await drawHistory();
          } catch (err) { showError(error, err); }
        });
      };
      const onBtn = h('button', { class: 'button primary', type: 'button' }, 'Turn on');
      const offBtn = h('button', { class: 'button secondary', type: 'button' }, 'Turn off');
      onBtn.addEventListener('click', () => change(onBtn, true));
      offBtn.addEventListener('click', () => change(offBtn, false));
      // ---- each tester's computers (NEXT-WEB 187; behind adminTesterDevices, off; needs SQL 20261031000100)
      const devicesBox = h('div', { class: 'tester-devices' });
      async function drawDevices() {
        if (!(window.ryagramSwitches && window.ryagramSwitches.featureOn('adminTesterDevices') === true)) { devicesBox.hidden = true; return; }
        let rows;
        try { rows = window.ryagramDevice.deviceRows(await data.adminTesterDevices()); } catch (err) { devicesBox.replaceChildren(h('h2', {}, 'Their computers'), h('p', { class: 'form-note', role: 'alert' }, err.message)); return; }
        devicesBox.replaceChildren(h('h2', {}, 'Their computers'),
          rows.length ? h('ul', { class: 'project-list tester-device-list' }, rows.map(t => h('li', { class: `tester-device tester-${t.status}` },
            h('strong', {}, t.email), ' ', h('span', { class: 'meta' }, t.status === 'none' ? 'no computer signed in' : t.status === 'seen' ? 'a computer is awake' : 'no computer seen lately'),
            t.waiting ? h('p', { class: 'form-note' }, `${t.waiting} film${t.waiting === 1 ? '' : 's'} waiting for a computer.`) : h('span', {}),
            t.computers.length ? h('ul', {}, t.computers.map(c => h('li', {}, window.ryagramDevice.deviceLine(c)))) : h('span', {})))) : h('p', { class: 'form-note' }, 'No tester accounts yet.'),
          h('p', { class: 'meta' }, window.ryagramDevice.deviceNote));
      }
      await drawHistory();
      await drawDevices();
      // ---- Connect an AI (NEXT-WEB 157): the per-account right to connect an AI, beside tester mode. Same shape: an email, a reason, On or Off, the history; plus who has it now.
      const cEmail = h('input', { id: 'connect-email', type: 'email', autocomplete: 'off', maxlength: '200', spellcheck: 'false' });
      const cReason = h('input', { id: 'connect-reason', type: 'text', autocomplete: 'off', maxlength: String(REASON_MAX), 'aria-describedby': 'connect-reason-note' });
      const cStatus = h('p', { class: 'form-note', role: 'status' }), cError = errorLine();
      const cNow = h('div', { class: 'connect-now' }), cHistory = h('div', { class: 'connect-history' });
      async function drawConnect() {
        try {
          const [now, rows] = await Promise.all([data.adminConnectAccessList(), data.adminConnectAccessAudit()]);
          cNow.replaceChildren(now.length ? h('ul', { class: 'project-list' }, now.map(r => h('li', {}, h('strong', {}, String(r.user_email || 'an account').slice(0, 120))))) : h('p', { class: 'form-note' }, 'No account can connect an AI yet.'));
          cHistory.replaceChildren(rows.length ? h('ul', { class: 'project-list' }, rows.map(r => h('li', {},
            h('strong', {}, String(r.user_email || 'an account').slice(0, 120)),
            h('span', { class: 'meta' }, ` ${r.was_on ? 'on' : 'off'} to ${r.turned_on ? 'on' : 'off'} by ${String(r.set_by_email || 'an admin').slice(0, 120)}, ${new Date(r.at).toLocaleString()}`),
            h('p', { class: 'form-note' }, 'Why: ', String(r.reason || '').slice(0, REASON_MAX))))) : h('p', { class: 'form-note' }, 'No changes yet.'));
        } catch (err) { cNow.replaceChildren(h('p', { class: 'form-note' }, err.message)); }
      }
      const cChange = async (button, on) => {
        cError.hidden = true; cStatus.textContent = '';
        const problem = checkTesterForm(cEmail.value, cReason.value);
        if (problem) { showError(cError, new Error(problem)); return; }
        await busy(button, on ? 'Turning on\u2026' : 'Turning off\u2026', async () => {
          try {
            await data.adminSetConnectAccess(cEmail.value, on, cReason.value);
            cStatus.textContent = `${cEmail.value.trim()} ${on ? 'can now' : 'can no longer'} connect an AI.${on ? '' : ' Any AI already connected to that account stopped working.'} The change is in the history below.`;
            cReason.value = '';
            await drawConnect();
          } catch (err) { showError(cError, err); }
        });
      };
      const cOn = h('button', { class: 'button primary', type: 'button', 'data-key': 'connect-on' }, 'Turn on'), cOff = h('button', { class: 'button secondary', type: 'button', 'data-key': 'connect-off' }, 'Turn off');
      cOn.addEventListener('click', () => cChange(cOn, true));
      cOff.addEventListener('click', () => cChange(cOff, false));
      await drawConnect();
      const connectSection = h('section', { class: 'account-section', 'aria-labelledby': 'connect-access-h' }, h('h2', { id: 'connect-access-h' }, 'Connect an AI'),
        h('p', { class: 'form-intro' }, 'An account with this on can connect its own AI (Claude, ChatGPT) to Ryagram, and sees the Connected AIs section. Turning it off also stops any AI already connected to that account. Administrator and worker accounts cannot have it. Every change is written down.'),
        h('h3', {}, 'Who has it now'), cNow,
        h('label', { for: 'connect-email' }, 'Account email'), cEmail,
        h('label', { for: 'connect-reason' }, 'Why (a few words, saved in the history)'), cReason,
        h('p', { id: 'connect-reason-note', class: 'form-note' }, `${REASON_MIN} to ${REASON_MAX} characters.`),
        h('div', { class: 'actions-row' }, cOn, cOff), cStatus, cError,
        h('h3', {}, 'History'), cHistory);
      return [back, h('h1', { tabindex: '-1' }, 'Tester computers'),
        h('p', { class: 'form-intro' }, 'A tester account makes its films on its own computer instead of Ryagram’s machine, and pays no credits for them. Only an admin can change this, and every change is written down.'),
        nowBox,
        h('label', { for: 'tester-email' }, 'Account email'), email,
        h('label', { for: 'tester-reason' }, 'Why (a few words, saved in the history)'), reason,
        h('p', { id: 'tester-reason-note', class: 'form-note' }, `${REASON_MIN} to ${REASON_MAX} characters.`),
        h('div', { class: 'actions-row' }, onBtn, offBtn), status, error, devicesBox,
        h('h2', {}, 'History'), history, connectSection];
    }

    return { deviceView, computersSection, windowsAppSection, appAccess, testerAdminView };
  }

  // ---- the admin's list of each tester's computers (NEXT-WEB 187). Pure: rows from admin_tester_devices() -> one entry per tester with its computers in words. "Ready" means the sign-in was used in the last 3
  // minutes (the app's ping); anything else is "not seen" with how long ago. Whether a computer can render, and whether it paused under its disk floor, are NOT in the database, and the page says so.
  const SEEN_MS = 3 * 60 * 1000;
  // Who is a tester right now, from the audit rows alone: the newest row per account decides, and an account is listed only if that row turned it on. { email, since, why }, newest first like the History.
  function currentlyOn(rows) {
    const newest = new Map();
    for (const r of Array.isArray(rows) ? rows : []) {
      if (!r || typeof r.user_email !== 'string' || !r.user_email || typeof r.at !== 'string' || !Number.isFinite(Date.parse(r.at))) continue;
      const had = newest.get(r.user_email);
      if (!had || Date.parse(r.at) > Date.parse(had.at)) newest.set(r.user_email, r);
    }
    return [...newest.values()].filter(r => r.turned_on === true).sort((a, b) => Date.parse(b.at) - Date.parse(a.at)).map(r => ({ email: r.user_email, since: r.at, why: String(r.reason || '') }));
  }
  function deviceRows(rows, now = Date.now()) {
    const by = new Map();
    for (const r of Array.isArray(rows) ? rows : []) {
      if (!r || typeof r.user_email !== 'string') continue;
      const email = r.user_email.slice(0, 120), t = by.get(email) || { email, waiting: 0, computers: [] };
      t.waiting = Number.isFinite(r.waiting_films) ? r.waiting_films : t.waiting;
      if (r.computer_name) {
        const seen = Date.parse(r.last_used_at), ended = Date.parse(r.expires_at);
        const fresh = Number.isFinite(seen) && now - seen <= SEEN_MS;
        t.computers.push({ name: String(r.computer_name).slice(0, 60), state: fresh ? 'seen' : 'quiet', last: Number.isFinite(seen) ? ago(r.last_used_at, now) : 'not seen yet',
          holds: Number.isFinite(r.running_films) ? r.running_films : 0, signedInUntil: Number.isFinite(ended) ? new Date(ended).toLocaleDateString() : '' });
      }
      by.set(email, t);
    }
    return [...by.values()].map(t => ({ ...t, status: !t.computers.length ? 'none' : t.computers.some(c => c.state === 'seen') ? 'seen' : 'quiet' }));
  }
  const deviceLine = c => `${c.name}: ${c.state === 'seen' ? 'seen in the last 3 minutes' : `not seen for a while (last ${c.last})`}${c.holds ? `; holding ${c.holds} film${c.holds === 1 ? '' : 's'} now` : ''}${c.signedInUntil ? `; its sign-in ends ${c.signedInUntil}` : ''}`;
  const deviceNote = 'Whether a computer can render, and whether it paused under its disk floor, are not reported to the site by the app yet. This list shows only what the sign-in shows.';

  window.ryagramDevice = { currentlyOn, deviceRows, deviceLine, deviceNote, SEEN_MS, windowsReady, isSetup, SETUP_NAME, NOT_OPEN, WARN_INTRO, SHA_NOTE, UPDATE_NOTE, warnSteps, WARNING_SHOT, APP_DOWNLOAD_COMPILATIONS_DOOR, viaDownloadFunction, parseDownloadAnswer, downloadErrorWords, spaceWords, freeGb, MODEL_MB, seenWords, checkTesterForm, REASON_MIN, REASON_MAX, BAD_CODE, ALPHABET, normalizeCode, showCode, codeFromHash, expiry, EXPIRED, WARN, ago, create };
})();
