// Supabase project that stores Ryagram waitlist signups (see supabase/ryagram-waitlist.sql).
// supabaseUrl: the Project URL, e.g. https://abcdefghijklmnop.supabase.co
// supabaseKey: the publishable key (sb_publishable_...) or the legacy anon key.
// Both are meant to be public; the database only lets this key add rows.
// Never put a secret or service_role key here.
// Empty means not connected: the form sends nothing and points people to email.
window.ryagramConfig = Object.freeze({
  // Count visits to /ryagram/ (a cookieless tally by day and link source, for Ryan's private view at #/admin/visits).
  // Turn on only once SQL 20261006000100 is applied (supabase/README.md, "Visit counting").
  visitCounting: true,
  supabaseUrl: 'https://jxtkfishqfxuptwjzczz.supabase.co',
  supabaseKey: 'sb_publishable_6bjao-hnRZ0t2WAMwcJD9g_3zJ7paR0',
  // Show the AI editor panel in /app/. Turn on only after the ai-editor function is deployed
  // and control.ai_enabled is true (supabase/README.md, "AI editor").
  aiEditor: false,
  // Show credits (balance, prices, holds) in /app/. Turn on only once the 2B ledger is applied.
  // STRIPE TEST WINDOW (Ryan, 2026-10-16): ON only while Ryan runs the Stripe TEST-mode plumbing test, then reverted (branch stripe-test-window-revert).
  credits: true,
  // Show the Credits page (packs and plans through Stripe Checkout). Turn on only once the
  // stripe-checkout and stripe-webhook functions are deployed (supabase/README.md, "Stripe").
  // STRIPE TEST WINDOW: see credits above. stripeTestMode below must stay true; tests/stripe-test-window.test.cjs enforces it.
  payments: true,
  // While Stripe runs with test keys, the Credits page says so and names the test card.
  stripeTestMode: true,
  // BUYING OPEN: whether the app offers any Buy / Subscribe button (the Credits page's buttons, the home "Buy credits" link, the "Buy credits" link under a render that needs more credits).
  // Off (false) while live payments are off: a stranger at the free preview is never shown a test-card checkout; Credits shows the balance, what credits are for and the packs and plans
  // WITHOUT buttons, and says buying is not open yet. OWNER DECISION: the open sign-up flip does NOT touch this switch (Ryan's 11:30 decisions, 2026-11-21: sign-up OPEN at launch,
  // live payments stay OFF until Ohio answers the tax question; proposals/WEB-SIGNUP-FLIP-1121.md item 9). It stays false at the sign-up launch and flips to true only when live payments are on
  // (live_ok / live Stripe) and Ryan says so, a separate decision after Ohio. Mock mode and tests turn it on themselves (tests/fake-supabase.js seeds, ?buyingclosed shows the closed page in mock).
  buyingOpen: false,
  // Show "Public page" on finished films in /app/. Turn on only once the film-page function is
  // deployed and its SQL applied (supabase/README.md, "Public film pages").
  filmPages: false,
  // Show "See your county" on public film pages made from public data (NEXT-WEB 131): a free in-browser local version, then the normal paid path.
  // ON by Ryan's typed yes (THURSDAY-RUNBOOK-1210 G3). Its three count steps are ignored by funnel_anon until SQL draft
  // proposals/WEB-FUNNEL-REMIX-EVENTS.sql.draft is applied (a separate step, with a privacy-policy sentence in Ryan's words).
  seeYourCounty: true,
  // Show the data choice and "Delete your account" on the account page. Turn on only once SQL
  // 0900 is applied and delete-account is deployed (supabase/README.md, "Account basics").
  // Changing a password works without it.
  accountTools: true,
  // Show "Forgot your password?" on sign-in. Turn on only after the reset-password email template
  // points at /app/?reset={{ .TokenHash }} and custom SMTP is set (supabase/README.md, "Account basics").
  passwordReset: true,
  // Offer the "Industry" template (CBP sector-share bar races, 1998-2023). Turn on only once the
  // worker's dataset allowlist includes the cbp_*_share_state datasets (WORKER-SETUP.ps1).
  // DO NOT TURN ON as it stands: this is a Bars template and the engine refuses Bars for 11 of its 18 sector datasets; only 7 keep bars (mining, manufacturing, transportation, information, real estate, education, health care). It also refuses the Map for arts, finance and mining. Line is open for all 18 and Map for the other 15 (ENGINE-CATALOG-BLOCK-LIST-1123-v2.json): change its view to line, or cut the list to those 7, before turning it on.
  industryTemplate: false,
  // Show "Have an invite code?" on sign-in. Turn on only once custom SMTP is set, the invite email
  // template points at /app/?invite={{ .TokenHash }}, and redeem-invite is deployed
  // (supabase/README.md, "Beta invites").
  inviteSignup: true,
  // Show "Your own data" (spreadsheet upload) on a version in /app/. Turn on only once SQL 20261004000200 and
  // 20261004000300 are applied, purge-uploads is deployed and scheduled, and the worker reads uploads
  // (supabase/README.md, "Uploads").
  uploads: false,
  // The guide for people bringing their own spreadsheet (BYOD audit 2026-10-18): a starter film made from the upload when the story is blank, a pointer to it from the top of the
  // version page, an example of a good file, and plain words for a file with its years across the columns. Needs uploads: true. Off until Ryan has seen it.
  byodGuide: false,
  // Show the "rendering is delayed" notice and the help form (#/help) in /app/. Turn on only once SQL 20261010000100 is applied
  // (supabase/README.md, "Hands-off operations").
  opsTools: true,
  // Send creator beta applications (the form on /ryagram/#creators). Turn on only once SQL 20261014000100 is applied and the creator-beta
  // function is deployed (supabase/README.md, "Creator beta"); until then the form tells people to email.
  creatorBeta: false,
  // Show "Request a film" in /app/ (the creator beta: people ask, Ryan makes each film by hand). Turn on only once SQL 20261016000200 is applied and
  // the credits ledger is live (supabase/README.md, "Creator beta flow").
  filmRequests: true,
  // The guided builder (#/build): pick data, measure, years, film type, look and title, read the source and licence, get a free contact sheet. Turn on only once the guided-builder
  // function is deployed (supabase/README.md, "Guided builder"). Datasets are listed to signed-in, invited people only (RULINGS 2026-10-17); catalog and catalogComingSoon below stay off.
  guidedBuilder: true,
  // PROTOTYPE (GEO 12-14): the three-screen builder at #/make (assets/app-builder-flow.js). OFF: local preview only (mock mode with ?flow), until Ryan has seen it.
  builderFlow: false,
  // The pace choice in the live editor's compilation mode (NEXT-WEB 182; BUILDER 45's named paces): Standard changes nothing, Unhurried adds a little quiet round each word. OFF until Ryan has seen it.
  clipPace: false,
  // The two DRAFT pages for the Claude and ChatGPT connector directory listings (/directory-drafts/privacy/ and /terms/; NEXT-WEB 183): noindex, linked from nowhere, and their text shows only when this is true. The wording is Ryan's and the lawyer's.
  directoryDrafts: false,
  // The What's new page (/whats-new/) and the download page's "What is new" section (WEB 12-08; words FOR RYAN'S YES in docs/whats-new-words-1208.md, strings in assets/whats-new-words.js).
  // OFF (false) until the release: nothing shows, /whats-new/ says only that it is not available yet. [VERSION] and [DATE] in the words are filled on release day from CC1's runbook. Undo: false.
  whatsNew: false,
  // One plain sentence on the download pages: the Ryagram app is Windows today, a Mac version is planned, not built, no date (NEXT-WEB 184; proposals/CONNECT-MAC-READY-PLAN.md). OFF until Ryan has chosen the words.
  macNote: false,
  // The Why this clip panel in the live editor's compilation mode (NEXT-WEB 185; BUILDER 48's report): draws the cut's own explanation of each clip. Needs a maker that can give the report. OFF until Ryan has seen it.
  whyClip: false,
  // On #/admin/tester, each tester's computers (signed in, last seen, films waiting and held), read with admin_tester_devices() (NEXT-WEB 187). Needs SQL 20261031000100 applied. OFF until then.
  adminTesterDevices: 'account',
  // On My films, a tester account's films say where they are on THEIR computer: waiting for it, picked up by it, being made on it, done, or failed and why (NEXT-WEB 186). Needs myFilms. OFF until Ryan has seen it.
  testerFilmProgress: 'account',
  // 'A song film with real voices' in the intake (#/new; NEXT-WEB 188): a real choice when true, shown as Coming soon when false. Needs the intake. OFF until Ryan has seen it.
  songIntake: false,
  // The intake (#/new): one basic question (a data film, a compilation, or something coming soon), then only the questions that fit, landing on the right first screen (NEXT-WEB 173). ON FOR ACCOUNTS NAMED ON AN ADMIN'S LIST ONLY (walkthrough v2, 2026-11-12): the string 'account' is read by featureOn(); everyone else sees it OFF. Undo: set this back to false.
  intake: 'account',
  // My films (#/films): one page listing every film with where it stands (waiting, being made, ready, did not finish and why) and Try again where it is free and allowed (NEXT-WEB 174). OFF until Ryan has seen it.
  // The song film entries on the Help page (NEXT-WEB 194): what a song film is, stand-ins, the speed limit, lyric cards, what internal only means. Draft words for Ryan. OFF until he has read them; entries about a site screen also need that screen's own switch.
  songHelp: false,
  // The two DRAFT landing pages for song films and for compilations (/landing-drafts/song-films/ and /compilations/; NEXT-WEB 193): noindex, linked from nowhere, every sentence marked for Ryan's wording, text shown only when this is true. OFF until Ryan has read them.
  landingDrafts: false,
  // My films is ON FOR ACCOUNTS NAMED ON AN ADMIN'S LIST ONLY (Ryan's Q576/Q577 yes, 2026-11-11): the string 'account' is read by featureOn() in assets/app-switches.js; everyone else sees it OFF. Undo: set this back to false (or remove the account from its list).
  myFilms: 'account',
  // The zoom map PROTOTYPE (#/labs/map; GEO 11-27, Ryan 11-07): states, click one to zoom into its counties. ON FOR ACCOUNTS NAMED ON AN ADMIN'S LIST ONLY (admin_account_switch_set(email, 'zoomMap', true, reason)); no top-bar entry. Undo: false.
  zoomMap: 'account',
  // The tester first-run wizard (#/tester-start; NEXT-WEB 192): signed in, your computer, room on your drive, your first film, in plain words. Needs the tester flag on the account. OFF until Ryan has seen it and set its words.
  testerWizard: 'account',
  // Show "Your look" (the profile editor) in /app/. Turn on only once SQL 20261017000300 (engine profiles) is applied and the engine-profiles branch is merged.
  lookEditor: true,
  // First-party funnel tracking (our own database, no cookies, no third-party pixels): the source of a visit, kept once in the browser until sign-up. Turn on only once
  // SQL 20261017000900 is applied and the Privacy Policy line for it is published (supabase/README.md, "Funnel tracking").
  funnelTracking: false,
  // Send full renders through request_final_render (the approval queue). Turn on only once SQL 20261017000500 and 20261017000600 (PIPE-1) are applied; until then the old direct path is used.
  renderOrders: true,
  // Connecting an AI (Claude, ChatGPT): the consent page (#/connect/consent) and Account > Connected AIs. ON (Ryan's typed yes) once CONNECT's SQL (20261018000100_connect_ai.sql) is applied and the connect function is deployed
  // (supabase/README.md, "Connecting an AI"; RYAN-GO-LIVE-SESSION.md part D). With the connect-gate in place only an INVITED account sees the consent page and Connected AIs; anyone else gets one plain line.
  connectAi: true,
  // The AI-first front door (#/start): 'Connect your AI' first for an invited account with no connected AI, then 'Start a film' (Ryan 2026-10-26 12:12; proposals/WEB-AI-FIRST-FRONT-DOOR.md).
  // Needs connectAi: true. ON (Ryan's typed yes 2026-10-28 10:59, Q303): live for INVITED accounts only (the server's connect_access decides; anyone else sees nothing new).
  aiFirst: true,
  // The live editor (#/editor/data and #/editor/compilation): scrub, change the look, edit tracks, ask your AI; NEXT-WEB 152, proposals/WEB-LIVE-EDITOR.md. Off until Ryan has seen it; this first version runs on a stand-in drawing and clip list.
  liveEditor: 'account',
  // The Compilations department (phrase finder: find every time a phrase is said in the person's OWN footage; the footage, the matches and the film stay on their computer): a working page for an account that has this switch (WEB 11-27, wave 8, branch web-compilations-1127). Needs BUILDER's set_my_compilation_request. OFF for everyone until Ryan flips it for his own account; the department stays Coming soon for everybody else.
  // LAUNCH 12-03 (compilations flip restacked, WEB): compilations is now true = OPEN FOR EVERYONE, in the same step the server opens the department for everyone (otherwise others get the generic working page). Undo: 'account' (only named accounts).
  compilations: true,
  // The one-tap Beta feedback control "Tell us what broke / rate this result" (WEB 11-29, assets/beta-feedback.js; docs/beta-feedback-words-1129.md): four closed choices and an optional note under each Compilations build.
  // ON for everyone (true) in Ryan's yes step, branch web-beta-feedback-on-1206 (undo: false). It was OFF (false) until BUILDER's migration 20261129000100_beta_feedback.sql is applied and Ryan says yes to the words. Then set it to 'account' (featureOn() reads the person's own list) for his own account first. Off = nothing drawn, no call.
  betaFeedback: true,
  // "Share your film" for DATA films (Ryan's order 12-02; words FOR RYAN'S YES in docs/share-your-film-words-1202.md): Copy link, Download the video and a ready caption, on the app's Public page panel, in a Share row in My films
  // and on the public film page. 'account' = ON only for an account whose own switch list names shareFilm (the app). The PUBLIC film page has no account, so there the block shows ONLY when this is exactly true (or in local mock mode).
  // Compilations never get it. Undo: false.
  shareFilm: 'account',
  // The lyric card choice (three designs) in the live editor's Look panel (NEXT-WEB 189). Needs liveEditor and SQL 20261031000200_lyric_card_look.sql. OFF until Ryan has seen it; the song film does not draw the cards yet.
  lyricCards: false,
  // Departments in the top bar, with 'Coming soon' pages (NEXT-WEB 147; Ryan 2026-10-26 17:52; proposals/WEB-DEPARTMENTS.md). Needs connectAi and aiFirst; the server's my_departments() says which show.
  // ON (Ryan's typed yes 2026-10-28 10:59, Q303), with the words as drafted (Q244 answered). WEB 2026-11-20 (Ryan's 06:25 order: the departments bar and cards on EVERY signed-in page for EVERY account, admin included; his 11:01 goal: a new user reaches every department page): the bar, the cards and the Coming soon pages now show to every signed-in account; the Start door stays for invited accounts only; the server's my_departments() still says which ones open.
  departments: true,
  // The TV screen page for Guess the next line (/game-tv/; NEXT-WEB 203): replays a RECORDED sample game made by FACES' engine over a made-up transcript. Draft words for Ryan. OFF until he has seen it.
  gameTv: false,
  // The PHONE page for Guess the next line (/game-phone/; CLOUD-SITE 11-02): join with the TV's code and send a typed guess. Only the SAMPLE room works and nothing leaves the phone (the real room is not built). Text only. Draft words for Ryan. OFF until he has seen it.
  gamePhone: false,
  // THE GAMES DEPARTMENT, LIVE (GAMES 11-27, Claude 08:10 'turn the other departments on'): a live round of Guess the next line. 'account' = ON only for an account whose own switch list names
  // `games` (the server's my_switches(), set by an admin), so Ryan's own account first. For those accounts the Games page in the top bar hosts a room (assets/app-games.js); /game-phone/
  // opens in live mode for anyone (no sign-in on a phone), but a room exists only while such a host has one open. Undo: false (everyone back to Coming soon and the sample room).
  games: 'account',
  // GAMES 12-03 (Ryan 15:4x, the Games plan): the S1 streaming watch-along on the Games page has its own switch. 'account' = ON only for an account whose own
  // switch list names `gameWatch` (set by an admin; Ryan's own account first, to test it with Prime Video and Hulu). Every other account, even one with `games`,
  // sees the choice as Coming soon. Undo: false (Coming soon for every account).
  gameWatch: 'account',
  // The Geographic Intelligence demo page (/geo-demo/; NEXT-WEB 198): shaded areas, markers, a clicked site, a ring and labelled counts, on SYNTHETIC data only. Draft words for Ryan. OFF until he has seen it.
  geoDemo: false,
  // Open sign-up (Ryan 11-21 11:30; LAUNCH-WED-1125 row 1): this switch SHOWS "Create an account" (sign-in page, /ryagram/) and runs the join call. TRUE on branch web-signup-open-1122, for the Wed 11-25 push ONLY AFTER the server half is on:
  // join_open ON and waiting_accounts OFF (a new account is then ACTIVE at once; welcome credits are not granted, Q679 A; an invite code still grants its own). With waiting_accounts ON (the brake) the same page makes a WAITING
  // account that sees "You are on the list" (pages: waiting screen, #/admin/waiting). If the server is not open the form says "not open yet". Push this value only after the join test with a new address passes. Set false to hide the Create link.
  waitingAccounts: true,
  // On the geo demo page, a file chooser that loads the PRIVATE real-data file from the person's own computer (NEXT-WEB 204; OpenStreetMap data, attorney rows open). Needs geoDemo. Nothing is uploaded or stored. OFF.
  geoRealData: false,
  // More honest words on the Geographic Intelligence and Games Coming soon pages (NEXT-WEB 200, from the departments brief): what is coming, how numbers and people are treated, what is not built yet. Draft words for Ryan. OFF until he has read them.
  departmentDetails: false,
  // Picture slots on the Games and Geographic Intelligence Coming soon pages and a Forecasts group on the Data films page (CC1 11-05). Each frame asks for /assets/dept-stills/<name>-<n>.svg (then .png) and stays
  // hidden if the file is not there; the stills are not in the repo until Ryan decides. Alt text is the draft in proposals\DEPT-PAGES-STILLS-1105.md. OFF.
  deptStills: false,
  // A small made-up example of a site check on the Geographic Intelligence Coming soon page (CC1 for Claude 15:30, 11-04): made-up places and numbers only (the real Dayton demo is private
  // until attorney row G11). Draft words for Ryan in proposals\CC1-LOCATION-PAGE-WORDS-DRAFT.md. OFF until he has read them.
  locationPreview: false,
  // A forecast on a data film (CC1 for Claude 15:30, 11-04): the live editor's "Show a forecast" and the film page's forecast section draw ENGINE's forecast hand-over (Estimated, with its range
  // and backtest) with RENDERER's look rules; nothing is computed on the page. Draft words for Ryan in proposals\CC1-FORECAST-TOGGLE-WORDS-DRAFT.md. OFF.
  forecastToggle: false,
  // The desktop app's sign-in: the approval page (#/device) and Account > Computers signed in (testers only), the admin Tester computers page, and the Windows download card (testers only). ON (Ryan's typed yes) once the r9 migration is applied and the `node` function is deployed (RYAN-GO-LIVE-SESSION.md part C); only an account with the tester flag, or one that already has a computer, sees anything on Account.
  desktopApp: true,
  // Worker health on #/admin/ops (NEXT-WORKER 72): per render worker, whether it checks in, its engine commit, what it is making or when it last took a
  // film, its free disk and why it may be paused (worked out from what it last reported). Turn on only once SQL 20261031000400 is applied. OFF.
  workerHealth: false,
  // PERMANENTLY OFF (Ryan, 2026-10-04): there is no dataset picker or browse list for users, ever. The
  // catalog (assets/app-catalog-data.js) is the internal list Ryagram's AI chooses from, server side;
  // nothing in the app reads these two flags. tests/app-catalog.test.cjs fails if either turns true.
  catalog: false,
  catalogComingSoon: false
});
