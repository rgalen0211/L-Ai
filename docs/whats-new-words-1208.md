# What's new page and download-page lines for the release build: words for Ryan's yes (DRAFT, WEB, Tue 2026-12-08)

Branch web-whats-new-1208 (base: L-Ai cc1-rc3f-lai 5039fa59, CC1's Thursday rehearsal = L15 tip a0812e33 + L16 FACES 089f849f; it is the newest local head that carries the song mode and the AMV mode). origin/main is 9520ceb3 and does not have the song mode yet. Nothing is pushed or live. The page /whats-new/ and the download page's new section stay hidden while the site switch whatsNew is false.

Format: `<id> | what it is | the words`, the same as docs/tester-download-page-words-1128.md. Every line is FOR RYAN'S YES; none is final. assets/whats-new-words.js holds exactly these strings under these ids, and tests/whats-new-1208.test.mjs fails if they differ. [VERSION] and [DATE] are visible gaps: CC1's runbook supplies them on release day.

## The words

WN1 | page title (h1) | What's new
WN2 | version and date line, gaps filled on release day | This page lists what is new in version [VERSION], from [DATE].
WN3 | Beta tag, the same word the song and AMV choices carry | Beta
WN4 | what Beta means, reused unchanged from the download page (T3) | What Beta means: Ryagram is still being tested, so things may change or not work as they should.
WN5 | entry 1 heading | Make a song
WN6 | entry 1: song mode | Make a song is a new choice on the same page as Every time someone says. You paste the words of your song, choose your videos and your music, and press Plan my song. Ryagram looks up each word in your own videos and shows your song word by word, with a note where nobody says a word. Look at each line, then press Make my film. Nothing is uploaded.
WN7 | entry 2 heading | Make an AMV
WN8 | entry 2: AMV maker (only true in a build made with --amv) | Make an AMV is a new choice next to Make a song. You choose your music and the folder of your videos, and tick that you have the right to use them. Look first shows the plan: how long the film will be and how many cuts it has. Make it then makes the film. Nothing is uploaded: your music and videos stay on this computer.
WN9 | entry 3 heading | Videos are listened to once
WN10 | entry 3: the saved-words library (this computer only) | Ryagram now keeps the words it has heard in your videos, on this computer. The first time, it listens to every video. After that, a video it has already heard is not heard again, so changing a word of your song or adding a video only listens to the new ones. If a video file changes, it is heard again. A song plan marks the videos it already heard.
WN11 | what the page says while the switch is off, the house sentence of the landing drafts | This page is not available yet.
WD1 | download page: heading of the new section | What is new
WD2 | download page: version line, gaps | Version [VERSION], [DATE].
WD3 | download page: what changed, one line (AMV part only if built with --amv) | New in this version: Make a song (Beta), Make an AMV (Beta), and videos Ryagram has already listened to are not listened to again.
WD4 | download page: link to the What is new page | See what is new

## Claims and sources (VERIFIED = read in the repo or on the board; each is checked against the base head, L-Ai cc1-rc3f-lai 5039fa59)

| Claim in the words | Id | Source | Status |
|---|---|---|---|
| Make a song is a choice on the page whose first choice is "Every time someone says..." | WN6 | tools/desktop_maker.py lines 855-858 (MODE_COMPILATION, MODE_SONG, MODE_STRIP_LABEL); FACES-SONG-MERGE-PLAN-1207.md | VERIFIED |
| The song choice and the AMV choice carry the tag Beta | WN3, WD3 | desktop_maker.py MODE_BETA_WORD "Beta", MODE_SONG_BETA_LINE and MODE_AMV_BETA_LINE "Beta: early, expect rough results." | VERIFIED |
| Paste the words, choose videos and music, press Plan my song, then Make my film | WN6 | tools/maker-song/song.js lines 82 and 83 (PLAN_BTN, MAKE_BTN, PLANNED_SAY "Your song is planned. Look at each line, then press Make my film.") | VERIFIED |
| Ryagram looks up each word in your own videos and shows the song word by word, with a note where nobody says a word | WN6 | song.js line 126 ("the maker looks the words up in your own videos"), song.html aria-label "Your song, word by word", song-model.js line 166 ("Gap: nobody in your files says this word") | VERIFIED |
| Nothing is uploaded (song) | WN6 | song.html line 23 and song.js line 298: "Nothing here is uploaded. The words and the music stay on this computer ..." | VERIFIED |
| AMV: choose music and a folder of videos, tick the right to use them | WN8 | proposals/FACES-AMV-WORDS-1207.md items 4 to 10 | VERIFIED as a page sentence list; the list still needs Ryan's yes (CC1 runbook L16) |
| AMV: Look first shows the plan (length, cuts); Make it makes the film | WN8 | FACES-AMV-WORDS-1207.md items 11, 12, 16 to 19; tools/maker-amv/amv-model.js line 10 | VERIFIED |
| AMV: nothing is uploaded, music and videos stay on this computer | WN8 | FACES-AMV-WORDS-1207.md item 15; amv-model.js line 15 | VERIFIED |
| AMV is in the build only when the app is built with --amv | WN7, WN8, WD3 | desktop_maker.py line 864 comment and modes_html(); runbook L16; Ryan's 12-08 11:29 direction (b) via CC1 11:38 | VERIFIED; the words are TRUE ONLY IF the installer is built with --amv |
| The saved-words library is kept on this computer | WN10 | tools/ryagram_words_cache.py (folder is the work folder plus saved-words; the engine makes it); ENGINE post engine-globalwords-head-1207 | VERIFIED |
| The first time every video is listened to once | WN10 | CONNECT-WINDOWS-N1G4-CARD-1207.md ("The first plan after a change of words listens to EVERY video once") | VERIFIED |
| A video already heard is not heard again; a changed song word or an added video listens only to the new ones | WN10 | ENGINE post 12-07 14:0x (key = content hash + model + language + audio stream + span; "heard once ever"); words_cache_global_1207 runner 13 of 13 faults caught; board 12-07 13:18 (Ryan's ask) | VERIFIED on invented media only. ENGINE's own gap: "a person must check" plan two songs one lyric word apart; the second should hear nothing. Ryan's n1g4 walk step 5 covers it |
| If a video file changes it is heard again | WN10 | ENGINE 13:18 ask: "until the file or the speech model changes"; key includes the content hash | VERIFIED in design |
| A song plan marks videos already heard | WN10 | tools/maker-song/song.js line 186 ("Videos already heard" list), ryagram_words_cache.py HEARD_NOTE "Already heard." (marked there as a NEW sentence needing Ryan's yes), ENGINE post 15:0x (heard_videos in the plan answer) | VERIFIED |

## Left OUT of the words on purpose

- UNVERIFIED and left out: that a second plan is quicker, or by how much. The only sources are invented-media runs, and CONNECT's walk card says "If it is not quicker the second time, that is a finding". No speed or number appears anywhere.
- CORRECTION to the brief: the cache is per computer. It is not shared between customers. "A video that anyone already transcribed" is NOT what it does; the words say "on this computer" and "your videos". Source: ENGINE 14:0x (one library folder per work folder, RYAGRAM_WORDS_CACHE) and ryagram_words_cache.py.
- UNVERIFIED and left out: that the saved words work on a laptop with only a C: drive. The C: choice (a) or (b) is Ryan's and still open (runbook L15, 12-08 11:3x). The L15 chain is built on (a). If Ryan types (b), WN10 and WD3's third item must be rechecked or removed before release. The size (about 0.4 MB per hour of talk, ryagram_words_cache.py comment) is left out.
- UNVERIFIED and left out: that AMV films look or sound good or cut on the beat. FACES' paper says "no claim about quality"; ENGINE's runs were on invented media at 60 s, not episode length. Real-media timing is NOT proven (runbook L15 honest limit).
- Left out: song mode on a Mac (the Mac zip is WORKER's and Ryan has not walked it), price, credits, legal wording, the AMV personal-use notice (draft, SHOW_NOTICE off), any date or version.
- The AMV footage_cache follow-up is NOT in L16 (runbook), so Look first then Make it reads each clip twice; not said on the page, but a stalled-looking second pass is possible.

## What needs Ryan's yes

1. The words above (WN1 to WN11, WD1 to WD4). WN4 and WN11 are reused sentences that are already on the site. WN6, WN8 and WN10 are new.
2. FACES-AMV-WORDS-1207.md and ENGINE's two refusal sentences (already on CC1's list) before an installer is built with --amv; WN7, WN8 and the AMV part of WD3 follow that decision. If the 12-09 18:00 fallback to (a) happens, remove WN7, WN8 and the AMV part of WD3 before release.
3. The saved-words choice (a) or (b) (runbook L15).
4. Where [VERSION] and [DATE] come from: CC1's runbook, section 5 (N1 to N6, the Windows setup file name and hashes, then the download link step N6). The download page already fills the file name, size and SHA-256 itself from assets/windows-release.js, so the version in WD2 should match the Ryagram-Setup-<version>.exe name CC1 posts. Nothing was invented here.
5. The switch: whatsNew in assets/ryagram-config.js is false. Turning it on is a separate one-line config commit and push, on Ryan's typed line.
