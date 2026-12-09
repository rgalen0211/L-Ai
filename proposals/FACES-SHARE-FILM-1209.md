# FACES-SHARE-FILM-1209: a Share button on every finished film (plan paper, phase 1)

Branch faces-share-film-1209 (from b1e36bc1, the RC2 train tip). Ryan's ask relayed 12-09 12:17. Paper only in this commit; the build is the next commit(s).
Nothing here was run in a browser: no share sheet, no platform page, no clipboard call was opened or made. "Not proven" is listed at the end.

## POST-READY SUMMARY (first 20 lines)
1. ONE shared component: tools/maker-share/share-model.js (pure, node-tested), share.js (the dialog and the button), share.css (every rule under .share-*). The maker serves them from its own folder, like /maker.css.
2. The finished film is shown in FIVE places, all inside the ONE merged page (desktop_maker.py "/"): AMV film box (amv.js drawFilm), song board film (song.js showFilm), the compilation request's film card (filmBox in the page script), the first-run results block (drawResults), and My films (view-films). The standalone live editor shows only a text line ("Your film is ready", live.js:1261) and is BYTE-PINNED (tools/maker-live/PIN): NOT touched.
3. How a page gets the film: always from this computer's own server, only the last film or the request's film, only from inside the films folder. AMV: GET /api/amv/film with the token in a header, into a blob (FILM_PLAY_MAX 700 MB, over it the server says 404). Song: /api/song/film. Compilation card: /api/film-play?project= (query token, Range). My films/first run: /film.
4. Share dialog = a native <dialog> opened with showModal (Esc closes, focus is trapped and returned by the browser). Buttons: Share this video (navigator.share with the film as a File, only if canShare says yes and the film is at or under 200 MB, else Open the folder), seven platform buttons, a caption box with Copy, and the line "You're posting this yourself. Only share what you have the rights to." (LEGAL: counsel list).
5. CSP is fine: script-src 'self' (no inline), connect-src 'self' (the film fetch is same-origin), no navigate-to rule exists, a link with target=_blank rel="noopener noreferrer" to https is not blocked, Referrer-Policy is no-referrer already. Clipboard and share need a secure context: 127.0.0.1 counts as one (NOT proven here: no browser was opened).
6. Platform links: X, WhatsApp and Email take the caption in the URL. YouTube, TikTok, Instagram, Facebook do NOT: they open their page and the caption is on the clipboard.
7. Privacy: nothing leaves the computer except what the person themselves sends to the platform tab they click, or the film through the share sheet they confirm. No tracking, no upload, no extra request by the page.
8. Caption = a title from the film's own name (stamp stripped, never a path) plus one generic line. Never a path, never a folder name, never file contents.
9. Plan: pages in 1 step: the five film places above (AMV and My films first). Every one loads the same share.js/share.css (4 new tags on the page). Not touched: live editor (pinned), Karaoke/Edit/Voice Match pages (they show no finished film).
10. Honest verdict: buildable today and small. The part that cannot be proven without a real browser: the share sheet, the clipboard, the platform pages, and the look of the dialog.

## 1. Where a finished film is shown (read in the L-Ai tree at b1e36bc1)
| # | Place | Code | How it gets the film | Share mounts |
|---|-------|------|----------------------|--------------|
| 1 | AMV film box ("Your film") | tools/maker-amv/amv.js drawFilm; host.film() | fetch /api/amv/film, header X-Maker-Token, blob URL; server refuses over FILM_PLAY_MAX 700 MB | yes (first) |
| 2 | Song board film | tools/maker-song/song.js showFilm; host.film() | fetch /api/song/film, header token, blob | yes |
| 3 | Compilation request film card ("Your finished film", Open the folder, Ready player) | desktop_maker.py JS (filmBox, filmPlayer) | /api/film-play?project=<id>&t=<token> (Range, only inside the films folder) | yes |
| 4 | First-run results ("Your film", Open folder) | desktop_maker.py JS drawResults | j.film_url (the /film door, query token) | yes |
| 5 | My films (view-films): the play card (?film=) and the private-link card | desktop_maker.py page + JS (drawLinks, filmPlayer) | /film and /api/film-play | yes: a new "Share" row under the card, shown when a last film exists |
| 6 | Edit page / live editor | tools/maker-live/live.js 1261 (text: "Your film is ready. File: name") | none (no player) | NO: byte-pinned by tools/maker-live/PIN and generated from the site editor; a later step could pass a Share through the host contract (docs/maker-live-host-contract.md) |
| 7 | Karaoke, Sing, Voice Match, Edit (maker-edit) | no finished film is shown | - | no |
There is no film LIST in My films today: it shows the last film (STATE["last_film"]) and, when signed in, the private-link card. "Every time" has no page of its own in this tree. The website's own "Share your film" (assets/film-share.js, docs/share-your-film-words-1202.md) is for public DATA films and is a different thing: names must not clash (this one says "Share" too; ids and classes here are share-*).

