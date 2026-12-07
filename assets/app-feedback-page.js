// The one-page Beta feedback form (#/feedback; GAMES 12-06, from the BACKLOG of Ryan's 11:50 line).
// It is NOT a new form: it asks one closed question (which part of Ryagram) and then mounts WEB's one-tap control (assets/beta-feedback.js) for that part,
// so every choice, the 300-character note, the page's refusals and the call (BUILDER's my_beta_feedback_add) are the control's own, unchanged.
// Behind the same switch as the control ('betaFeedback', OFF; on in mock mode): while it is off, the route is not taken and the account page shows no link.
// The parts are the control's PARTS; their names are the server's own labels (supabase/migrations/20261129000100_beta_feedback.sql, ryagram_private.beta_parts),
// and tests/feedback-page.test.mjs checks the two lists agree. A part the server does not know is not offered: adding one is a migration, BUILDER's (karaoke and community: BUILDER b690ab9a).
// FOR RYAN'S YES: every public word is in WORDS below.
(() => {
  const LABELS = { compilations: 'Compilations', compilations_app: 'The desktop app', games: 'Games', geo_intelligence: 'Geographic Intelligence',
    editor: 'The live editor', amv_maker: 'The AMV maker', calibrate: 'Help tune Ryagram', data_films: 'Data films', zoom_map: 'The zoom map',
    karaoke: 'Karaoke', community: 'Community' };      // BUILDER b690ab9a (20261206000200): lands together with it, never ahead
  const WORDS = {
    heading: 'Beta feedback',
    intro: 'Tell us how Ryagram is going. Pick the part, then say how it went. One note at a time; you can send another after.',
    partLabel: 'Which part of Ryagram is this about?',
    partNone: 'Choose a part',
    pick: 'Choose a part above to see the form.',
    accountTitle: 'Beta feedback',
    accountLine: 'Something broke, or worked well? ',
    accountLink: 'Tell us on the feedback page'
  };
  const HASH = '#/feedback';

  const on = () => !!(typeof window !== 'undefined' && window.ryagramBetaFeedback && window.ryagramBetaFeedback.enabled());
  // The parts offered: the control's own list, in its order, each with the server's label. A part with no label is left out rather than shown by its id.
  const parts = () => (on() ? window.ryagramBetaFeedback.PARTS.filter(p => Object.prototype.hasOwnProperty.call(LABELS, p)) : []);

  function view({ h }) {
    const F = window.ryagramBetaFeedback;
    const holder = h('div', { class: 'feedback-page-form', 'data-feedback-holder': '' }, h('p', { class: 'form-note' }, WORDS.pick));
    const pick = h('select', { id: 'feedback-part', 'aria-label': WORDS.partLabel },
      h('option', { value: '' }, WORDS.partNone), ...parts().map(p => h('option', { value: p }, LABELS[p])));
    pick.addEventListener('change', () => {
      const part = parts().includes(pick.value) ? pick.value : '';
      const control = part ? F.mount({ part, subject_kind: 'none', subject_id: null }) : null;
      holder.replaceChildren(control || h('p', { class: 'form-note' }, WORDS.pick));
    });
    return [h('a', { href: '#/', class: 'back' }, '← All projects'), h('h1', { tabindex: '-1' }, WORDS.heading), h('p', { class: 'form-intro' }, WORDS.intro),
      h('label', { class: 'feedback-page-part', for: 'feedback-part' }, h('strong', {}, WORDS.partLabel), ' ', pick), holder];
  }

  // The account page's link, or null while the switch is off.
  function accountLink(h) {
    if (!on()) return null;
    return h('section', { class: 'account-section', 'data-feedback-link': '' }, h('h2', {}, WORDS.accountTitle), h('p', {}, WORDS.accountLine, h('a', { href: HASH }, WORDS.accountLink), '.'));
  }

  window.ryagramFeedbackPage = Object.freeze({ LABELS, WORDS, HASH, on, parts, view, accountLink });
})();
