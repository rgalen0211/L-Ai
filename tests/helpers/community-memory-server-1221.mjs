// An in-memory model of the server half the Community pages call (WEB 12-21): the report calls of 20261206000300/0600 and the v1 calls of 20261221000100, with the SAME sentences for the
// cases the page tests use. It is NOT the proof: tests/community-v1-1221.test.mjs runs the same cases against the real local Postgres (supabase/tests/test_community_v1_page_1221.py).
export const PERSON = '00000000-0000-0000-0000-000000000002', PERSON2 = '00000000-0000-0000-0000-000000000005', WORKER = '00000000-0000-0000-0000-000000000003', ADMIN = '00000000-0000-0000-0000-000000000001';
const REASONS = ['copyright', 'private_person', 'sexual_real_person', 'minor', 'impersonation', 'harassment', 'other'];
const err = (message, code) => ({ error: { message, code } });
export function memoryServer() {
  let reports, hidden, profiles, posts, open, n;
  const reset = () => { reports = []; hidden = []; profiles = new Map(); posts = []; open = false; n = 0; };
  reset();
  const at = () => new Date(Date.UTC(2026, 11, 21, 12, 0, n)).toISOString();
  const pid = () => 'p' + String(++n).padStart(22, 'a');
  const isHidden = p => hidden.some(h => h.kind === (p.kind === 'recipe' ? 'recipe' : 'media') && h.id === p.id);
  const visible = p => p.status === 'public' && !isHidden(p) && profiles.has(p.owner);
  const card = p => { const pr = profiles.get(p.owner); return { id: p.id, kind: p.kind, item_kind: p.kind === 'recipe' ? 'recipe' : 'media', title: p.title, summary: p.summary, licence: p.licence || null, youtube_id: p.youtube_id || null, credit: p.credit || null,
    at: p.at, film_slug: null, handle: pr.handle, display_name: pr.display_name, official: pr.official }; };
  const sorted = () => posts.filter(visible).sort((a, b) => (a.at < b.at ? 1 : a.at > b.at ? -1 : a.id < b.id ? -1 : 1));
  return {
    async reset() { reset(); },
    async seed(items) {
      if (!profiles.has(ADMIN)) profiles.set(ADMIN, { handle: 'ryagram', display_name: 'Ryagram', bio: 'Films and recipes made by Ryagram.', official: true });
      for (const it of items) {
        const seedKey = it.kind + ':' + it.key;
        if (posts.some(p => p.seed_key === seedKey)) continue;
        if (it.kind === 'recipe') posts.push({ id: pid(), owner: ADMIN, kind: 'recipe', title: it.listing.title, summary: it.listing.summary, licence: it.listing.licence.id, listing: it.listing, status: 'public', at: at(), seed_key: seedKey });
        else posts.push({ id: pid(), owner: ADMIN, kind: 'video', title: it.title, summary: it.summary || null, youtube_id: it.key, credit: it.credit || null, status: 'public', at: at(), seed_key: seedKey });
      }
    },
    async posting(v) { open = !!v; },
    async adminSet(id, status) { const p = posts.find(x => x.id === id); if (p) p.status = status; },
    async decide(kind, id, decision) { const i = hidden.findIndex(h => h.kind === kind && h.id === id); if (decision === 'take_down' && i < 0) hidden.push({ kind, id }); if (decision === 'keep' && i >= 0) hidden.splice(i, 1); },
    async rows(kind, id) { return reports.filter(r => r.kind === kind && r.id === id).map(r => ({ reason: r.reason, note: r.note, next: r.next })); },
    async call(who, name, a = {}) {
      if (name === 'community_hidden_list') return { data: hidden.map(h => ({ kind: h.kind, id: h.id })) };
      if (name === 'community_feed') {
        const lim = Math.min(Math.max(a.p_limit || 30, 1), 100);
        return { data: sorted().filter(p => (!a.p_kind || p.kind === a.p_kind) && (!a.p_before || p.at < a.p_before)).slice(0, lim).map(card) };
      }
      if (name === 'community_profile') {
        const h = String(a.p_handle || '').trim().toLowerCase();
        const e = [...profiles.entries()].find(([, v]) => v.handle === h);
        if (!e) return { data: null };
        return { data: { ...e[1], since: at(), posts: sorted().filter(p => p.owner === e[0]).map(card) } };
      }
      if (name === 'community_recipe') { const p = posts.find(x => x.id === a.p_id && x.kind === 'recipe' && visible(x)); return { data: p ? p.listing.recipe : null }; }
      if (who === 'anon') return err('permission denied for function ' + name, '42501');
      if (who === WORKER) return err('A worker account is not a person.', '42501');
      if (name === 'my_community_posts') {
        return { data: { profile: profiles.get(who) || null, posting_open: open,
          posts: posts.filter(p => p.owner === who).sort((x, y) => (x.at < y.at ? 1 : -1)).map(p => ({ id: p.id, kind: p.kind, title: p.title, status: p.status, at: p.at, hidden: isHidden(p) })) } };
      }
      if (name === 'my_community_profile_set') {
        const h = String(a.p_handle || '');
        if (!/^[a-z0-9][a-z0-9-]{2,29}$/.test(h)) return err('A handle is 3 to 30 lowercase letters, digits or dashes, starting with a letter or a digit.', '22023');
        if (h === 'ryagram' && who !== ADMIN) return err('That handle is kept for Ryagram. Pick another.', '22023');
        if ([...profiles.entries()].some(([o, v]) => v.handle === h && o !== who)) return err('That handle is taken. Pick another.', 'PT409');
        if (!a.p_display_name || a.p_display_name.length > 40) return err('Pick a name to show, 1 to 40 characters.', '22023');
        profiles.set(who, { handle: h, display_name: a.p_display_name, bio: a.p_bio || null, official: false });
        return { data: profiles.get(who) };
      }
      if (name === 'my_community_post_recipe') {
        if (!open) return err('Posting to Community is not open yet.', '42501');
        if (!profiles.has(who)) return err('Make your Community profile first: pick a handle and a name to show.', '22023');
        if (posts.filter(p => p.owner === who).length >= 10) return err('You have posted 10 times today. Try again tomorrow.', 'PT429');
        const L = a.p_listing, id = pid(), st = a.p_page_says_review ? 'waiting_review' : 'public';
        posts.push({ id, owner: who, kind: 'recipe', title: L.title, summary: L.summary, licence: L.licence.id, listing: L, status: st, at: at() });
        return { data: { id, status: st, review: [] } };
      }
      if (name === 'my_community_post_withdraw') {
        const p = posts.find(x => x.id === a.p_id && x.owner === who && ['public', 'waiting_review'].includes(x.status));
        if (!p) return err('No post of yours to take down with that id.', 'PT404');
        p.status = 'withdrawn'; return { data: { id: p.id, status: 'withdrawn' } };
      }
      if (name !== 'my_community_report_add') return err('Could not find the function public.' + name, 'PGRST202');
      if (!['recipe', 'media'].includes(a.p_item_kind) || !/^[A-Za-z0-9_-]{1,64}$/.test(a.p_item_id || '')) return err('That report is not in the form Community reads.', '22023');
      if (!REASONS.includes(a.p_reason)) return err('Pick why you are reporting this.', '22023');
      if (reports.some(r => r.who === who && r.kind === a.p_item_kind && r.id === a.p_item_id)) return err('You have already reported this. A person will look at it.', 'PT409');
      const next = ['sexual_real_person', 'minor', 'impersonation'].includes(a.p_reason) ? 'hide_now' : a.p_reason === 'copyright' ? 'review_and_copyright_page' : 'review';
      reports.push({ who, kind: a.p_item_kind, id: a.p_item_id, reason: a.p_reason, note: a.p_note || null, next });
      if (next === 'hide_now' && !hidden.some(h => h.kind === a.p_item_kind && h.id === a.p_item_id)) hidden.push({ kind: a.p_item_kind, id: a.p_item_id });
      return { data: { saved: true, next, hidden: next === 'hide_now' } };
    },
  };
}
