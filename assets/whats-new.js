// The What's new page (/whats-new/) and the "What is new" section of the download page (WEB 12-08). Both are hidden until the site switch whatsNew is exactly true in assets/ryagram-config.js (it is false).
// Every element that carries data-wn="<id>" gets its text from window.ryagramWhatsNewWords (assets/whats-new-words.js) with textContent, never as markup. An id that has no string leaves the element empty.
// While the switch is off, /whats-new/ says only "This page is not available yet." and the download page shows nothing new. Nothing is fetched and nothing is stored.
(() => {
  const cfg = window.ryagramConfig, words = window.ryagramWhatsNewWords || {};
  const on = !!cfg && cfg.whatsNew === true;
  for (const el of document.querySelectorAll('[data-wn]')) {
    const id = el.getAttribute('data-wn');
    if (Object.prototype.hasOwnProperty.call(words, id)) el.textContent = words[id];
  }
  for (const el of document.querySelectorAll('[data-wn-on]')) el.hidden = !on;
  for (const el of document.querySelectorAll('[data-wn-off]')) el.hidden = on;
})();
