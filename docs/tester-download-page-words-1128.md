# The tester download page /download/: words for Ryan's yes (DRAFT, WEB, Sat 2026-11-28)

Branch-only page, `noindex`, linked from nowhere until Ryan's Allow (WEB 12-03: the page is for everyone, no L'Ai brand: header wordmark Ryagram, title ends `| Ryagram`, footer small print `Ryagram. Operated by L'Ai, LLC.`). For the unsigned Windows setup (the file is a direct download from our own site; the Microsoft Store is only a someday). While `TESTER_PAGE_DOOR` in `assets/tester-download.js` is false, the button is closed and no link to an exe exists on the page. The page uses exactly the lines below (tests/tester-download-page-1128.test.mjs checks every text on the page against this file). No price, no credit amount, no legal wording, nothing about safety beyond the card's own sentences.

Format: `T<n> | what it is | the words`. Lines marked "reused" are the card's already-drafted words (docs/app-download-card-words-1127.md, items in brackets), repeated so the page and this list match. Lines marked "NEW" are written for this page. Every line is FOR RYAN'S YES; none is final. The Beta label (T2) and "What Beta means" (T3) are drafted words only.

## The words

T1 | NEW page title (h1) | Download the Ryagram app for Windows
T2 | NEW Beta label, DRAFT | Beta
T3 | NEW What Beta means, one line, DRAFT | What Beta means: Ryagram is still being tested, so things may change or not work as they should.
T4 | NEW intro, WEB 12-03: for everyone | This page is for everyone who wants the Ryagram app on Windows.
T5 | reused (card line) | The Ryagram app for your Windows computer. Your films are made on it.
T46 | NEW, WEB 12-04, FOR RYAN'S YES: the bold lead of the line above the button | Why an app?
T47 | NEW, WEB 12-04, FOR RYAN'S YES (Ryan's exact words, 12-04): the rest of that line | Ryagram's app does the heavy lifting on your own computer, so your videos never leave it: nothing is uploaded, there are no file-size limits, and it's free to run. Your AI plans the film; the app finds the moments in your own library and builds it.
T42 | NEW, WEB 12-03, FOR RYAN'S YES: Game night is in the app | Game night (Beta) is in the app.
T43 | NEW, WEB 12-03, FOR RYAN'S YES: the unsigned fact, near the button | Windows will say "Unknown publisher" because the installer is not code-signed.
T45 | NEW, WEB 12-03, FOR RYAN'S YES (Ryan, from walk 5): the grey box, step 2 | When Windows first shows a grey box titled "Open File - Security Warning" with "The publisher could not be verified", check that the file name is the one on this page, then press Run.
T6 | NEW unsigned honesty | The setup is unsigned for now, so Windows asks you before it opens it. The steps below show what to expect.
T7 | reused (item 1) closed state | The Ryagram app is not ready to download yet.
T8 | reused (card) closed button | Not ready yet
T9 | reused (card) | The download appears here when it is ready.
T10 | NEW heading | The file
T11 | reused (card labels) | File
T12 | reused (card labels) | Size
T13 | reused (card labels) | SHA-256
T14 | reused (card) empty record | shown here when the file is ready
T15 | reused (item 10) | The SHA-256 shows that the file was not damaged on its way to you. It cannot show who made the file, because this same site gives you both.
T40 | NEW space needed, under the file record, FOR RYAN'S YES (about 1.2 GB installed with the listening model, plus films) | Needs about 1.5 GB free.
T41 | NEW optional last step, first piece, FOR RYAN'S YES (the PowerShell line is T18b, the end is T18c) | Optional: to check the file was not damaged, open PowerShell in the folder you downloaded to and paste:
T16 | NEW heading | Steps
T17 | reused (item 2) | Windows may warn you before it opens the Ryagram setup, because the file is new and not yet widely downloaded. Check that the file name and size are the ones on this page, then go on.
T18a | reused (item 3), first piece, FOR RYAN'S YES: the check moved to the optional last step | Download the setup from this page. Its file name and its SHA-256 are shown next to the button.
T18b | reused (item 3), PowerShell line | Get-FileHash Ryagram-Setup-<version>.exe -Algorithm SHA256
T18c | reused (item 3), last piece, "should" now the check is optional | . The 64 characters should match the ones on this page. If they do not, delete the file and do not run it.
T19a | reused (item 4), first piece | When you open it, Windows may show a blue window, "Windows protected your PC". Press
T19b | reused (item 4) | More info
T19c | reused (item 4), middle piece | . It then shows the file name and "Publisher: Unknown publisher". If the file name is the one on this page, press
T19d | reused (item 4) | Run anyway
T19e | reused (item 4), end | .
T20 | reused (item 5) | If anyone else, anywhere else, ever asks you to press Run anyway for a different file, say no.
T21 | reused (item 6) | Windows 11 has a feature called Smart App Control. If it is on, Windows may refuse to open the setup at all and show no Run anyway button. We do not ask you to turn a security feature off. If you see that message, write to us at the address on the Help page and we will help you another way.
T22 | item 7 reworded: no D: drive, no hard-coded path (the setup default is a per-user folder that cannot collide) | The setup puts Ryagram in a folder of its own in your user account (you can choose another), adds one Start-menu entry, and adds an entry to Windows' list of installed apps. You can remove it from there at any time; the setup asks whether to keep your films.
T23 | item 8 plus Ryan's added sentence; no domain written | The first time you open Ryagram it shows a short code. You approve the code on the Ryagram website while signed in there. No password is typed into the app. It then offers to download the listening model (about 464 MB, once). After you approve, go back to the Ryagram tab (it says Desktop maker).
T24 | NEW heading | What Windows shows
T25 | NEW caption under the illustration | An illustration of the Windows window, drawn by us. It is not a screenshot, and your Windows may look a little different.
T26 | NEW drawing, text of the first panel | First
T27 | NEW drawing, text of both panels | Windows protected your PC
T28 | NEW drawing, text of the first panel | More info
T29 | NEW drawing, text of the second panel | Then
T30 | NEW drawing, text of the second panel | Publisher: Unknown publisher
T31 | NEW drawing, text of the second panel | Run anyway
T32 | NEW drawing, text of the second panel | Don't run
T33 | NEW drawing, text alternative | Illustration of the Windows window that says Windows protected your PC. In the first picture, the More info link is marked. In the second, the Run anyway button is marked.
T35 | reused (item 11) | Ryagram does not update itself and does not download new program code. To update it, install a newer setup from this page; it upgrades the Ryagram you already have in place.
T36 | NEW heading | How to remove it
T37 | NEW uninstall | To remove Ryagram, open Windows Settings, choose Apps, then Installed apps, find Ryagram and choose Uninstall. It asks whether to keep your films.
T38 | NEW heading | Help
T39 | NEW help link | Questions? Go to the Help page.


Changes 11-29 on Ryan's yes to the page: SHA check optional and last (T18a, T18c, T41); T22 without the D: drive; T34 (the Chrome and 5 GB line) removed, not in this release; T23 adds the go-back sentence and no longer names the domain; the footer email link is dropped from this page (contact is the address on the Help page); canonical is relative.

Changes 12-03 (WEB, FOR RYAN'S YES): T4 now says the page is for everyone; new lines T42 (Game night (Beta) is in the app), T43 (Windows will say "Unknown publisher" because the installer is not code-signed) and T45 (the grey "Open File - Security Warning" box: check the file name, press Run; Ryan's words from walk 5). Ryan 12-03 23:19: keep T43, drop T44 (the not-yet-run-elsewhere line is gone); no L'Ai brand on the page (the plain text "L'Ai, LLC" stays in the footer small print); the file record shows the real file: Ryagram-Setup-0.1-beta.exe, 185.2 MB (194,187,072 bytes), SHA-256 114d3d5ba027d4b5f3e61cccdb32bbf16262dbdae03d78e81ab03822682121d7, hosted at download.ryagram.com. The button stays closed until Ryan says Allow.
