// The Share box's words and small rules (FACES 12-09: a Share button on every finished film). Pure: no page, no network, no clipboard. It runs in the page and under node (tests).
// Nothing is uploaded by Ryagram: the person posts the film themselves. These functions only build text and web addresses; the page opens one only on the person's own press.
(function (root) {
  'use strict';
  // LEGAL (counsel list): LEGAL_LINE is GAMES' wording and is on the counsel list with the AMV personal-use notice. It sits under the buttons on every Share box. Do not reword it without counsel.
  const LEGAL_LINE = "You're posting this yourself. Only share what you have the rights to.";
  // The dialog's words are GAMES' (proposals GAMES-SHARE-DIALOG-WORDS-1209.md), letter for letter. Never "Posted", "Uploaded" or "Shared" as if Ryagram did it; no promise a platform accepts the video.
  const WORDS = {
    share: 'Share', heading: 'Share your film', shareVideo: 'Share this video', shareHint: "Opens your computer's share menu with the video file.",
    openFolder: 'Open the folder', folderHint: 'Opens the folder with your video, so you can drag it where you want it.',
    postOn: 'Or post it on', rowHint: 'Each one opens in a new tab and copies your caption. Then add the video from your films folder.',
    copiedNote: 'Caption copied. {PLACE} is open in a new tab.', copiedNoteEmail: 'Caption copied. Email is open.',
    copyFail: 'Could not copy the caption. Select it below and copy it yourself.', phoneApp: 'On a computer, {PLACE} may ask you to use its phone app.',
    caption: 'Caption', copy: 'Copy', copied: 'Copied', close: 'Done', madeWithTick: 'Add Made with Ryagram', madeWithLine: 'Made with Ryagram',
    preparing: 'Getting the film ready...',
    tooBig: 'This film is too big to share from here (over 200 MB). Use Open the folder.',
    noRead: 'The film could not be read. It is still in your films folder.', folderOpened: 'Opened the folder.',
    fallbackTitle: 'My film', amvTitle: 'My AMV', songTitle: 'My song film',
    legal: LEGAL_LINE,
  };
  const SHARE_FILE_MAX = 200000000;                  // bytes: a bigger film is never read into the page for the share sheet (Open the folder still works)
  const TITLE_MAX = 100, X_MAX = 240;
  const PLATFORMS = ['youtube', 'tiktok', 'instagram', 'facebook', 'x', 'whatsapp', 'email'];
  const PLATFORM_NAMES = { youtube: 'YouTube', tiktok: 'TikTok', instagram: 'Instagram', facebook: 'Facebook', x: 'X', whatsapp: 'WhatsApp', email: 'Email' };
  const PLAIN = { youtube: 'https://www.youtube.com/upload', tiktok: 'https://www.tiktok.com/upload', instagram: 'https://www.instagram.com/', facebook: 'https://www.facebook.com/' };

  const oneLine = s => String(s === null || s === undefined ? '' : s).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim();
  // A path or a drive letter never goes into a caption: a name that holds one is not used at all.
  function looksLikePath(s) { return /[\/]/.test(s) || /^[A-Za-z]:/.test(s) || /(^|\s)[A-Za-z]:[\/]/.test(s) || /^\./.test(s) || /^~/.test(s); }
  // The film's own name -> a plain title. The date and time stamp the maker adds is dropped; a bare amv- / song- name gets its own plain title.
  function titleFromName(name) {
    let n = oneLine(name);
    if (!n || looksLikePath(n)) return WORDS.fallbackTitle;
    n = n.replace(/\.mp4$/i, '').replace(/[-_ ]?\d{8}[-_]\d{4,6}([-_][0-9a-fA-F]{2,8})?$/, '').trim();
    if (/^amv$/i.test(n)) return WORDS.amvTitle;
    if (/^song$/i.test(n)) return WORDS.songTitle;
    n = oneLine(n.replace(/[-_]+/g, ' '));
    if (!n || looksLikePath(n)) return WORDS.fallbackTitle;
    return n.length > TITLE_MAX ? n.slice(0, TITLE_MAX).trim() : n;
  }
  // The caption the person starts from (they edit it before copying): the title, then the film's own one-line description when the page has one (a path or drive letter in it is dropped).
  // 'Made with Ryagram' is added only when the person ticks the box (withMade), never by default. Nothing from inside the film, no path, no folder name.
  function captionFor(name, desc, withMade) {
    const title = titleFromName(name);
    let d = oneLine(desc);
    if (!d || looksLikePath(d)) d = '';
    const lines = [title].concat(d ? [d] : [], withMade ? [WORDS.madeWithLine] : []);
    return { title, description: d, text: lines.join('\n') };
  }
  const cut = (s, n) => (s.length > n ? s.slice(0, n - 3).trim() + '...' : s);
  // The address a platform button opens. Only well-known public pages; the caption rides in the address only where the platform takes it (x, whatsapp, email). Every other platform gets the caption on the clipboard.
  // email has no new tab (a mailto link). cap = true when the address itself carries the caption.
  function platformUrl(id, cap) {
    cap = cap || {};
    const text = String(cap.text === undefined ? '' : cap.text), title = oneLine(cap.title === undefined ? text.split('\n')[0] : cap.title);
    if (Object.prototype.hasOwnProperty.call(PLAIN, id)) return { href: PLAIN[id], newTab: true, inUrl: false };
    if (id === 'x') return { href: 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(cut(text, X_MAX)), newTab: true, inUrl: true };
    if (id === 'whatsapp') return { href: 'https://wa.me/?text=' + encodeURIComponent(text), newTab: true, inUrl: true };
    if (id === 'email') return { href: 'mailto:?subject=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(text), newTab: false, inUrl: true };
    return null;
  }
  const sizeOk = n => typeof n === 'number' && isFinite(n) && n >= 0 && n <= SHARE_FILE_MAX;
  // Feature detection for the computer's own share sheet with a FILE: the browser must have share() and canShare(), and say yes to a small stand-in file of the same kind.
  function canShareFiles(nav, FileCtor) {
    try {
      if (!nav || typeof nav.share !== 'function' || typeof nav.canShare !== 'function' || typeof FileCtor !== 'function') return false;
      return nav.canShare({ files: [new FileCtor([''], 'film.mp4', { type: 'video/mp4' })] }) === true;
    } catch (e) { return false; }
  }
  const canCopy = nav => !!(nav && nav.clipboard && typeof nav.clipboard.writeText === 'function');
  const api = { LEGAL_LINE, WORDS, SHARE_FILE_MAX, X_MAX, PLATFORMS, PLATFORM_NAMES, oneLine, looksLikePath, titleFromName, captionFor, platformUrl, sizeOk, canShareFiles, canCopy };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.ryagramShareModel = api;
}(typeof window !== 'undefined' ? window : globalThis));
