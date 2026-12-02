# Beta feedback control: every public word (FOR RYAN'S YES, WEB 11-29)

The control is "Tell us what broke / rate this result", under each Compilations build, behind the switch `betaFeedback` (OFF). The page uses exactly these words, and tests/beta-feedback-1129.test.mjs checks the page against this list. `{n}` is a number the page fills in. No legal wording, no promise of credits, no dates.

## On the control

| # | key | the words |
|---|---|---|
| 1 | tag | Beta |
| 2 | meansTitle | What Beta means |
| 3 | means | Beta means it works but is not finished. It can be wrong or break. Please tell us when it does. |
| 4 | heading | Tell us what broke / rate this result |
| 5 | choicesLabel | How did it go? |
| 6 | worked | It worked |
| 7 | wrong_result | The result is wrong |
| 8 | broke | It broke |
| 9 | too_slow | It was too slow |
| 10 | noteLabel | Say what happened (optional) |
| 11 | noteHelp | Your own words only: no file names, folders, links, email addresses or other personal details. We read what you send. |
| 12 | counter | {n} of 300 |
| 13 | send | Send |
| 14 | sending | Sending… |
| 15 | thanks | Sent. Thank you. |
| 16 | left | {n} left today. |
| 17 | failed | Couldn’t send that. Try again in a minute. |

## When it is refused (BUILDER's fixed sentences, word for word; nothing is saved)

| # | key | the words |
|---|---|---|
| 18 | part | That part of Ryagram is not taking feedback. |
| 19 | choice | Pick one: it worked, the result is wrong, it broke, or it was too slow. |
| 20 | subject | That is not something feedback can be about. |
| 21 | build | That build is not one of yours. |
| 22 | project | That project is not one of yours. |
| 23 | room | That is not a game room code. |
| 24 | long | The note is at most 300 characters. |
| 25 | place | Leave out file names, folders and links: say what happened in your own words. |
| 26 | email | Leave out email addresses: we already know which account sent this. |
| 27 | daily | You have sent 30 notes today. Thank you: try again tomorrow. |
| 28 | worker | A worker account is not a person. |

Source of 18 to 28: proposals/BUILDER-BETA-FEEDBACK-1129.md, "Every refusal, in words". The word "Beta" and the one-line meaning (1 to 3) come from WEB-RELEASE-ROWS-1127, BETA UX items 1 and 2.
