// The words of the What's new page (/whats-new/) and of the download page's "What is new" section (WEB 12-08, FOR RYAN'S YES).
// One id per string; docs/whats-new-words-1208.md lists the SAME ids and strings, and tests/whats-new-1208.test.mjs fails if the two differ, so Ryan's yes changes the words doc and this file together.
// [VERSION] and [DATE] are visible gaps on purpose: the release runbook (CC1) supplies the real version and date, and a person fills them in on the release day. Nothing here invents either.
(function () {
  'use strict';
  const WORDS = Object.freeze({
    WN1: "What's new",
    WN2: 'This page lists what is new in version [VERSION], from [DATE].',
    WN3: 'Beta',
    WN4: 'What Beta means: Ryagram is still being tested, so things may change or not work as they should.',
    WN5: 'Make a song',
    WN6: 'Make a song is a new choice on the same page as Every time someone says. You paste the words of your song, choose your videos and your music, and press Plan my song. Ryagram looks up each word in your own videos and shows your song word by word, with a note where nobody says a word. Look at each line, then press Make my film. Nothing is uploaded.',
    WN7: 'Make an AMV',
    WN8: 'Make an AMV is a new choice next to Make a song. You choose your music and the folder of your videos, and tick that you have the right to use them. Look first shows the plan: how long the film will be and how many cuts it has. Make it then makes the film. Nothing is uploaded: your music and videos stay on this computer.',
    WN9: 'Videos are listened to once',
    WN10: 'Ryagram now keeps the words it has heard in your videos, on this computer. The first time, it listens to every video. After that, a video it has already heard is not heard again, so changing a word of your song or adding a video only listens to the new ones. If a video file changes, it is heard again. A song plan marks the videos it already heard.',
    WN11: 'This page is not available yet.',
    WD1: 'What is new',
    WD2: 'Version [VERSION], [DATE].',
    WD3: 'New in this version: Make a song (Beta), Make an AMV (Beta), and videos Ryagram has already listened to are not listened to again.',
    WD4: 'See what is new'
  });
  window.ryagramWhatsNewWords = WORDS;
})();
