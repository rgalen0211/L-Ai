// Departments in the site's top bar (NEXT-WEB 147; design proposals/WEB-DEPARTMENTS.md; Ryan 2026-10-26 17:52: not-built departments are shown, marked "Coming soon", as marketing).
// Behind `departments` (off; needs connectAi and aiFirst). The server owns WHICH departments exist and whether each WORKS for this account (my_departments(): rows {id, label, status: 'working' | 'soon'});
// this page owns the WORDS and the picture for each id it knows, and ignores an id it does not know. A failing my_departments() shows nothing new: today's header stays exactly as it is.
// A "Coming soon" page has one plain line, an optional picture, and "Tell me when it's ready", which stores the person's interest (account, department, time: nothing else) and sends NOTHING:
// there is no email or message path in this file. Everything from the server goes in as text nodes, never as HTML.
(() => {
  // The public wording below is APPROVED as drafted (Ryan 2026-10-28 10:59, Q303 / Q244): the draft note that used to sit on every Coming soon page is gone.
  const KNOWN = {
    data_films: { label: 'Data films', page: true, sentence: 'Questions answered with public data, drawn as a short animated film, with every source shown.' },
    compilations: { label: 'Compilations', line: 'Save a request for a phrase in your footage. The film needs the Ryagram app, not open to everyone yet.', picture: 'phrase' },
    geo_intelligence: { label: 'Perfect City', line: 'Ask about places with free public data: who lives near a spot, what is close by, and how counties have changed. Every number says whether it was counted, calculated or estimated.' },
    games: { label: 'Games', line: 'Play with your own data and footage in small games you can share.', placeholder: true },
    animation_studio: { label: 'Animation Studio', line: 'Simple cartoons you direct: characters you can pose, with mouths that move to your voice.' },
    // Studio (Ryan 2026-11-18, Q639 yes, wording as filed; working name): `sections` are the fuller words shown under the line on its page, always (they are approved, unlike DETAILS below).
    // Forecasts (Ryan 2026-11-20 11:01: 'the prediction / future visualizer'; DRAFT WORDS FOR RYAN, working name). A page-owned Coming soon page: it shows even when the server's list does not name it (PAGE_ONLY below),
    // and says plainly that a forecast is never shown as a fact. It has no sign-up button until the server announces the id (a database row, CONNECT's: the same one-line migration Studio had).
    forecasts: { label: 'Forecasts', line: 'See where a trend could go next, drawn as a short film. Every forecast says how it was made and is never shown as a fact.' },
    studio: { label: 'Studio', line: 'Your podcast’s camera crew and editor in one: Ryagram works with your cameras, cuts to the right camera as people talk, and finds the moments worth sharing.',
      // WEB 12-02 (Ryan's order, FOR HIS YES: docs/studio-coming-soon-words-1202.md): the page leads with the payoff (`lead`, shown in place of `line`), three punchy lines (`pitch`), the price line, its own sign-up
      // button words and the looping teaser. `line` stays word for word as CONNECT's chat home panel and tests/home-panel-departments.json carry it (Q639); the SITE page no longer shows it.
      lead: 'Your podcast’s camera crew and editor, in one.',
      pitch: ['It switches between your cameras for you.',
        'It cuts on what is said: the reaction after the joke, the wide shot when it gets heated, the push-in on the serious line.',
        'It finds your best moments and turns them into Shorts.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' },
    // Moments (Ryan's order of 12-02, FOR HIS YES: docs/moments-coming-soon-words-1202.md). A page-owned Coming soon page like Forecasts (PAGE_ONLY): it shows in the Coming soon menu for everyone, never as a top-bar tab,
    // and has NO sign-up button until the server announces the id (a database row, BUILDER's one-line department row). `line` is the payoff; `pitch`, `price` and `button` as on the Studio page; the teaser comes from ryagramSoonKit.
    moments: { label: 'Moments', line: 'Tell it how you want to feel. It cuts a short film from your own videos.',
      pitch: ['Say “make me laugh” or “give me hope”.', 'It finds the moments in your own videos that carry that feeling.', 'It cuts them into a short film with a beginning, a build and a payoff.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' },
    // Geo Zoom (Ryan's order of 12-02, FOR HIS YES: docs/geo-zoom-coming-soon-words-1202.md). Page-owned like Moments (PAGE_ONLY): in the Coming soon menu for everyone, never a top-bar tab, and NO sign-up button until the
    // server announces the id. Its id is geo_zoom, NOT geo_intelligence (that is Perfect City). `line` is the payoff; the teaser comes from ryagramSoonKit.
    geo_zoom: { label: 'Geo Zoom', line: 'Watch the nation. Then see your own county.',
      pitch: ['National data films with county data get a “See this for your county?” button.', 'Pick your county and the film rebuilds around it.', 'Same story, same data, drawn for where you live.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' },
    // Visual Director (Ryan's order of 12-02, FOR HIS YES: docs/visual-director-coming-soon-words-1202.md). Page-owned like Moments and Geo Zoom (PAGE_ONLY): in the Coming soon menu for everyone, never a top-bar tab, and NO
    // sign-up button until the server announces the id. `line` is the payoff; the teaser comes from ryagramSoonKit.
    visual_director: { label: 'Visual Director', line: 'Your AI draws every scene. Ryagram makes the film.',
      pitch: ['Tell your own AI the story and it draws each scene.', 'Ryagram keeps your characters and places looking the same from scene to scene.', 'Then it cuts the scenes into a finished film: a DIY remodel, a recipe, a how-to, an illustrated book.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' },
    // Community (Ryan's order of 12-02, FOR HIS YES: docs/community-coming-soon-words-1202.md). Page-owned like Visual Director (PAGE_ONLY): in the Coming soon menu for everyone, never a top-bar tab, and NO
    // sign-up button until the server announces the id. `line` is the payoff; the teaser comes from ryagramSoonKit. No price, fee or payout words: any money terms are Ryan's and the attorney's.
    community: { label: 'Community', line: 'Share how you make your films. Or sell it.',
      pitch: ['Save how you made a film as a recipe: the steps, the look and the frames.', 'Share it in a public channel, or keep it in a private one for your team or your fans.', 'Sell your recipes and frame templates, or use other people’s. Only films you made yourself can be shared.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' },
    // Voice Match (Ryan's order of 12-02, FOR HIS YES: docs/voice-match-coming-soon-words-1202.md). A game idea (GAMES owns it; GAMES said on 12-02 it does not ship as a Beta this week). Page-owned like Community (PAGE_ONLY):
    // in the Coming soon menu for everyone, never a top-bar tab, and NO sign-up button until the server announces the id. The score is described, never promised as exact; no real voice or person is named.
    voice_match: { label: 'Voice Match', line: 'Do your best impression. See how close you got.',
      pitch: ['Pick a voice and say a line your way.', 'Ryagram scores your impression out of 100.', 'Tips on pitch, tone, timing and pronunciation tell you what to tweak.'],
      price: 'Included with a Ryagram subscription.', button: 'Be first to try it' }
  };
  // What the bar shows when the server's list is missing, empty or fails, and for an account the connector does not count as invited (an administrator account never is): the page's own default, so EVERY
  // signed-in account can steer to every department by hand (Ryan 06:24, the standing rule since 11-07: anything the AI can do, the website can also do). Data films works for everyone; the rest are Coming soon.
  const FALLBACK = [{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'soon' }, { id: 'geo_intelligence', status: 'soon' }, { id: 'games', status: 'soon' }, { id: 'animation_studio', status: 'soon' }, { id: 'studio', status: 'soon' }, { id: 'forecasts', status: 'soon' }, { id: 'moments', status: 'soon' }, { id: 'geo_zoom', status: 'soon' }, { id: 'visual_director', status: 'soon' }, { id: 'community', status: 'soon' }, { id: 'voice_match', status: 'soon' }];
  const ORDER = ['data_films', 'compilations', 'geo_intelligence', 'games', 'animation_studio', 'studio', 'forecasts', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'];
  // Ids this page shows as Coming soon for EVERY account even when the server's list does not name them (so a new department's page is reachable before its database row exists): a page with words and no promise.
  const PAGE_ONLY = ['forecasts', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'];
  // More words on two Coming soon pages (NEXT-WEB 200, from proposals/DEPARTMENTS-BRIEF-1102.md), shown only when the site switch departmentDetails is exactly true (OFF). DRAFT WORDS FOR RYAN: what is coming,
  // how numbers and people will be treated, and what is not built yet, said without a price or a date. Nothing here promises a feature the brief does not list.
  const DETAILS = {
    geo_intelligence: {
      building: ['We are building a map you can ask questions of. The first demo shows where the restaurants are in one Ohio county, and who lives around them, using free public data.',
        'You drop a candidate site on the map and see who lives around it, which competitors are near it and what sits next door. You can place a second site and compare the two.'],
      rules: ['Every number is labelled observed, calculated, estimated or simulated.', 'No made-up points on a map.', 'No success score unless real data stands behind it. Where a stand-in has to be used, it is labelled as one.', 'No conclusions about people from their background.'],
      notYet: ['The real map and the real data are not built. A demo on made-up data exists for testing only.', 'Drive times need a routing service we do not have yet, so the first version draws straight-line rings and says so.', 'There is no price and no date.']
    },
    games: {
      building: ['Point Ryagram at footage you own or have the right to use, pick a game, and play with friends. Phones are the controllers and a laptop or TV is the shared screen.',
        'The first idea is Guess the next line: a clip plays and stops, and players guess what is said next. Others we are considering: guessing who someone is from yes or no questions, a voice-only Old Maid, matching a line to a face, trivia with exact counts, bluffing with fake lines, and a speed buzzer.'],
      rules: ['Only your own clips, or clips you have the right to use. No TV shows or films come with Ryagram.', 'A face is swapped only with that person’s consent, and the result is labelled as AI-altered.', 'Answers are checked against the transcripts, not guessed.', 'The games borrow how classic games work, but not anyone’s names, art or characters.'],
      notYet: ['No game can be played yet.', 'There is no price and no date.']
    }
  };
  // Picture slots (Ryan's call on the stills themselves is open; CC1 11-05): up to four frames on the Games and Perfect City Coming soon pages and a Forecasts group on the Data films page,
  // shown only when the site switch deptStills is exactly true (OFF). The files are NOT in the repo: each frame asks for /assets/dept-stills/<name>-<n>.svg, then .png, and stays hidden if neither
  // exists, so with no files nothing shows. Alt text is the draft in proposals/DEPT-PAGES-STILLS-1105.md (made-up lines, a made-up county, SAMPLE numbers).
  const STILLS = {
    games: { name: 'games', label: 'Pictures of the Games page on a made-up night', alts: [
      'A game on the TV: a trivia question with its answers, a timer, and who has answered so far.',
      'The answers revealed: each player’s result marked with a word and a shape as well as a colour.',
      'The end of the night: the final scores.',
      'A phone joining the game with a four-letter code and a name.'] },
    geo_intelligence: { name: 'geo', label: 'Pictures of a site check on a made-up county', alts: [
      'A map of a made-up county, each neighbourhood shaded by how far it is from the nearest chicken restaurant, with the restaurants marked.',
      'Two made-up candidate sites on the same map, each with two rings and a panel of numbers, every number labelled.',
      'The same made-up county with the neighbourhoods that have no chicken restaurant within a mile marked.',
      'A made-up what-if: one imagined restaurant added, and the share of residents within a mile before and after, the after marked Simulated.'] },
    data_films: { name: 'forecast', label: 'Pictures of forecasts drawn from sample numbers', alts: [
      'A line chart: the real data as a solid line, then a dashed forecast inside a shaded band, with the words Forecast begins.',
      'Four moments of the same chart: the real line draws, the forecast begins, the forecast draws, the finished chart with its test.',
      'A map of made-up areas, the forecast ones hatched, with thicker outlines where the guess is less sure.',
      'A bar race whose bars are hatched because they are guesses, each with a line for its likely range.'] }
  };
  const stillsOn = cfg => !!cfg && cfg.deptStills === true;
  const stillsFor = (id, cfg) => (stillsOn(cfg) && Object.prototype.hasOwnProperty.call(STILLS, id) ? STILLS[id] : null);
  const SECTIONS = [['building', 'What we are building'], ['rules', 'How it will treat your data and other people'], ['notYet', 'What is not built yet']];
  const detailsOn = cfg => !!cfg && cfg.departmentDetails === true;
  const detailsFor = (id, cfg) => (detailsOn(cfg) && Object.prototype.hasOwnProperty.call(DETAILS, id) ? DETAILS[id] : null);
  const WORDS = {
    soonGroup: 'Coming soon', soonMark: 'soon', tag: 'Coming soon', button: 'Tell me when it’s ready', noted: 'Noted. We’ll let you know here when it is ready.', takeBack: 'Take it back',
    saveError: 'Couldn’t save that just now. Try again in a minute.', fewLines: 'Start one in your AI', yourFilms: 'Your data films', noAi: 'No AI? Build it step by step',
    unavailable: 'This page isn’t available on this account', invitedOnly: 'Sign-up for this is not open to your account yet.'
  };

  // ---------------------------------------------------------------- pure helpers (tested in node)
  const known = id => Object.prototype.hasOwnProperty.call(KNOWN, id);
  // The server's rows become what the bar shows: only ids this page knows, only the two statuses, each once. A 'working' id the page has no page for is NOT shown (never a dead link); a 'soon' id
  // the page has no words for is NOT shown (never an empty page). The order is the page's own.
  function normalize(rows) {
    if (!Array.isArray(rows)) return null;
    const seen = new Set(), working = [], soon = [];
    for (const r of rows) {
      const id = r && typeof r.id === 'string' ? r.id : '';
      if (!known(id) || seen.has(id)) continue;
      seen.add(id);
      if (r.status === 'working' && KNOWN[id].page === true) working.push(id);
      else if (r.status === 'soon' && typeof KNOWN[id].line === 'string') soon.push(id);
    }
    const by = list => ORDER.filter(id => list.includes(id));
    return { working: by(working), soon: by(soon) };
  }
  const hasAny = m => !!m && (m.working.length > 0 || m.soon.length > 0);
  const pathOf = id => `#/d/${id}`;
  const idFromHash = hash => { const m = /^#\/d\/([a-z_]+)$/.exec(hash || ''); return m && known(m[1]) ? m[1] : null; };
  const flagOn = () => window.ryagramConfig?.departments === true && window.ryagramConfig?.aiFirst === true && window.ryagramConfig?.connectAi === true;

  // ---------------------------------------------------------------- the bar and the pages
  // The Compilations department is a WORKING page only for an account that has the per-account switch 'compilations' (WEB 11-27, wave 8): the page's own switch, like liveEditor, so the server's row can stay 'soon' for everyone else.
  const compilationsOn = () => !!(window.ryagramSwitches && window.ryagramSwitches.featureOn('compilations') === true);
  function create({ h, data, startUi, pages = {} }) {
    let model = null, cleanup = () => {}, mountToken = 0;
    // May this account start films by talking to an AI? The SAME gate #/start itself uses (app-start.js canStart: connectAccess() exactly true; a failing check is no). Every way into #/start on these pages asks this,
    // and the Coming soon sign-up asks it too (the server's register_department_interest answers only an invited account). Without app-start.js loaded the answer is no.
    const mayStart = async () => (window.ryagramStart && window.ryagramStart.canStart ? window.ryagramStart.canStart(data) : false);

    async function load() {
      let rows = null;
      try { rows = await data.myDepartments(); } catch { rows = null; }
      model = normalize(rows);
      const announced = new Set(Array.isArray(rows) ? rows.filter(r => r && typeof r.id === 'string').map(r => r.id) : []);       // what the server itself named (the sign-up button needs it)
      if (!hasAny(model)) { model = normalize(FALLBACK); }       // the server did not answer or listed nothing this page knows: the page's own default, never an empty bar
      for (const id of PAGE_ONLY) if (!model.working.includes(id) && !model.soon.includes(id)) model.soon = ORDER.filter(x => model.soon.includes(x) || x === id);
      if (gamesHostOn()) { model.soon = model.soon.filter(x => x !== 'games'); if (!model.working.includes('games')) model.working = ORDER.filter(x => model.working.includes(x) || x === 'games'); }
      else if (announced.has('games') && !model.working.includes('games') && !model.soon.includes('games')) model.soon = ORDER.filter(x => model.soon.includes(x) || x === 'games');        // the server says Games works (CC1 08:10: departments_for reads switches_on) but the host screen is not here: Coming soon, never gone from the bar
      if (compilationsOn() && typeof pages.compilations === 'function' && !model.working.includes('compilations')) {      // promoted by the switch: the bar lists it with the working ones
        model.soon = model.soon.filter(x => x !== 'compilations'); model.working = ORDER.filter(x => model.working.includes(x) || x === 'compilations');
      }
      model.announced = announced;
      return model;
    }
    // The cards on Your projects: the same list as the bar, one card each, working ones marked Open, the rest Coming soon. Null when the departments switch conditions are not met.
    async function cardsRow() {
      if (!flagOn()) return null;
      const m = model || await load();
      const ids = [...m.working, ...m.soon];
      if (!ids.length) return null;
      return h('section', { class: 'dept-cards', 'aria-labelledby': 'dept-cards-h' }, h('h2', { id: 'dept-cards-h' }, 'Departments'),
        h('ul', { class: 'dept-card-list' }, ids.map(id => h('li', { class: 'dept-card' }, h('a', { href: pathOf(id) }, KNOWN[id].label), ' ', h('span', { class: m.working.includes(id) ? 'meta dept-card-open' : 'soon-tag' }, m.working.includes(id) ? 'Open' : WORDS.soonMark),
          h('p', { class: 'meta' }, KNOWN[id].sentence || KNOWN[id].line)))));
    }

    // The bar: Start, the departments that work, ONE "Coming soon" group, My films, Credits. On a phone the list sits behind one Menu button.
    function barElement(m, invited = true) {
      const link = (href, text, extra = {}) => h('a', { href, ...extra }, text);
      const items = invited ? [h('li', {}, link('#/start', 'Start'))] : [];                  // Start is the AI door: only for an account the connector counts as invited
      for (const id of m.working) items.push(h('li', {}, link(pathOf(id), KNOWN[id].label)));
      if (m.soon.length) {
        items.push(h('li', { class: 'dept-soon' }, h('details', { class: 'soon-group' }, h('summary', {}, WORDS.soonGroup),
          h('ul', {}, m.soon.map(id => h('li', {}, link(pathOf(id), KNOWN[id].label), h('span', { class: 'soon-tag' }, WORDS.soonMark)))))));
      }
      items.push(h('li', {}, link(window.ryagramSwitches && window.ryagramSwitches.featureOn('myFilms') ? '#/films' : '#/', 'My films')));
      if (window.ryagramConfig?.credits === true) items.push(h('li', {}, link('#/credits', 'Credits')));
      items.push(h('li', { class: 'dept-extra' }, link('/help/', 'Help')), h('li', { class: 'dept-extra' }, link('#/account', 'Account')));      // on a phone the header's own Help and Account links move into the Menu
      const toggle = h('button', { class: 'button secondary dept-menu', type: 'button', 'aria-expanded': 'false', 'aria-controls': 'dept-list' }, 'Menu');
      const nav = h('nav', { class: 'dept-bar', 'aria-label': 'Departments' }, toggle, h('ul', { id: 'dept-list', class: 'dept-list' }, items));
      toggle.addEventListener('click', () => { const open = nav.classList.toggle('open'); toggle.setAttribute('aria-expanded', open ? 'true' : 'false'); });
      const soonDetails = nav.querySelector('details.soon-group');
      const phoneQuery = typeof window.matchMedia === 'function' ? window.matchMedia('(max-width: 820px)') : null;
      const onPhone = () => !!phoneQuery && phoneQuery.matches;
      const syncSoon = () => { if (soonDetails) { if (onPhone()) soonDetails.setAttribute('open', ''); else soonDetails.removeAttribute('open'); } };      // on a phone the Coming soon items sit open under their heading in the Menu; on a desktop the list opens on a click
      if (phoneQuery && phoneQuery.addEventListener) phoneQuery.addEventListener('change', syncSoon);
      nav.dispose = () => { if (phoneQuery && phoneQuery.removeEventListener) phoneQuery.removeEventListener('change', syncSoon); };      // the media-query listener goes with the bar (WEB audit 11-20)
      syncSoon();
      const closeSoon = () => { if (soonDetails && !onPhone()) soonDetails.removeAttribute('open'); };      // the Coming soon list never stays open over the page (a desktop list)
      nav.addEventListener('click', ev => { if (ev.target && ev.target.closest && ev.target.closest('a')) { nav.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); closeSoon(); } });
      nav.closeSoon = closeSoon;
      nav.closeMenu = () => { nav.classList.remove('open'); toggle.setAttribute('aria-expanded', 'false'); };      // a page change closes the phone Menu
      return nav;
    }
    function markCurrent(nav) {
      const here = location.hash || '#/';
      for (const a of nav.querySelectorAll('a')) { if (a.getAttribute('href') === here || (here === '' && a.getAttribute('href') === '#/')) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
    }
    // Fills the header's slot. With the flag's conditions not met, or my_departments() failing, or nothing to show, the slot stays hidden and the header is exactly as it was.
    async function mountBar(slot) {
      const mine = ++mountToken;                                                // a bar that was asked for and then unmounted (or asked for again) while it was loading must not appear afterwards
      cleanup();
      cleanup = () => { document.body.classList.remove('has-departments'); if (slot) { slot.replaceChildren(); slot.hidden = true; } };
      if (!slot || !flagOn()) return false;
      const invited = await mayStart();       // not invited (an administrator account never is) is no reason to hide the way to the departments
      if (mine !== mountToken) return false;
      const m = await load();
      if (mine !== mountToken || !hasAny(m)) return false;
      const nav = barElement(m, invited);
      slot.replaceChildren(nav);
      slot.hidden = false;
      document.body.classList.add('has-departments');                          // the header's own Help and Account links give way to the bar on a phone
      markCurrent(nav);
      const onHash = () => { markCurrent(nav); nav.closeSoon(); nav.closeMenu(); };
      const onOutside = ev => { if (!nav.contains(ev.target)) nav.closeSoon(); };                // a click anywhere else closes the Coming soon list
      window.addEventListener('hashchange', onHash);
      document.addEventListener('click', onOutside);
      cleanup = () => { window.removeEventListener('hashchange', onHash); document.removeEventListener('click', onOutside); if (nav.dispose) nav.dispose(); document.body.classList.remove('has-departments'); slot.replaceChildren(); slot.hidden = true; };
      return true;
    }
    const unmountBar = () => { mountToken++; cleanup(); };

    const homeLink = () => h('a', { class: 'button primary', id: 'department-home', href: '#/' }, 'Back to your projects');
    const unavailable = () => [h('h1', { tabindex: '-1' }, WORDS.unavailable), h('p', { class: 'form-intro', role: 'status' }, 'It may belong to a different account, or it may have been removed.'), homeLink()];

    // GAMES 11-27: the Games department WORKS for an account whose switch list names `games` (featureOn('games')): its page hosts a live round of Guess the next line
    // (assets/app-games.js). Everyone else keeps the Coming soon page. The four game scripts must all be loaded, or the page stays Coming soon (never a broken host screen).
    const gamesHostOn = () => !!(window.ryagramGamesHost && window.ryagramGamesHost.on() && window.ryagramGameRoom && window.ryagramGameScore && window.ryagramGameRounds);
    let gamesHost = null;
    function gamesPage() {
      if (gamesHost) { gamesHost.close(); gamesHost = null; }
      const slot = h('div', { class: 'games-host', id: 'games-host' });
      gamesHost = window.ryagramGamesHost.mount(slot, { h, Room: window.ryagramGameRoom, Score: window.ryagramGameScore, Rounds: window.ryagramGameRounds, cfg: window.ryagramConfig });
      return [h('h1', { tabindex: '-1' }, KNOWN.games.label), h('p', { class: 'form-intro' }, 'Two word games for a room: Guess the next line, where a line stops and everyone types what comes next, and Fill the gap, where one word is missing.'), slot];
    }

    // The picture slots: every frame is hidden until its file loads; the group stays hidden until a frame has, so no file means no empty frame. Text alt only, never a caption of my own.
    function stillsBlock(id) {
      const s = stillsFor(id, window.ryagramConfig);
      if (!s) return null;
      const group = h('div', { class: 'soon-stills', role: 'group', 'aria-label': s.label, hidden: true });
      s.alts.forEach((alt, i) => {
        const base = `/assets/dept-stills/${s.name}-${i + 1}`;
        const fig = h('figure', { class: 'soon-still', hidden: true });
        const img = h('img', { alt, decoding: 'async' });
        let tried = 0;
        img.addEventListener('load', () => { fig.hidden = false; group.hidden = false; });
        img.addEventListener('error', () => { if (tried++ === 0) img.src = `${base}.png`; else fig.remove(); });
        img.src = `${base}.svg`;
        fig.append(img); group.append(fig);
      });
      return group;
    }

    // A department that works: heading and sentence, the AI strip, your films, and the no-AI way.
    async function workingPage(id) {
      const invited = await mayStart();
      const strip = invited && startUi ? await startUi().strip() : null;
      let projects = [];
      try { projects = await data.listProjects(); } catch { projects = []; }
      const list = projects.length
        ? h('ul', { class: 'project-list' }, projects.map(p => h('li', {}, h('a', { href: `#/p/${p.id}` }, p.title), h('span', { class: 'meta' }, p.latest ? ` Version ${p.latest.number}` : ''))))
        : h('p', { class: 'form-intro' }, invited ? 'No data films yet. Start one in your AI, or build one step by step.' : 'No data films yet. Build one step by step.');
      // "Start one in your AI" and its link only for an account #/start works for; anyone else would land on Your projects with no word why (WEB dead-end sweep row 1).
      const aiBlock = invited ? [h('h2', {}, WORDS.fewLines), strip || h('p', { class: 'meta' }, h('a', { href: '#/start' }, 'Connect your AI to start films by talking'))] : [];
      return [h('h1', { tabindex: '-1' }, KNOWN[id].label), h('p', { class: 'form-intro' }, KNOWN[id].sentence), stillsBlock(id),
              ...aiBlock,
              h('h2', {}, WORDS.yourFilms), list, h('p', { class: 'meta' }, h('a', { href: '#/build' }, WORDS.noAi))];
    }

    // The small picture a Coming soon page may carry: text only, drawn here, never an image from the server.
    function phrasePicture() {
      return h('div', { class: 'soon-picture', role: 'img', 'aria-label': 'An illustration of a phrase found in a person’s own videos' },
        h('p', { class: 'meta' }, 'PHRASE “of the people, by the people”'),
        h('p', {}, '0:41  of the people, by the people, for the people'), h('p', {}, '3:17  a government of the people, by the people'),
        h('p', { class: 'meta' }, 'An illustration with public-domain words (Lincoln, 1863) and made-up timestamps, not a screenshot.'));
    }

    // The Perfect City picture (CC1 for Claude 15:30 item 3, behind locationPreview, OFF): text only like the phrase picture, and EVERY place and number in it is MADE UP. The real Dayton
    // demo stills are not used here: they are OpenStreetMap data that stays private until attorney row G11. Each line carries the label the real page will use. DRAFT WORDS (proposals\CC1-LOCATION-PAGE-WORDS-DRAFT.md).
    function locationPicture() {
      return h('div', { class: 'soon-picture', role: 'img', 'aria-label': 'An illustration of a site check on a made-up map' },
        h('p', { class: 'meta' }, 'SITE  a made-up corner in a made-up town'),
        h('p', {}, 'People within 1 mile: 4,210  (Calculated, from made-up census areas)'),
        h('p', {}, 'Nearest similar restaurant: 0.6 miles  (Observed, on a made-up map)'),
        h('p', {}, 'Yearly spending on eating out nearby: about $2.1 million  (Estimated, method shown)'),
        h('p', { class: 'meta' }, 'An illustration with made-up places and numbers, not a real place and not a screenshot.'));
    }
    const locationPreviewOn = cfg => !!cfg && cfg.locationPreview === true;

    // A Coming soon page: tag, heading, one line, an optional picture, and the button that records interest (and sends nothing).
    async function soonPage(id) {
      const k = KNOWN[id];
      let noted = false;
      try { noted = (await data.myDepartmentInterests()).includes(id); } catch { noted = false; }
      const area = h('div', { class: 'soon-action' });
      const msg = h('p', { class: 'form-note', role: 'status', 'aria-live': 'polite' });
      const invited = await mayStart();        // register_department_interest answers only an invited account ('This is for invited accounts for now.'): anyone else gets a plain line, never a button that cannot work (WEB dead-end sweep row 2)
      const offered = invited && (!PAGE_ONLY.includes(id) || !!(model && model.announced && model.announced.has(id)));        // a page-owned id the server has not named cannot take a sign-up: say so instead of a button that would fail
      const draw = () => {
        if (!invited) { area.replaceChildren(h('p', { class: 'meta', id: 'soon-invited-only' }, WORDS.invitedOnly)); return; }
        if (!offered) { area.replaceChildren(h('p', { class: 'meta', id: 'soon-none' }, 'Nothing to sign up for yet. We will say here when it is ready.')); return; }
        if (noted) {
          const back = h('button', { class: 'link-button', type: 'button', id: 'soon-takeback', onclick: async () => {
            try { await data.withdrawDepartmentInterest(id); noted = false; msg.textContent = ''; draw(); } catch { msg.textContent = WORDS.saveError; }
          } }, WORDS.takeBack);
          area.replaceChildren(h('p', { id: 'soon-noted', role: 'status' }, WORDS.noted, ' ', back));
        } else {
          area.replaceChildren(h('button', { class: 'button primary', type: 'button', id: 'soon-notify', onclick: async () => {
            try { await data.registerDepartmentInterest(id); noted = true; msg.textContent = ''; draw(); } catch { msg.textContent = WORDS.saveError; }
          } }, k.button || WORDS.button));
        }
      };
      draw();
      const more = detailsFor(id, window.ryagramConfig);
      const studioEls = Array.isArray(k.pitch) ? [h('ul', { class: 'soon-more soon-pitch' }, k.pitch.map(t => h('li', {}, t))), k.price ? h('p', { class: 'soon-price' }, k.price) : null] : [];
      const moreEls = more ? [h('p', { class: 'form-note', role: 'note' }, 'Draft wording, not yet approved.'), ...SECTIONS.flatMap(([key, title]) => [h('h2', {}, title), h('ul', { class: 'soon-more' }, more[key].map(t => h('li', {}, t)))])] : [];
      return [h('a', { href: '#/', class: 'back' }, '← All projects'), h('span', { class: 'soon-tag soon-tag-big' }, WORDS.tag), h('h1', { tabindex: '-1' }, k.label), h('p', { class: 'form-intro' }, k.lead || k.line),
              k.picture === 'phrase' ? phrasePicture() : null, id === 'studio' && window.StudioTeaser ? window.StudioTeaser.make() : null, id !== 'studio' && window.ryagramSoonKit ? window.ryagramSoonKit.teaser(id) : null, id === 'geo_intelligence' && window.PerfectCityIllustration ? window.PerfectCityIllustration.make() : null, id === 'geo_intelligence' && locationPreviewOn(window.ryagramConfig) ? locationPicture() : null, stillsBlock(id), ...studioEls, ...moreEls, area, msg];
    }

    // #/d/<id>. An id this account's list does not include, or any failure, is the plain "not available" page with a way home: never a blank page.
    async function pageView(id) {
      const m = model || await load();
      if (!m || !known(id)) return unavailable();
      if (id === 'games' && m.working.includes(id) && gamesHostOn()) return gamesPage();
      if (id === 'compilations' && compilationsOn() && typeof pages.compilations === 'function') return pages.compilations();
      if (m.working.includes(id)) return workingPage(id);
      if (m.soon.includes(id)) return soonPage(id);
      return unavailable();
    }

    return { mountBar, unmountBar, pageView, load, cardsRow };
  }

  window.ryagramDepartments = { KNOWN, ORDER, PAGE_ONLY, WORDS, DETAILS, SECTIONS, detailsOn, detailsFor, STILLS, stillsOn, stillsFor, normalize, FALLBACK, hasAny, pathOf, idFromHash, flagOn, create };
})();
