// Community version 1, the page half (WEB 12-21, CC1's v1 paste; HOLD: nothing live). One script for three pages, chosen by <body data-community-page="feed|profile|post">:
//   feed    /community/            the newest public posts from community_feed(p_kind, p_before, p_limit) with Load more; if the feed cannot load, Ryagram's own Beta 1 cards stay and a one-line note says so
//   profile /community/profile/?h= community_profile(p_handle): name, handle, bio, the Ryagram mark, the person's posts; an unknown handle gets a plain message
//   post    /community/post/       signed in (the same sign-in as /app/): posting closed / make a profile / post a recipe / My posts with Take down
// EVERY piece of text that came from a person (titles, summaries, handles, names, bios, credits) is set as TEXT, never as HTML: this file never writes HTML, and the page's policy allows no inline script.
// Reports: every card gets the Report button from community-report.js with the card's item kind ('recipe', or 'media' for a film or a video) and its post id.
// EVERY SENTENCE HERE AND IN tools/build-community.py (V1_WORDS) IS DRAFT, PENDING LEGAL REVIEW (listed in proposals/WEB-ATTORNEY-PACKET-STATUS.md, "Community v1 (12-21)").
(() => {
  const WORDS = Object.freeze({
    feed_h: 'Latest posts',
    more: 'Load more',
    feed_failed: "The latest posts could not be loaded, so this shows Ryagram's own posts.",
    more_failed: 'More posts could not be loaded. Try again later.',
    by: 'by ',
    official: 'Ryagram',
    votes: 'votes', soon: 'soon', vote_label: 'Vote, coming soon', comments: 'Comments', share: 'Share', copied: 'Link copied', share_failed: 'Copy this link: ',
    empty: 'Nothing here yet.', empty_film: 'No films posted yet. Sharing your own is coming soon.', filter_failed: 'These posts could not be loaded. Try again later.',
    link_gone: 'That post is not here any more.',
    now: 'just now', ago: ' ago', minute: 'minute', hour: 'hour', day: 'day',
    step_videos: 'Your videos', step_recipe: 'This recipe', step_film: 'Your film',
    tag_recipe: 'Recipe', tag_film: 'Film', tag_video: 'Video',
    licence: 'Licence: ',
    credit: 'Credit: ',
    use: 'Use this recipe',
    watch: 'Watch the film',
    play: 'Play video',
    play_label: 'Play the video: ',
    recipe_failed: 'This recipe could not be downloaded. Try again later.',
    profile_none: 'No profile with that name',
    profile_failed: 'This profile could not be loaded. Try again later.',
    profile_handle: 'Handle: ',
    profile_noposts: 'No posts yet.',
    posted: 'Posted',
    posted_review: 'A person will look at it first',
    pick_file: 'Choose a recipe file first.',
    not_recipe: 'That file is not a recipe file.',
    lists_failed: 'The checks could not be loaded, so nothing was sent. Try again later.',
    refused: 'This recipe cannot be posted yet. Change what is listed here and try again.',
    review: 'A person will check these before it is shown:',
    send_failed: 'That could not be sent. Try again later.',
    mine_none: 'You have not posted anything yet.',
    take_down: 'Take down',
    status_public: 'Public',
    status_waiting_review: 'Waiting for a person to look at it',
    status_hidden_by_admin: 'Hidden',
    status_withdrawn: 'Taken down',
    status_hidden: 'Hidden while a person looks at a report',
    load_failed: 'Your posts could not be loaded. Try again later.',
  });
  const LIMIT = 30, LINK_PAGE = 100, LINK_PAGES = 20;          // a shared link is looked for this far back
  const ID = /^p[A-Za-z0-9_-]{22}$/, HANDLE = /^[a-z0-9][a-z0-9-]{2,29}$/, YT = /^[A-Za-z0-9_-]{11}$/;
  const MAX_RECIPE_BYTES = 256 * 1024;                            // read no more than this much of a chosen file; the rules' own 64 KB limit is applied to the recipe itself
  const LISTS = ['/community-rules/preview-sources.json', '/community-rules/blocked-names.json'];

  // Text only. Nothing in this file sets innerHTML, outerHTML or insertAdjacentHTML.
  const el = (doc, tag, attrs, ...kids) => {
    const n = doc.createElement(tag);
    for (const k of Object.keys(attrs || {})) n.setAttribute(k, attrs[k]);
    for (const c of kids) n.append(typeof c === 'string' ? doc.createTextNode(c) : c);
    return n;
  };
  const show = (n, on) => { if (!n) return; if (on) n.removeAttribute('hidden'); else n.setAttribute('hidden', ''); };
  const say = (n, text) => { if (n) { n.textContent = text; show(n, text !== ''); } };

  function makeClient(win) {
    const cfg = win.ryagramConfig || {};
    if (!(cfg.supabaseUrl && cfg.supabaseKey && win.supabase && win.supabase.createClient)) return null;
    return win.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: false } });   // the same as /app/
  }

  // ------------------------------------------------------------------------------------------------------------------ a card
  // A video's picture is our own copy, handed out by the community-thumb function only while a post that the public can see uses that video (hidden or taken down: no
  // picture). Nothing is asked of YouTube until Play is pressed.
  const thumbUrl = (id, server) => (server ? server + '/functions/v1/community-thumb?id=' + id : null);

  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // The real time the server says the post was made: "3 hours ago" for under 30 days, else the date. No time the server did not send is ever written.
  function timeFor(doc, at, now) {
    const t = typeof at === 'string' ? Date.parse(at) : NaN;
    if (!Number.isFinite(t)) return null;
    const d = new Date(t), date = MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate() + ', ' + d.getUTCFullYear();
    const min = Math.floor(Math.max(0, now - t) / 60000);
    const some = (n, unit) => n + ' ' + unit + (n === 1 ? '' : 's') + WORDS.ago;
    const text = min < 1 ? WORDS.now : min < 60 ? some(min, WORDS.minute) : min < 1440 ? some(Math.floor(min / 60), WORDS.hour) : min < 43200 ? some(Math.floor(min / 1440), WORDS.day) : date;
    return el(doc, 'time', { datetime: at, title: date }, text);
  }

  function metaLine(doc, p, now) {
    const handle = typeof p.handle === 'string' ? p.handle : '';
    const who = HANDLE.test(handle) ? el(doc, 'a', { href: '/community/profile/?h=' + encodeURIComponent(handle) }, handle) : el(doc, 'span', {}, handle);
    const by = el(doc, 'p', { class: 'community-by' }, WORDS.by, who);
    if (p.official === true) by.append(' ', el(doc, 'span', { class: 'rg-tag community-mark' }, WORDS.official));
    const line = el(doc, 'div', { class: 'community-meta' }, el(doc, 'span', { class: 'rg-tag community-kind' }, WORDS['tag_' + p.kind]), ' ', by);
    const when = timeFor(doc, p.at, now);
    if (when) line.append(' ', when);
    return line;
  }

  const soon = doc => el(doc, 'span', { class: 'community-soon' }, WORDS.soon);

  // The row under a post: Comments (not built yet), Share, and the report line that community-report.js adds (attachReports moves it here).
  function footFor(doc, p, ctx) {
    const comments = el(doc, 'button', { type: 'button', class: 'community-act', disabled: '' }, WORDS.comments, ' ', soon(doc));
    const share = el(doc, 'button', { type: 'button', class: 'community-act community-share' }, WORDS.share);
    const said = el(doc, 'span', { class: 'form-note community-share-said', role: 'status', 'aria-live': 'polite' });
    share.addEventListener('click', async () => {
      const url = (ctx.origin || '') + '/community/#' + p.id;
      try { if (await ctx.share(url, String(p.title == null ? '' : p.title)) === 'copied') say(said, WORDS.copied); }
      catch (e) { if (!e || e.name !== 'AbortError') say(said, WORDS.share_failed + url); }   // the person closing the share sheet is not a failure
    });
    return el(doc, 'div', { class: 'community-foot' }, comments, ' ', share, ' ', said);
  }

  // The card of one post, or null when it is not something a public page may show.
  function cardFor(doc, p, ctx) {
    if (!p || typeof p !== 'object' || !ID.test(p.id) || !['recipe', 'film', 'video'].includes(p.kind)) return null;
    if (p.status !== undefined && p.status !== 'public') return null;                 // the server sends only public posts; a page never shows a waiting or hidden one
    const itemKind = p.kind === 'recipe' ? 'recipe' : 'media';                         // a film and a video are reported as media, a recipe as a recipe
    const card = el(doc, 'section', { class: 'recipe-card community-post' + (p.kind === 'recipe' ? '' : ' film-card'), id: p.id, 'data-community-kind': itemKind, 'data-community-post': p.kind });
    const vote = el(doc, 'div', { class: 'community-vote' },
      el(doc, 'button', { type: 'button', disabled: '', 'aria-label': WORDS.vote_label }, '\u25b2'), el(doc, 'b', {}, '0'), el(doc, 'small', {}, WORDS.votes + ' ', soon(doc)));
    const body = el(doc, 'div', { class: 'community-body' }, metaLine(doc, p, ctx.now()), el(doc, 'h3', {}, String(p.title == null ? '' : p.title)));
    if (p.summary) body.append(el(doc, 'p', {}, String(p.summary)));
    if (p.kind === 'recipe') {
      const status = el(doc, 'p', { class: 'form-note', role: 'status', 'aria-live': 'polite' });
      const use = el(doc, 'button', { type: 'button', class: 'button primary recipe-use' }, WORDS.use);
      use.addEventListener('click', async () => {
        try {
          const r = await ctx.client.rpc('community_recipe', { p_id: p.id });
          if ((r && r.error) || !r || r.data === null || typeof r.data !== 'object') throw new Error((r && r.error && r.error.message) || 'no recipe');
          ctx.save(fileName(p.title, p.id), JSON.stringify(r.data, null, 2));
          say(status, '');
        } catch (e) { ctx.log('Community: the recipe download failed.', e && e.message ? e.message : e); say(status, WORDS.recipe_failed); }
      });
      const steps = el(doc, 'p', { class: 'community-steps' }, el(doc, 'span', {}, WORDS.step_videos), ' \u2192 ', el(doc, 'span', {}, WORDS.step_recipe), ' \u2192 ', el(doc, 'span', {}, WORDS.step_film));
      body.append(el(doc, 'div', { class: 'community-recipe' }, steps, use), status);
    } else if (p.kind === 'film') {
      if (typeof p.film_slug === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(p.film_slug)) body.append(el(doc, 'p', {}, el(doc, 'a', { class: 'recipe-tap', href: '/film/?s=' + encodeURIComponent(p.film_slug) }, WORDS.watch)));
    } else if (YT.test(String(p.youtube_id))) {
      // The player is not loaded until it is clicked: no frame and nothing from YouTube before that. The picture is our own copy; without one the box is plain.
      // The button stands UNDER the picture, so it never covers the words on it; the picture itself plays too.
      const holder = el(doc, 'div', { class: 'community-video-holder' });
      const src = thumbUrl(p.youtube_id, ctx.storage);
      if (src) {
        const img = el(doc, 'img', { class: 'community-thumb', src, alt: '', width: '1280', height: '720', loading: 'lazy' });
        img.addEventListener('error', () => img.remove());
        holder.append(img);
      }
      const play = el(doc, 'button', { type: 'button', class: 'button primary community-play' }, WORDS.play);
      const start = () => {
        const frame = el(doc, 'iframe', { class: 'community-video', src: 'https://www.youtube-nocookie.com/embed/' + p.youtube_id + '?autoplay=1&rel=0', title: WORDS.play_label + String(p.title == null ? '' : p.title),
          allow: 'autoplay; encrypted-media; picture-in-picture', allowfullscreen: '', referrerpolicy: 'strict-origin-when-cross-origin' });
        holder.textContent = ''; holder.append(frame); play.remove();
      };
      play.addEventListener('click', start);
      if (src) holder.addEventListener('click', () => { if (play.parentNode) start(); });
      body.append(holder, play);
    }
    if (p.licence) body.append(el(doc, 'p', { class: 'form-note' }, WORDS.licence + String(p.licence)));
    if (p.kind === 'video' && p.credit) body.append(el(doc, 'p', { class: 'form-note' }, WORDS.credit + String(p.credit)));
    card.append(vote, body, footFor(doc, p, ctx));
    return card;
  }
  function fileName(title, id) {
    const s = String(title || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40);
    return (s || 'recipe') + '-' + id.slice(1, 7) + '.json';
  }

  async function attachReports(doc, cards, ctx) {
    for (const c of cards) {
      await ctx.report.addReportRow(doc, c, ctx.client, ctx.rules, ctx.log);
      const row = c.querySelector('p.report-row'), foot = c.querySelector('div.community-foot');
      if (row && foot) foot.append(row);
    }
  }

  // ------------------------------------------------------------------------------------------------------------------ the feed
  async function runFeed(ctx) {
    const { doc } = ctx;
    const feed = doc.querySelector('[data-community-feed]'), stat = doc.querySelector('[data-community-static]'), note = doc.querySelector('[data-community-note]');
    const more = doc.querySelector('[data-community-more]'), head = doc.querySelector('[data-community-feed-h]');
    const fallback = async failed => {                                               // Ryagram's own Beta 1 cards stay, with the one-line note only when the feed failed
      if (failed) say(note, WORDS.feed_failed);
      await ctx.report.run({ document: doc, client: ctx.client, rules: ctx.rules, log: ctx.log, root: stat || doc });
    };
    let kind = null, turn = 0;                                                       // turn: an answer to a filter the person has since left is dropped
    const load = async (before, limit = LIMIT) => {
      const r = await ctx.client.rpc('community_feed', { p_kind: kind, p_before: before, p_limit: limit });
      if (!r || r.error || !Array.isArray(r.data)) throw new Error((r && r.error && r.error.message) || 'the feed was not a list');
      return r.data;
    };
    let first;
    try { if (!ctx.client) throw new Error('no connection'); first = await load(null); } catch (e) { ctx.log('Community: the feed could not be loaded.', e && e.message ? e.message : e); await fallback(true); return; }
    const cards = first.map(p => cardFor(doc, p, ctx)).filter(Boolean);
    if (!cards.length) { await fallback(false); return; }                           // nothing posted yet (or nothing a page may show): today's cards, never an empty page
    if (stat) stat.remove();
    const bar = doc.querySelector('[data-community-bar]'), empty = doc.querySelector('[data-community-empty]');
    show(head, true);
    show(bar, true);
    for (const c of cards) feed.append(c);
    await attachReports(doc, cards, ctx);
    let last = first[first.length - 1], busy = false;
    show(more, first.length >= LIMIT);
    const filters = doc.querySelectorAll('[data-community-filter]');
    for (const f of filters) f.addEventListener('click', async () => {
      const mine = ++turn;
      kind = f.getAttribute('data-community-filter') || null;
      for (const o of filters) o.setAttribute('aria-pressed', String(o === f));
      try {
        const rows = await load(null);
        const next = rows.map(p => cardFor(doc, p, ctx)).filter(Boolean);
        if (mine !== turn) return;
        feed.textContent = '';
        for (const c of next) feed.append(c);
        last = rows[rows.length - 1];
        show(more, rows.length >= LIMIT);
        say(empty, next.length ? '' : kind === 'film' ? WORDS.empty_film : WORDS.empty);
        say(note, '');
        await attachReports(doc, next, ctx);
      } catch (e) {
        if (mine !== turn) return;
        ctx.log('Community: the posts of that kind could not be loaded.', e && e.message ? e.message : e);
        feed.textContent = ''; show(more, false); say(empty, ''); say(note, WORDS.filter_failed);
      }
    });
    if (more) more.addEventListener('click', async () => {
      if (busy) return;
      busy = true;
      const mine = turn;
      try {
        const next = await load(last && last.at ? last.at : null);
        const add = next.map(p => cardFor(doc, p, ctx)).filter(Boolean);
        if (mine === turn) {
          for (const c of add) feed.append(c);
          await attachReports(doc, add, ctx);
          if (next.length) last = next[next.length - 1];
          show(more, next.length >= LIMIT);
          say(note, '');
        }
      } catch (e) { ctx.log('Community: more posts could not be loaded.', e && e.message ? e.message : e); say(note, WORDS.more_failed); }
      busy = false;
    });
    const linked = String(ctx.hash || '').slice(1);
    if (!ID.test(linked)) return;
    let found = cards.find(x => x.getAttribute('id') === linked);
    // A post older than the first page: read on, in order, until it is there (then "Load more" carries on from that point).
    if (!found && first.length >= LIMIT) {
      busy = true;
      const mine = turn;
      try {
        for (let page = 0; !found && page < LINK_PAGES && last && last.at; page++) {
          const next = await load(last.at, LINK_PAGE);
          if (mine !== turn) break;
          const add = next.map(p => cardFor(doc, p, ctx)).filter(Boolean);
          for (const c of add) feed.append(c);
          await attachReports(doc, add, ctx);
          if (next.length) last = next[next.length - 1];
          show(more, next.length >= LINK_PAGE);
          found = add.find(x => x.getAttribute('id') === linked);
          if (next.length < LINK_PAGE) break;
        }
      } catch (e) { ctx.log('Community: the linked post could not be looked for.', e && e.message ? e.message : e); say(note, WORDS.more_failed); busy = false; return; }
      busy = false;
      if (mine !== turn) return;
    }
    if (!found) say(note, WORDS.link_gone);
    else if (found.scrollIntoView) found.scrollIntoView();
  }

  // On a narrow screen the side column folds under one button. Without this script the column just stays in the page.
  function wireSide(doc) {
    const button = doc.querySelector('[data-community-side-button]'), layout = doc.querySelector('[data-community-layout]');
    if (!button || !layout) return;
    show(button, true);
    layout.setAttribute('data-side', 'closed');
    button.addEventListener('click', () => {
      const open = layout.getAttribute('data-side') !== 'open';
      layout.setAttribute('data-side', open ? 'open' : 'closed');
      button.setAttribute('aria-expanded', String(open));
    });
  }

  // ------------------------------------------------------------------------------------------------------------------ a profile
  async function runProfile(ctx) {
    const { doc } = ctx;
    const status = doc.querySelector('[data-profile-status]'), box = doc.querySelector('[data-profile-box]');
    const handle = new URLSearchParams(ctx.search || '').get('h');
    const h = typeof handle === 'string' ? handle.trim().toLowerCase() : '';
    if (!HANDLE.test(h)) { say(status, WORDS.profile_none); return; }
    let r;
    try { r = await ctx.client.rpc('community_profile', { p_handle: h }); } catch (e) { r = { error: { message: e && e.message } }; }
    if (!r || r.error) { ctx.log('Community: the profile could not be loaded.', r && r.error && r.error.message); say(status, WORDS.profile_failed); return; }
    const p = r.data;
    if (p === null || typeof p !== 'object') { say(status, WORDS.profile_none); return; }
    say(status, '');
    const name = doc.querySelector('[data-profile-name]'), hand = doc.querySelector('[data-profile-handle]'), bio = doc.querySelector('[data-profile-bio]');
    const mark = doc.querySelector('[data-profile-mark]'), posts = doc.querySelector('[data-profile-posts]');
    say(name, String(p.display_name == null ? '' : p.display_name));
    say(hand, WORDS.profile_handle + String(p.handle == null ? '' : p.handle));
    say(bio, p.bio ? String(p.bio) : '');
    say(mark, p.official === true ? WORDS.official : '');
    if (ctx.win && ctx.win.document && typeof ctx.win.document.title === 'string') ctx.win.document.title = String(p.display_name || '') + ' | Ryagram';
    const cards = (Array.isArray(p.posts) ? p.posts : []).map(x => cardFor(doc, x, ctx)).filter(Boolean);
    show(box, true);
    for (const c of cards) posts.append(c);
    if (!cards.length) posts.append(el(doc, 'p', { class: 'form-note' }, WORDS.profile_noposts));
    await attachReports(doc, cards, ctx);
  }

  // ------------------------------------------------------------------------------------------------------------------ the post page
  async function runPost(ctx) {
    const { doc, client } = ctx;
    const q = s => doc.querySelector(s);
    const status = q('[data-post-status]'), out = q('[data-post-signedout]'), closed = q('[data-post-closed]'), profileBox = q('[data-post-profile]'), recipeBox = q('[data-post-recipe]');
    const films = q('[data-post-films]'), mine = q('[data-post-mine]'), list = q('[data-post-mine-list]');
    for (const n of [out, closed, profileBox, recipeBox, films, mine]) show(n, false);
    say(status, '');
    if (!(await ctx.report.signedIn(client))) { show(out, true); return; }
    let r;
    try { r = await client.rpc('my_community_posts'); } catch (e) { r = { error: { message: WORDS.load_failed } }; }
    if (!r || r.error || !r.data || typeof r.data !== 'object') { say(status, (r && r.error && r.error.message) || WORDS.load_failed); return; }   // the server's own sentence (a waiting account, a connected AI)
    const state = r.data;
    drawMine(ctx, state.posts, list, mine, status);
    if (!state.posting_open) { show(closed, true); return; }
    if (!state.profile) { show(profileBox, true); return; }
    show(recipeBox, true); show(films, true);
  }

  function drawMine(ctx, posts, list, box, status) {
    const { doc, client } = ctx;
    list.textContent = '';
    const rows = Array.isArray(posts) ? posts : [];
    show(box, true);
    if (!rows.length) { list.append(el(doc, 'li', {}, WORDS.mine_none)); return; }
    for (const p of rows) {
      const words = p.hidden && p.status === 'public' ? WORDS.status_hidden : WORDS['status_' + p.status] || '';
      const li = el(doc, 'li', { 'data-post-id': String(p.id) }, el(doc, 'strong', {}, String(p.title == null ? '' : p.title)), ' ', el(doc, 'span', { class: 'form-note' }, WORDS['tag_' + p.kind] + ': ' + words));
      if (p.status === 'public' || p.status === 'waiting_review') {
        const b = el(doc, 'button', { type: 'button', class: 'button small' }, WORDS.take_down);
        b.addEventListener('click', async () => {
          try {
            const w = await client.rpc('my_community_post_withdraw', { p_id: p.id });
            if (w && w.error) { say(status, w.error.message || WORDS.send_failed); return; }
          } catch (e) { say(status, WORDS.send_failed); return; }
          await runPost(ctx);
        });
        li.append(' ', b);
      }
      list.append(li);
    }
  }

  function wirePost(ctx) {
    const { doc, client, rules } = ctx;
    const q = s => doc.querySelector(s);
    const status = q('[data-post-status]');
    const pf = q('[data-form=profile]'), rf = q('[data-form=recipe]');
    if (pf) pf.addEventListener('submit', async ev => {
      ev.preventDefault();
      const bio = String(q('[data-field=bio]').value || '').trim();
      let r;
      try { r = await client.rpc('my_community_profile_set', { p_handle: String(q('[data-field=handle]').value || '').trim().toLowerCase(), p_display_name: String(q('[data-field=name]').value || '').trim(), p_bio: bio || null }); }
      catch (e) { r = { error: { message: WORDS.send_failed } }; }
      if (r && r.error) { say(status, r.error.message || WORDS.send_failed); return; }
      await runPost(ctx);
    });
    if (rf) rf.addEventListener('submit', async ev => {
      ev.preventDefault();
      const sentences = q('[data-post-sentences]');
      sentences.textContent = '';
      say(status, '');
      const input = q('[data-field=file]'), file = input && input.files && input.files[0];
      if (!file) { say(status, WORDS.pick_file); return; }
      if (file.size > MAX_RECIPE_BYTES) { say(status, rules.WORDS.recipe_big); return; }
      let recipe;
      try { recipe = JSON.parse(await file.text()); } catch (e) { say(status, WORDS.not_recipe); return; }
      let lists;
      try { const [s, b] = await Promise.all(LISTS.map(u => ctx.fetchJson(u))); lists = { sources: s.sources, blocked: b.blocked }; if (!Array.isArray(lists.sources) || !Array.isArray(lists.blocked)) throw new Error('lists'); }
      catch (e) { ctx.log('Community: the rules lists could not be loaded.', e && e.message ? e.message : e); say(status, WORDS.lists_failed); return; }
      const listing = { schema: rules.SCHEMA, title: String(q('[data-field=title]').value || '').trim(), summary: String(q('[data-field=summary]').value || '').trim(),
        licence: { id: q('[data-field=licence]').value, declared: !!q('[data-field=declared]').checked, words: rules.DECLARATION }, preview: null, recipe };
      const result = rules.checkListing(listing, lists);
      const lines = rules.sentences(result);
      if (lines.length) {
        sentences.append(el(doc, 'p', {}, result.status === 'refused' ? WORDS.refused : WORDS.review));
        const ul = el(doc, 'ul', {}); for (const s of lines) ul.append(el(doc, 'li', {}, s)); sentences.append(ul);
      }
      if (result.status === 'refused') return;                                       // a refused listing is never sent
      let r;
      try { r = await client.rpc('my_community_post_recipe', { p_listing: listing, p_page_says_review: result.status === 'needs_review' }); }
      catch (e) { r = { error: { message: WORDS.send_failed } }; }
      if (r && r.error) { say(status, r.error.message || WORDS.send_failed); return; }       // the server's own sentence, as it is
      say(status, r && r.data && r.data.status === 'waiting_review' ? WORDS.posted_review : WORDS.posted);
      if (typeof rf.reset === 'function') rf.reset();
      const keep = status.textContent;
      await runPost(ctx);
      say(status, keep);
    });
  }

  // ------------------------------------------------------------------------------------------------------------------ start
  async function start(opts) {
    const win = opts.window;
    const doc = opts.document, page = doc.querySelector('[data-community-page]');
    const ctx = { doc, client: opts.client, rules: win.ryagramCommunityRules, report: win.ryagramCommunityReport, log: opts.log || (() => {}),
      search: opts.search || '', hash: opts.hash || '', win: opts.win, save: opts.save, fetchJson: opts.fetchJson,
      now: opts.now || (() => Date.now()), storage: (win.ryagramConfig && win.ryagramConfig.supabaseUrl) || '', origin: opts.origin || '',
      share: opts.share || (async () => { throw new Error('no way to share'); }) };
    const kind = page && page.getAttribute('data-community-page');
    if (kind === 'feed') { wireSide(doc); return runFeed(ctx); }
    if (kind === 'profile') return runProfile(ctx);
    if (kind === 'post') { wirePost(ctx); return runPost(ctx); }
  }

  const api = { WORDS, start, cardFor, makeClient, fileName, thumbUrl };
  window.ryagramCommunityV1 = Object.freeze(api);

  if (typeof document !== 'undefined' && !window.RYAGRAM_COMMUNITY_V1_MANUAL) {
    start({
      window, document, client: makeClient(window), search: window.location.search, hash: window.location.hash, origin: window.location.origin, win: window,
      share: async (url, title) => {                                                 // the device's share sheet where there is one, else the link is copied
        if (navigator.share) { await navigator.share({ url, title }); return 'shared'; }
        await navigator.clipboard.writeText(url); return 'copied';
      }, log: (...a) => console.error(...a),
      fetchJson: async u => { const r = await fetch(u, { credentials: 'omit' }); if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); },
      save: (name, text) => {
        const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
        const a = document.createElement('a'); a.setAttribute('href', url); a.setAttribute('download', name); document.body.append(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      },
    });
  }
})();