## 2. What the server sends and what the page may do
- Pages: CSP = default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src 'self' (+ blob: when --song or --amv); base-uri 'none'; form-action 'none'; frame-ancestors 'none'. Assets: AMV_CSP is the same shape. Headers also: no-store, nosniff, Referrer-Policy no-referrer. No Permissions-Policy header, so the clipboard and share are default-allowed for the top page.
- Allowed: a plain link with target=_blank rel="noopener noreferrer" to an https page (CSP has no navigate-to; form-action 'none' only blocks forms). mailto: is a link too (no target: a new tab for mailto leaves an empty tab in some browsers).
- navigator.clipboard.writeText and navigator.share need a SECURE context and a user gesture. A page at http://127.0.0.1:<port> is a potentially trustworthy origin, so both are expected to be available. NOT proven here.
- Fetching the film for the share sheet is a same-origin fetch (connect-src 'self'): fine. fetch() of a blob: address is NOT allowed (connect-src has no blob:), so the share code asks the same door again (header token) instead of reading the blob URL.
- No inline script or style anywhere (tests pin this): share.js is a file, share.css is a file, the dialog is built with createElement and textContent (no innerHTML).

## 3. Serving the new files
- desktop_maker.py serves /maker.js and /maker.css itself; the song/AMV assets come from their modules with host_ok() (403 for a wrong Host) and a fixed ASSETS table. The same pattern: a small ASSETS table in desktop_maker.py for /share.js, /share-model.js, /share.css read ONLY from tools/maker-share/ (names fixed in the table, never from the request path), host_ok() checked, the page's own CSP.
- page_html() adds one link tag and two script tags (before the boards' scripts, before /maker.js) ALWAYS, since the compilation card and My films exist without any switch.
- Bundle: tools/make_app_bundle.py RUNTIME_PAGE_DIRS gets "maker-share" (always shipped, no switch). tools/check-app-bundle.py pins that set (line 144) and the per-switch folder sets (632-633): re-aimed.
- House tokens: share.css uses var(--ink,...) etc with the same fallbacks the AMV board uses (so it also looks right if the page's :root is missing); a test compares each fallback to the :root in desktop_maker.py.

## 4. The caption (from the film's OWN words only)
- Title: the film's file name without ".mp4", the date/time stamp stripped (amv-20261209-101530-ab12 becomes "My AMV"; song-... becomes "My song film"; a request film keeps its name with - and _ made into spaces), 100 characters at most; anything with a path separator, a drive letter (X:), a leading dot or a control character is dropped and the title falls back to "My film". The request words/phrase on a compilation card may be used as the title only when the card already shows them (x.phrase), cut to 100.
- Description: one fixed generic line: "Made on my own computer with Ryagram." Nothing from inside the file, nothing from folder names, no path, no person's name, no URL (the film is not at any URL).
- Format: title, blank line, description. The person edits it in a textarea before copying. X gets it cut to 240 characters.

## 5. The platform buttons (public pages only; nothing personal in any URL)
| Platform | Opens (new tab, noopener noreferrer) | Caption in the URL? | Caption on the clipboard? |
|----------|--------------------------------------|---------------------|---------------------------|
| YouTube | https://www.youtube.com/upload | no | yes |
| TikTok | https://www.tiktok.com/upload | no | yes |
| Instagram | https://www.instagram.com/ | no | yes |
| Facebook | https://www.facebook.com/ (the sharer.php?u= page is for web addresses, not files) | no | yes |
| X | https://twitter.com/intent/tweet?text=<encodeURIComponent(caption cut to 240)> | yes | yes |
| WhatsApp | https://wa.me/?text=<encodeURIComponent(caption)> | yes | yes |
| Email | mailto:?subject=<encoded title>&body=<encoded caption> (no new tab) | yes | yes |
The platform pages decide their own sign-in and layout; a platform can change or block these addresses at any time (not proven: no page was opened). The person adds the video file themselves on every one of them (the Share this video button or the folder); no platform takes a file through a link.

## 6. The dialog (shape)
- A Share button (class share-btn, 44 px, house pill) sits beside Open the folder. It opens ONE <dialog> (appended to the body once) with showModal(); Esc and a Close button close it; focus goes to the first button and back to the Share button on close.
- Inside: heading; "Share this video" (hidden if navigator.share or canShare is missing, then "Open the folder" is the plain fallback); the seven platform buttons; the caption textarea with Copy caption; a status line (role=status); the LEGAL line.
- Press handling follows the house rule: acts only on isTrusted clicks.
- Nothing happens until a press. The film is read into memory only when Share this video is pressed, and only if Content-Length is at or under SHARE_FILE_MAX (200 MB); above it, a plain sentence and Open the folder.

## 7. LEGAL (counsel list)
The line "You're posting this yourself. Only share what you have the rights to." is GAMES' wording and is LEGAL: it belongs on the counsel list with the AMV personal-use notice (NOTICE_DRAFT in amv-model.js, still off). A code comment marks it LEGAL in share-model.js, and this paper lists it. No other legal wording is added; no claim about reach, no promise about what a platform will accept.

## 8. New visible words (LIST FOR THE OWNER; nothing final)
1. Share (the button)
2. Share your film (the dialog heading)
3. Share this video
4. Open the folder (already used elsewhere; the fallback)
5. Post it yourself on:
6. YouTube / TikTok / Instagram / Facebook / X / WhatsApp / Email (names)
7. Caption (label)
8. Copy caption
9. Copied
10. "Your caption is copied. Add the video on the page that opened."
11. "Your browser cannot share the file from here. Use Open the folder and add it yourself."
12. "This film is too big to share from here (over 200 MB). Use Open the folder."
13. "The film could not be read. It is still in your films folder."
14. Close
15. You're posting this yourself. Only share what you have the rights to.  (LEGAL, GAMES' words)
16. Made on my own computer with Ryagram.  (the caption's own line, editable)
17. My film / My AMV / My song film (caption title fallbacks)
The privacy line shown (one sentence, optional, owner's call): "Ryagram sends nothing. You post it yourself."

## 9. Pins and tests this touches (expected; the final list is in the build report)
- Always-loaded tags on the page: tests/test_app_amv.py (scripts tag list, line 145), tests/test_app_merged_page.py (tag list, line 131), and the mutants that copy them: tools/app_amv_mutants.py, tools/app_merged_page_mutants.py. Possibly test_app_look/test_app_song_flow/test_app_compilation_report if they list the page's tags or count its links.
- Bundle: tools/check-app-bundle.py lines 144, 632-633 (+ its mutants).
- NOT touched: tools/maker-live/PIN and the pinned live files (no change); no CSS/JS of other maker pages changes except amv.js and song.js (one call each); desktop_maker.py JS changes (compilation card, results, My films).
- New: tests/test_app_share.py, tools/app_share_mutants.py, tests/maker-share-model node test is run inside test_app_share.py.
- Words: tools/check-maker-customer-words.py reads maker pages for words; new words may need adding there.

## 10. Plan and verdict
Step 1 (one commit): maker-share folder, the route table, the page tags, the bundle entry, the AMV box and My films mount, tests and mutants. Step 2 (same day if small): song board, compilation card, first-run results. Later (NOT built): the live editor through its host contract; real one-click posting (needs YouTube/TikTok/Meta app approval).
Verdict: buildable today. 1 step for the pages that share the merged page (all five places load the same files). Real one-click posting is later.

## 11. NOT proven (no browser, share sheet, clipboard or platform page was opened)
- navigator.share({files}) on Windows Edge/Chrome with an mp4 File; Firefox desktop likely has none (then the fallback shows).
- navigator.clipboard.writeText from the 127.0.0.1 page; the focus and Esc behaviour of the dialog; the look at phone width.
- That each platform address still opens the page we name (and that X/WhatsApp keep the text parameter).
- Memory cost of a 200 MB blob on a small computer (Ryan's DECIDE 12-09: the guard is 200 MB).
- Open questions for Ryan/CC1: size guard value; whether Email should open a new tab; whether to show the privacy sentence; whether the website's "Share your film" words should be reused so the two products say the same.

## 12. BUILD RESULT (phase 2; supersedes sections 6 and 8 where they differ)
- Words: GAMES' proposals/GAMES-SHARE-DIALOG-WORDS-1209.md, letter for letter, as WORDS in tools/maker-share/share-model.js and pinned in tests/test_app_share.py (S1). Extra words of ours (owner to confirm): "Getting the film ready...", "This film is too big to share from here (over 200 MB). Use Open the folder.", "The film could not be read. It is still in your films folder.", "Opened the folder.", "Caption copied. Email is open." (Email opens no tab), the caption fallbacks My film / My AMV / My song film.
- LEGAL: counsel list: "You're posting this yourself. Only share what you have the rights to." (GAMES' words), under the buttons on every box, marked LEGAL (counsel list) in share-model.js and tested.
- Differences from section 6: the first button is ONE button: Share this video (share sheet, enabled when the film is read; the sheet needs a fresh press) or, when the browser has no file share or the film is over 200 MB, the same place reads Open the folder with GAMES' hint. The caption is the film's title only (no description exists on any page; a page may pass one). "Add Made with Ryagram" is an UNTICKED box (off by default) that adds a last line. Instagram and TikTok add GAMES' phone-app line after a press.
- Pages covered (5): AMV film box (amv.js), song board film (song.js), compilation request film card, first-run results (both in desktop_maker.py page script), My films (new Share card, route GET /api/share-film = name and size only). NOT covered: live editor/Edit page (byte-pinned, text line only), Karaoke/Voice Match (no finished film shown).
- Pins re-aimed (2): tests/test_app_amv.py script-tag list, tests/test_app_merged_page.py script-tag list. tools/make_app_bundle.py got ALWAYS_PAGE_DIRS (maker-share, only if the app repo has it); RUNTIME_PAGE_DIRS and tools/check-app-bundle.py untouched. tools/maker-live/PIN untouched.
- Tests: tests/test_app_share.py 69 ok; tools/app_share_mutants.py 42 faults, all caught (38 in the first run, the 4 weak ones re-aimed and re-run: 5 caught of 5).

## 13. RENDERER fixes (12-09, one commit after 4941b7fd)
- Cuts by code point (title 100, X 240); lone surrogates repaired before encodeURIComponent; if an address still cannot be built the press copies the caption and says so ("The caption could not be put in the address. Paste it on the page that opens." - our own word, owner to confirm).
- A zero-byte film is not offered to the share sheet ("could not be read"). The mail body uses CRLF (%0D%0A). One table of https hosts (HOSTS) builds every platform address.
- A copy with no maker-share folder answers the house 404. The bundle builder REFUSES an app that serves the Share box when tools/maker-share lacks share-model.js, share.js or share.css, and checks the built folder (tools/check-app-bundle.py: 3 new checks incl. a must-fail).
- GAMES word: "This film is too big to share from here (over 200 MB). Use Open the folder instead." (pinned).
