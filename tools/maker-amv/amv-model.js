// The AMV board's words and small rules (FACES 12-07, S1). Pure: no page, no network. Every sentence the board says on its own is a constant here or in amv.js; the plan's own sentences come from the maker, already cleaned.
(function () {
  'use strict';
  const mmss = ms => { const s = Math.max(0, Math.round((Number(ms) || 0) / 1000)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
  const WORDS = {
    heading: 'Make an AMV',
    stepMusic: 'Your music', pickMusic: 'Choose your music', pickMusicAgain: 'Choose other music', noMusic: 'No music chosen yet.',
    stepVideos: 'Your videos', pickFolder: 'Choose the folder of your videos', pickFolderAgain: 'Choose another folder', noFolder: 'No folder chosen yet.',
    rights: 'I have the right to use this music and these videos.',
    tempoLabel: 'Tempo of the song (beats per minute)', tempoHelp: 'Not sure? Count the beats you tap along to in 15 seconds and multiply by 4.', tempoBad: 'Type a number from 40 to 250.',
    look: 'Look first', make: 'Make it', stop: 'Stop',
    planTitle: 'The plan', planHint: 'Nothing is made yet. Read this, then press Make it.',
    working: 'Working on your film', making: 'Making your film', looking: 'Looking at your videos', stopping: 'Stopping...', readingClip: 'Reading clip',
    cannotStop: 'The film is being made now and cannot be stopped. Wait for it to finish.', stopLate: 'Stop may come too late if the film is already being made.',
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
    if (typeof p.tempo_given === 'number') out.push('Tempo: ' + p.tempo_given + ' beats a minute (the one you typed).');
    if (m.cuts != null) out.push('Cuts: ' + m.cuts + '.');
    if (m.shots_used != null && m.shots_total != null) out.push('Shots used: ' + m.shots_used + ' of ' + m.shots_total + '.');
    if (m.clips_read != null) out.push('Videos read: ' + m.clips_read + (m.clips_left_out ? ', left out: ' + m.clips_left_out : '') + '.');
    const b = p.beats_per_cut;                                         // {min, max} from the engine's beats_per_cut
    if (b && typeof b.min === 'number' && typeof b.max === 'number') out.push(b.min <= 0 ? 'Cuts last up to ' + b.max + ' beats.' : b.min === b.max ? 'Cuts last ' + b.min + (b.min === 1 ? ' beat.' : ' beats.') : 'Cuts last ' + b.min + ' to ' + b.max + ' beats.');
    const pt = p.parts;                                                // {loud, calm, labels} counted by the maker
    if (pt && (pt.loud || pt.calm)) out.push('Parts: ' + (pt.loud || 0) + ' loud, ' + (pt.calm || 0) + ' calm.');
    if (pt && Array.isArray(pt.labels) && pt.labels.length) out.push('Named parts: ' + pt.labels.join(', ') + '.');
    if (p.shortfall) out.push(p.shortfall);
    else if (p.short) out.push('The film will be shorter than the music.');
    return out;                                                         // the engine's own summary is never shown: this list is the plain summary, built from the metrics
  }
  const effectsLine = p => (p && p.effects && p.effects.length ? 'Effects on: ' + p.effects.join(', ') + '.' : '');
  // The tempo box: empty clears it; otherwise a plain number from 40 to 250 (the engine's own range). {ok, value}: value null when cleared.
  function parseTempo(text) {
    const t = String(text === null || text === undefined ? '' : text).trim();
    if (t === '') return { ok: true, value: null };
    if (!/^\d{1,3}(\.\d{1,2})?$/.test(t)) return { ok: false, value: null };
    const n = Number(t);
    return n >= 40 && n <= 250 ? { ok: true, value: n } : { ok: false, value: null };
  }
  // What the engine guessed, said as a guess: never filled in for the person.
  const tempoGuess = n => (typeof n === 'number' && n >= 40 && n <= 250 ? "Ryagram's best guess was " + (Math.round(n * 10) / 10) + '. Use it only if it sounds right.' : '');
  const isNum = v => typeof v === 'number' && v === v;
  function progressLine(pr) {
    if (!pr) return '';
    if (pr.phase === 'reading' && isNum(pr.clip) && isNum(pr.of) && pr.of > 0) return WORDS.readingClip + ' ' + pr.clip + ' of ' + pr.of + (pr.name ? ': ' + pr.name : '');
    if (pr.phase === 'making' && isNum(pr.done) && isNum(pr.of) && pr.of > 0) return WORDS.making + ': ' + pr.done + ' of ' + pr.of + ' done';
    return pr.stage || 'Working on it';
  }
  // The bar: the clips FINISHED out of all of them while reading (so it is n-1 of n at the last clip, never full by a guess); once the engine says it is making the film, its own done of n.
  // No bar value (an indeterminate bar) for a stage the page does not know, for the start and for the long quiet after the last clip.
  function progressBar(pr) {
    if (!pr || !isNum(pr.of) || pr.of <= 0) return null;
    if (pr.phase === 'making') return isNum(pr.done) ? { max: pr.of, value: Math.max(0, Math.min(pr.of, pr.done)) } : null;
    if (pr.phase !== 'reading' || !isNum(pr.clip)) return null;
    return { max: pr.of, value: Math.max(0, Math.min(pr.of - 1, pr.clip - 1)) };
  }
  // The card's heading: neutral until the engine says it is making the film.
  function cardHeading(st) {
    if (st.stopping) return WORDS.stopping;
    if (st.state === 'planning') return WORDS.looking;
    return st.progress && st.progress.phase === 'making' ? WORDS.making : WORDS.working;
  }
  // From the making stage on (or when the page cannot tell any more) a Stop does nothing: the words say so, and Stop is off.
  function stopNote(st) {
    if (!st || st.state !== 'building' || !st.progress) return '';
    return st.progress.phase === 'making' ? WORDS.cannotStop : st.progress.phase === 'unsure' ? WORDS.stopLate : '';
  }
  // What each control may do, from the maker's own answer (the maker checks every one again).
  function can(st) {
    st = st || {};
    const idle = !st.busy, chosen = !!st.song && !!st.folder;
    return {
      choose: idle,
      tick: idle && chosen,
      tempo: idle && !!st.song,
      look: idle && chosen && !!st.rights,
      make: idle && chosen && !!st.rights && !!st.plan && st.plan.buildable !== false && ['planned', 'done', 'failed', 'cancelled'].includes(st.state),
      stop: !!st.busy && !st.stopping && !(st.state === 'building' && !!st.progress && st.progress.phase === 'making'),       // refused only once the engine says making; in the not-sure state Stop works, with a line that it may come too late
    };
  }
  window.ryagramAmvModel = { mmss, WORDS, SHOW_NOTICE, NOTICE_DRAFT, parseTempo, tempoGuess, planLines, effectsLine, progressLine, progressBar, cardHeading, stopNote, can };
}());
