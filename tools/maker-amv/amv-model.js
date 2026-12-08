// The AMV board's words and small rules (FACES 12-07, S1). Pure: no page, no network. Every sentence the board says on its own is a constant here or in amv.js; the plan's own sentences come from the maker, already cleaned.
(function () {
  'use strict';
  const mmss = ms => { const s = Math.max(0, Math.round((Number(ms) || 0) / 1000)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
  const WORDS = {
    heading: 'Make an AMV',
    stepMusic: 'Your music', pickMusic: 'Choose your music', pickMusicAgain: 'Choose other music', noMusic: 'No music chosen yet.',
    stepVideos: 'Your videos', pickFolder: 'Choose the folder of your videos', pickFolderAgain: 'Choose another folder', noFolder: 'No folder chosen yet.',
    rights: 'I have the right to use this music and these videos.',
    look: 'Look first', make: 'Make it', stop: 'Stop',
    planTitle: 'The plan', planHint: 'Nothing is made yet. Read this, then press Make it.',
    working: 'Making your film', stopping: 'Stopping...',
    filmTitle: 'Your film', filmPath: 'Your film is at: ', openFolder: 'Open the folder', folderOpened: 'Opened the folder.',
    noPlay: 'The film cannot be played here. Open the folder to watch it.',
    local: 'Nothing here is uploaded. Your music and videos stay on this computer.',
    notRunning: 'The AMV maker did not answer. Is it still open?',
  };
  // DRAFT, needs the owner's yes: not shown until SHOW_NOTICE is switched on.
  const SHOW_NOTICE = false;
  const NOTICE_DRAFT = "Made on your computer from your own files, for your own use. Ryagram does not host or share this film. Videos made from other people's shows and songs can be taken down if you post them.";
  function planLines(p) {
    if (!p) return [];
    const m = p.metrics || {}, out = [];
    if (m.planned_ms != null) out.push('Length: ' + mmss(m.planned_ms) + (m.song_ms != null ? ' (the music is ' + mmss(m.song_ms) + ').' : '.'));
    if (m.cuts != null) out.push('Cuts: ' + m.cuts + '.');
    if (m.shots_used != null && m.shots_total != null) out.push('Shots used: ' + m.shots_used + ' of ' + m.shots_total + '.');
    if (m.clips_read != null) out.push('Videos read: ' + m.clips_read + (m.clips_left_out ? ', left out: ' + m.clips_left_out : '') + '.');
    if (typeof p.beats_per_cut === 'number') out.push('A cut lasts about ' + p.beats_per_cut + (p.beats_per_cut === 1 ? ' beat.' : ' beats.'));
    if (p.shortfall) out.push(p.shortfall);
    else if (p.short) out.push('The film will be shorter than the music.');
    if (p.summary) out.push(p.summary);
    return out;
  }
  const effectsLine = p => (p && p.effects && p.effects.length ? 'Effects on: ' + p.effects.join(', ') + '.' : '');
  function progressLine(pr) {
    if (!pr) return '';
    let t = pr.stage || 'Working on it';
    if (typeof pr.clip === 'number' && typeof pr.of === 'number' && pr.of > 0) t += ', clip ' + pr.clip + ' of ' + pr.of;
    if (pr.name) t += ': ' + pr.name;
    return t;
  }
  // What each control may do, from the maker's own answer (the maker checks every one again).
  function can(st) {
    st = st || {};
    const idle = !st.busy, chosen = !!st.song && !!st.folder;
    return {
      choose: idle,
      tick: idle && chosen,
      look: idle && chosen && !!st.rights,
      make: idle && chosen && !!st.rights && !!st.plan && st.plan.buildable !== false && ['planned', 'done', 'failed', 'cancelled'].includes(st.state),
      stop: !!st.busy && !st.stopping,
    };
  }
  window.ryagramAmvModel = { mmss, WORDS, SHOW_NOTICE, NOTICE_DRAFT, planLines, effectsLine, progressLine, can };
}());
