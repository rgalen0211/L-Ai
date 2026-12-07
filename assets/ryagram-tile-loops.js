// The film tiles on the Ryagram page (Ryan 12-06): each plays a short muted loop that starts when the tile is on screen and
// pauses when it leaves. A click or tap anywhere on the picture (or Enter/Space on the button laid over it) pauses or plays it;
// there are no player controls. People who ask for reduced motion get the poster, paused, and can press play. A tile the
// visitor paused stays paused until they press it again. A video the browser refuses to play stays on its poster.
(() => {
  const tiles = [...document.querySelectorAll('video.rg-tile-loop')];
  if (!tiles.length) return;
  const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  const state = new Map();                                   // video -> { held: visitor paused it }
  const play = v => { try { const p = v.play(); if (p && p.catch) p.catch(() => {}); } catch { /* stays on its poster */ } };
  const label = (btn, v) => btn.setAttribute('aria-label', (v.paused ? 'Play: ' : 'Pause: ') + (v.getAttribute('data-name') || 'this film'));

  for (const v of tiles) {
    v.removeAttribute('autoplay'); v.removeAttribute('controls'); v.controls = false;
    state.set(v, { held: reduced });
    const btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'rg-loop-toggle';
    label(btn, v);
    btn.addEventListener('click', () => {
      const s = state.get(v);
      if (v.paused) { s.held = false; play(v); } else { s.held = true; v.pause(); }
      label(btn, v);
    });
    v.addEventListener('play', () => label(btn, v));
    v.addEventListener('pause', () => label(btn, v));
    v.parentNode.appendChild(btn);
  }
  if (reduced) for (const v of tiles) v.pause();
  if (typeof IntersectionObserver !== 'function') { if (!reduced) for (const v of tiles) play(v); return; }
  const watcher = new IntersectionObserver(entries => {
    for (const e of entries) {
      const s = state.get(e.target);
      if (e.isIntersecting) { if (!reduced && !s.held) play(e.target); } else e.target.pause();   // reduced motion: a tile the visitor started still stops when it leaves, but never starts by itself
    }
  }, { threshold: 0.35 });
  for (const v of tiles) watcher.observe(v);
})();
