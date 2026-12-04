"""Walk 5 finding A2 (CONNECT 12-03): the app's list "What your AI asked for" is ONE compact row per request (what it is, where it stands in a word, its buttons), and everything else (the folders,
the quiet-stretch switch, the AI's note, the media checklist, what was found, the matches card) sits behind a small Details button that opens in place. Every control that was there still is, and works.
Page script run in node on the calibrate test's own fake page. Must-fails are in tests/app_a2_compact_rows_mutants.py.   py -B tests/test_app_a2_compact_rows.py"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   <- " + str(detail)[:400].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


import desktop_maker as D  # noqa: E402

js = D.maker_js()
test_src = (HERE / "test_app_calibrate.py").read_text(encoding="utf-8")
MOCK = test_src.split('MOCK = r"""')[1].split('"""')[0]
assert "addEventListener(k, f)" in MOCK
MOCK = MOCK.replace("addEventListener(k, f)", "setAttribute(k, v) { n.attrs[k] = v; }, addEventListener(k, f)")      # the real page has setAttribute; the shared fake page has not


def grab(src, marker):
    s0 = src.find(marker)
    depth, i = 0, s0
    while s0 >= 0 and i < len(src):
        depth += (src[i] == "{") - (src[i] == "}")
        i += 1
        if depth == 0 and i > s0 + 30:
            break
    return src[s0:i] if s0 >= 0 else ""


pv_src, cv_src, fp_src, fl_src = grab(js, "function progressView() {"), grab(js, "function calibrateView(x) {"), grab(js, "function filmPlayer(pid) {"), grab(js, "function filmLabel(run) {")
rb_src, dr_src = grab(js, "function runBlock(x) {"), grab(js, "function drawRequests(r) {")
i0 = js.find("let reqSig = '';")
list_src = js[i0:js.find(dr_src) + len(dr_src)] if dr_src and i0 >= 0 else ""      # the list's own state (what is drawn, which Details are open) and the function that draws it
check("A0 the page script has the list, the request block and the pieces the block builds with", all((pv_src, cv_src, fp_src, fl_src, rb_src, dr_src, list_src)), [len(x) for x in (pv_src, cv_src, fp_src, fl_src, rb_src, dr_src, list_src)])
check("A0 the page writes no markup for it (no innerHTML) and sets no inline style", ".innerHTML" not in list_src + rb_src and "style:" not in list_src + rb_src and ".style" not in list_src + rb_src and "insertAdjacentHTML" not in list_src + rb_src, None)

PAGE = D.CSS
check("A0 the style sheet has .req-row (one flex line), .req-details[hidden] (shut), and the matches card hidden unless the block is open",
      ".req-row{display:flex;flex-wrap:wrap" in PAGE and ".req-details[hidden]{display:none}" in PAGE and ".runreq:not(.open) .calibrate-card{display:none}" in PAGE and ".req-sum{" in PAGE and "text-overflow:ellipsis" in PAGE, None)

JS = MOCK + r"""
%s
%s
%s
%s
%s
%s
const pend = []; global.setTimeout = (fn, ms) => { pend.push(fn); return 1; }; global.clearTimeout = () => {};
const REG = {}; const $ = id => REG[id] || (REG[id] = mkEl('div', { id }));
const FB = { hide() {}, ensureLoaded() {} }; function refreshRequests() {} function drawLocal(r) {}      // A6's local block is drawn by its own test (tests/test_app_local_requests.py); the list draws it from drawRequests
%s
const rowOf = n => find(n, x => x.attrs && x.attrs.class === 'req-row')[0];
const detOf = n => find(n, x => x.attrs && x.attrs.class === 'req-details')[0];
const btn = (n, label) => find(n, x => x.tag === 'button' && words(x).trim() === label)[0];
const flat = n => words(n).replace(/\s+/g, ' ');
(async () => {
  const out = {};
  // ---- 1. a request that has no folders: one line and a Details button; the note and the checklist are behind it
  const R1 = { on: true, requests: [{ mode: 'compilation', search: 'every', phrase: 'purple banana', title: 'Moon film', note: 'For Friday.', project_id: null, checklist: [{ key: 'k1', what: 'Wide shot', folder: 'Apollo', count: 2, found: true, have: 1, done: false }] }] };
  drawRequests(R1);
  const li = REG['airq-list'].kids[0];
  const row = rowOf(li), det = detOf(li);
  out.rowText = flat(row); out.rowButtons = find(row, n => n.tag === 'button').map(b => words(b).trim());
  out.rowHasNote = flat(row).includes('For Friday.'); out.rowHasChecklist = flat(row).includes('Wide shot');
  out.detHiddenAtStart = det.hidden; out.detHasNote = flat(det).includes('For Friday.'); out.detHasChecklist = flat(det).includes('Wide shot') && find(det, n => n.tag === 'input').length === 1;
  out.sumTitle = find(row, n => n.attrs && n.attrs.class === 'req-sum')[0].attrs.title;
  const more = btn(li, 'Details');
  more.attrs.onclick();
  out.detHiddenAfterOpen = det.hidden; out.labelOpen = more.textContent; out.ariaOpen = more.attrs['aria-expanded'];
  more.attrs.onclick();
  out.detHiddenAfterClose = det.hidden; out.labelClosed = more.textContent;
  // ---- 2. the list drawn again (the page asks every minute; a ticked box changes it) keeps an open Details open, and the one that was closed closed
  const R2 = { on: true, requests: [{ ...R1.requests[0], project_id: null }, { mode: 'song', search: 'words', phrase: 'second one', note: 'Another note.', project_id: null }] };
  more.attrs.onclick();       // open the first
  drawRequests(R2);
  const l2 = REG['airq-list'].kids;
  out.reopenFirst = detOf(l2[0]).hidden; out.secondShut = detOf(l2[1]).hidden; out.twoRows = l2.length;
  find(l2[0], n => n.tag === 'button')[0].attrs.onclick();       // close it: a later redraw must not open it again
  drawRequests({ on: true, requests: [{ ...R2.requests[0], phrase: 'purple banana', note: 'For Friday!' }, R2.requests[1]] });
  out.closedStaysShut = detOf(REG['airq-list'].kids[0]).hidden;
  // ---- 3. a request with nothing behind Details has no Details button
  drawRequests({ on: true, requests: [{ mode: 'compilation', search: 'every', phrase: 'plain', project_id: null }] });
  out.noKidsNoButton = !btn(REG['airq-list'].kids[0], 'Details');
  // ---- 4. a request WITH folders: the list hands the request block its one line, its note and its memory of what is open
  RESP['/api/request-run'] = { run: { state: 'none' }, folders: [{ name: 'F', chosen: true }], hole: { available: false } }; RESP['/api/calibrate'] = { available: false };
  const R4 = { mode: 'compilation', search: 'words', phrase: 'ph four', title: 'T4', note: 'NOTE4', project_id: 'p-4', folders: ['F'] };
  drawRequests({ on: true, requests: [R4] }); await tick();
  let l4 = REG['airq-list'].kids[0];
  out.blkRow = flat(rowOf(l4)); out.blkNoteInRow = flat(rowOf(l4)).includes('NOTE4'); out.blkNoteInDet = flat(detOf(l4)).includes('NOTE4'); out.blkShut = detOf(l4).hidden;
  btn(l4, 'Details').attrs.onclick();
  drawRequests({ on: true, requests: [R4, { ...R4, project_id: 'p-5', phrase: 'other' }] }); await tick();
  l4 = REG['airq-list'].kids[0];
  out.blkStaysOpen = detOf(l4).hidden === false && !!btn(l4, 'Hide details') && find(l4, n => n.attrs && n.attrs.class === 'runreq open').length === 1; out.blkSecondShut = detOf(REG['airq-list'].kids[1]).hidden;
  console.log(JSON.stringify(out));
})();
""" % (pv_src, cv_src, fp_src, fl_src, rb_src, "", list_src)

JS_BLOCK = MOCK + r"""
%s
%s
%s
%s
%s
const pend = []; global.setTimeout = (fn, ms) => { pend.push(fn); return 1; }; global.clearTimeout = () => {};
const rowOf = n => find(n, x => x.attrs && x.attrs.class === 'req-row')[0];
const detOf = n => find(n, x => x.attrs && x.attrs.class === 'req-details')[0];
const btn = (n, label) => find(n, x => x.tag === 'button' && words(x).trim() === label)[0];
const flat = n => words(n).replace(/\s+/g, ' ');
const FOUND = { places: 7, videos: 3, words: 'Found 7 places across 3 videos.', shown: 'The short preview uses 6 of the 41 places.' };
async function make(run, folders, ui, hole) {
  CALLS.length = 0;
  RESP['/api/request-run'] = { run, folders, hole: hole || { available: false } };
  RESP['/api/request-plan'] = { started: true }; RESP['/api/request-build'] = { started: true }; RESP['/api/request-cancel'] = {};
  RESP['/api/request-folder'] = { chosen: true, message: 'MSG' }; RESP['/api/request-open-folder'] = { opened: true }; RESP['/api/calibrate'] = { available: false };
  const box = runBlock({ project_id: 'p-1', phrase: 'purple banana', ui });
  await tick(); await tick();
  return box;
}
(async () => {
  const out = {};
  const CH = [{ name: 'Holiday Clips', chosen: true }, { name: 'Birthday Tapes', chosen: true }], NOT = [{ name: 'Holiday Clips', chosen: false }, { name: 'Birthday Tapes', chosen: true }];
  // ---- 4. one row: the phrase, the state word and the buttons; the folders and the rest behind Details
  let open = false; const kept = [];
  const box = await make({ project_id: 'p-1', state: 'drafted', found: FOUND, words: 'WORDS-OF-RUN', next: 'NEXT' }, CH, { summary: 'A compilation of every time: PHRASE', extra: [mkEl('p', { class: 'note' }, 'EXTRA-NOTE')], open: () => open, remember: v => kept.push(v) }, { available: true, on: true, label: 'HOLELABEL', note: 'HOLENOTE' });
  const row = rowOf(box), det = detOf(box);
  out.kids = box.kids.length; out.cls = box.attrs.class;
  out.row = flat(row); out.rowButtons = find(row, n => n.tag === 'button').map(b => words(b).trim());
  out.detHidden = det.hidden; out.rowTitle = find(row, n => n.attrs && n.attrs.class === 'req-sum')[0].attrs.title;
  const D_ = flat(det);
  out.inDet = ['Choose where each folder is', 'Holiday Clips', 'chosen on this computer', 'HOLELABEL', 'HOLENOTE', 'EXTRA-NOTE', 'WORDS-OF-RUN', 'Found 7 places across 3 videos.'].map(t => D_.includes(t));
  out.inRow = ['Choose where each folder is', 'Holiday Clips', 'HOLELABEL', 'EXTRA-NOTE', 'WORDS-OF-RUN', 'Found 7 places', 'Birthday Tapes'].filter(t => out.row.includes(t));
  out.folderButtonsInDet = find(det, n => n.tag === 'button' && words(n).trim() === 'Choose again').length;
  out.checkboxInDet = find(det, n => n.tag === 'input' && n.attrs.type === 'checkbox').length;
  // ---- 5. Details opens in place, shows the folders, calls the list back, and closes again
  const mb = btn(box, 'Details');
  mb.attrs.onclick();
  out.openHidden = det.hidden; out.openCls = box.className; out.kept = kept.slice(); out.openLabel = mb.textContent;
  mb.attrs.onclick();
  out.shutHidden = det.hidden; out.shutCls = box.className; out.kept2 = kept.slice(); out.shutLabel = mb.textContent;
  // ---- 6. the block asked to start open starts open (the list's memory), the matches card rule class is on the box
  open = true;
  const boxO = await make({ project_id: 'p-1', state: 'none' }, CH, { summary: 'S', extra: [], open: () => open, remember() {} });
  out.startsOpen = detOf(boxO).hidden === false && boxO.attrs.class === 'runreq open' && !!btn(boxO, 'Hide details');
  // ---- 7. every old control still works from the row and from Details
  const b3 = await make({ project_id: 'p-1', state: 'none' }, NOT, { summary: 'S', extra: [], open: () => false, remember() {} });
  const pb = btn(b3, 'Plan'); pb.attrs.onclick(); await tick(); await tick(); await tick();
  out.planCall = CALLS.filter(c => c[0] === '/api/request-plan');
  out.planOrder = CALLS.map(c => c[0]).filter(u => !u.startsWith('/api/request-run'));          // Ryan 12-04: Plan asks for the folder that is not chosen yet, THEN plans
  CALLS.length = 0;
  const fb = btn(b3, 'Choose where it is'); fb.attrs.onclick({ currentTarget: fb }); await tick();
  out.folderCall = CALLS.filter(c => c[0] === '/api/request-folder');
  out.planOnRow = find(rowOf(b3), n => n === btn(b3, 'Plan')).length === 1 && find(rowOf(b3), n => n === btn(b3, 'Cancel')).length === 1 && find(rowOf(b3), n => n === btn(b3, 'Build')).length === 1;
  // Plan with every folder chosen asks for nothing; Plan with a chooser closed without a choice stops there, plans nothing and says which name is missing
  const b3a = await make({ project_id: 'p-1', state: 'none' }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  btn(b3a, 'Plan').attrs.onclick(); await tick(); await tick(); await tick(); out.planAllChosen = CALLS.map(c => c[0]).filter(u => !u.startsWith('/api/request-run'));
  const b3b = await make({ project_id: 'p-1', state: 'none' }, [{ name: 'Holiday Clips', chosen: false }, { name: 'Birthday Tapes', chosen: false }], { summary: 'S', extra: [], open: () => false, remember() {} });
  RESP['/api/request-folder'] = { chosen: false }; CALLS.length = 0;
  btn(b3b, 'Plan').attrs.onclick(); await tick(); await tick(); await tick(); await tick(); out.planCancelled = CALLS.map(c => c[0]).filter(u => !u.startsWith('/api/request-run')); out.planCancelledWords = flat(b3b);
  RESP['/api/request-folder'] = { chosen: true, message: 'MSG' }; CALLS.length = 0;
  btn(b3b, 'Plan').attrs.onclick(); await tick(); await tick(); await tick(); await tick(); await tick(); await tick(); out.planTwoNames = CALLS.filter(c => c[0] === '/api/request-folder').map(c => c[1].name).concat(CALLS.filter(c => c[0] === '/api/request-plan').length);
  const b4 = await make({ project_id: 'p-1', state: 'drafted' }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  btn(b4, 'Build').attrs.onclick(); await tick(); out.buildCall = CALLS.filter(c => c[0] === '/api/request-build');
  btn(b4, 'Cancel').attrs.onclick(); await tick(); out.cancelCall = CALLS.filter(c => c[0] === '/api/request-cancel');
  const hb = await make({ project_id: 'p-1', state: 'none' }, CH, { summary: 'S', extra: [], open: () => false, remember() {} }, { available: true, on: true, label: 'HL', note: '' });
  const hbox = find(hb, n => n.tag === 'input' && n.attrs.type === 'checkbox')[0];
  RESP['/api/request-hole-pass'] = { ok: true }; CALLS.length = 0;
  hbox.attrs.onchange({ isTrusted: false, currentTarget: hbox }); await tick(); out.holeSynthetic = CALLS.filter(c => c[0] === '/api/request-hole-pass').length;
  hbox.attrs.onchange({ isTrusted: true, currentTarget: { checked: false } }); await tick(); out.holeTrusted = CALLS.filter(c => c[0] === '/api/request-hole-pass').length;
  // ---- 8. the state word, for every state
  const words_ = {};
  for (const [k, run, fo] of [['none', { project_id: 'p-1', state: 'none' }, CH], ['needs', { project_id: 'p-1', state: 'none' }, NOT], ['planning', { project_id: 'p-1', state: 'planning' }, CH], ['drafted', { project_id: 'p-1', state: 'drafted' }, CH], ['building', { project_id: 'p-1', state: 'building' }, CH],
      ['built', { project_id: 'p-1', state: 'built', film: 'x.mp4' }, CH], ['failed', { project_id: 'p-1', state: 'failed', words: 'FAILWORDS', next: 'FAILNEXT' }, CH], ['cancelled', { project_id: 'p-1', state: 'cancelled' }, CH], ['other', { project_id: 'zz', state: 'built', film: 'o.mp4' }, CH]]) {
    const b = await make(run, fo, { summary: 'S', extra: [], open: () => false, remember() {} });
    words_[k] = find(rowOf(b), n => n.attrs && n.attrs.class === 'req-state').map(words).join('').trim();
  }
  out.stateWords = words_;
  // ---- 9. a failure is said where it can be seen (Details shut), once; other words wait inside Details
  const bf = await make({ project_id: 'p-1', state: 'failed', words: 'FAILWORDS', next: 'FAILNEXT' }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  const outside = flat({ kids: bf.kids[0].kids.filter(k => k !== detOf(bf)) });
  out.failVisible = outside.includes('FAILWORDS FAILNEXT'); out.failOnce = (flat(bf).match(/FAILWORDS/g) || []).length === 1;
  const bd = await make({ project_id: 'p-1', state: 'drafted', words: 'DRAFTWORDS' }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  out.draftWordsInDet = flat(detOf(bd)).includes('DRAFTWORDS') && !flat({ kids: bd.kids[0].kids.filter(k => k !== detOf(bd)) }).includes('DRAFTWORDS');
  // ---- 10. a finished film stays in view beside its buttons, outside Details; the old buttons are all there
  const bb = await make({ project_id: 'p-1', state: 'built', film: 'purple.mp4', found: FOUND }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  const card = find(bb, n => n.attrs && n.attrs.class === 'film-card')[0];
  out.filmCard = !!card && find(detOf(bb), n => n === card).length === 0 && flat(card).includes('purple.mp4') && !!btn(card, 'Open the folder') && !!btn(card, 'Play it here');
  out.foundInDet = find(detOf(bb), n => n.attrs && n.attrs.class === 'found-card').length === 1;
  btn(bb, 'Open the folder').attrs.onclick(); await tick(); out.openCall = CALLS.filter(c => c[0] === '/api/request-open-folder');
  // ---- 11. while it runs, its progress is shown (outside Details)
  const bp = await make({ project_id: 'p-1', state: 'planning', progress: { headline: 'HEAD', overall: 10, detail: '' } }, CH, { summary: 'S', extra: [], open: () => false, remember() {} });
  out.progressShown = bp.kids[1].hidden === false && flat(bp.kids[1]).includes('HEAD');
  // ---- 12. a block drawn with no list around it (no x.ui) still works: the phrase is the line
  const bn = runBlock({ project_id: 'p-1', phrase: 'solo phrase' }); await tick();
  out.noUi = flat(rowOf(bn)).includes('solo phrase') && detOf(bn).hidden === true;
  console.log(JSON.stringify(out));
})();
""" % (pv_src, cv_src, fp_src, fl_src, rb_src)


def run_node(src, tag):
    import os
    import tempfile
    fd, js = tempfile.mkstemp(suffix=".js", prefix="a2-")      # the page script is longer than a Windows command line allows: run it from a file of its own (removed after)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(src)
        r = subprocess.run(["node", js], capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    finally:
        os.remove(js)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception:  # noqa: BLE001
        return {}, r


if not shutil.which("node"):
    print("SKIPPED  A1 to A12 the page script runs in node (no node on PATH): NOT RUN, not a pass")
    FAILS.append("node missing")
else:
    o, r = run_node(JS, "list")
    err = (r.stderr or "")[:700]
    check("A1 a request without folders is one row: its words and a Details button; the AI's note and the checklist are not in the row", "purple banana" in o.get("rowText", "") and "Moon film" in o.get("rowText", "") and o.get("rowButtons") == ["Details"] and o.get("rowHasNote") is False and o.get("rowHasChecklist") is False, (err, o))
    check("A1 the note and the checklist (with its box) are behind Details, shut at the start", o.get("detHiddenAtStart") is True and o.get("detHasNote") is True and o.get("detHasChecklist") is True, o)
    check("A1 the whole line is kept as the row's tooltip, so a long one cut short can still be read", "purple banana" in (o.get("sumTitle") or "") and "Moon film" in o.get("sumTitle", ""), o)
    check("A2 Details opens in place (label Hide details, expanded) and shuts again (label Details)", o.get("detHiddenAfterOpen") is False and o.get("labelOpen") == "Hide details" and o.get("ariaOpen") in ("true", True) and o.get("detHiddenAfterClose") is True and o.get("labelClosed") == "Details", o)
    check("A2 a list drawn again keeps an open Details open and a shut one shut", o.get("reopenFirst") is False and o.get("secondShut") is True and o.get("twoRows") == 2 and o.get("closedStaysShut") is True, o)
    check("A3 a request with folders gets the same one line from the list (its phrase and project), its note behind Details, and a Details left open stays open when the list is drawn again",
          "ph four" in o.get("blkRow", "") and "T4" in o.get("blkRow", "") and "words" in o.get("blkRow", "") and o.get("blkNoteInRow") is False and o.get("blkNoteInDet") is True and o.get("blkShut") is True and o.get("blkStaysOpen") is True and o.get("blkSecondShut") is True, o)
    check("A3 a request with nothing to show behind Details has no Details button", o.get("noKidsNoButton") is True, o)

    o, r = run_node(JS_BLOCK, "block")
    err = (r.stderr or "")[:700]
    check("A4 the request block is still three parts (the row and its details, the progress card, the matches card), in that order", o.get("kids") == 3, (err, o))
    check("A4 the row says what it is, where it stands in a word, and holds Plan, Build, Cancel and Details; nothing else", "PHRASE" in o.get("row", "") and o.get("rowButtons") == ["Plan", "Build", "Cancel", "Details"] and "Ready to build" in o.get("row", "") and o.get("rowTitle") == "A compilation of every time: PHRASE", o)
    check("A4 the folders (and the memory of a folder name), the switch, the AI's notes, the run's words and what was found are all behind Details", o.get("inDet") == [True] * 8 and o.get("inRow") == [] and o.get("detHidden") is True, o)
    check("A4 the folder buttons and the switch's box are inside Details, one folder button per folder", o.get("folderButtonsInDet") == 2 and o.get("checkboxInDet") == 1, o)
    check("A5 Details opens the block in place (its class says open, so the matches card shows) and tells the list; Hide details shuts it and tells the list", o.get("openHidden") is False and o.get("openCls") == "runreq open" and o.get("kept") == [True] and o.get("shutHidden") is True and o.get("shutCls") == "runreq" and o.get("kept2") == [True, False] and o.get("openLabel") == "Hide details" and o.get("shutLabel") == "Details", o)
    check("A6 a block the list remembers as open starts open", o.get("startsOpen") is True, o)
    check("A7b Plan asks for each folder that is not chosen yet BEFORE it plans (name by name, in the request's own order), asks for nothing when all are chosen, and stops with the missing name in words when a chooser is closed without a choice", o.get("planOrder") == ["/api/request-folder", "/api/request-plan"] and o.get("planAllChosen") == ["/api/request-plan"] and o.get("planCancelled") == ["/api/request-folder"] and "Plan needs a folder for" in o.get("planCancelledWords", "") and "Holiday Clips" in o.get("planCancelledWords", "") and o.get("planTwoNames") == ["Holiday Clips", "Birthday Tapes", 1], {k: o.get(k) for k in ("planOrder", "planAllChosen", "planCancelled", "planCancelledWords", "planTwoNames")})
    check("A7 Plan, Build, Cancel, the folder button and the switch all still call the app as before; a synthetic switch change does nothing", o.get("planCall") == [["/api/request-plan", {"project_id": "p-1"}]] and o.get("folderCall") == [["/api/request-folder", {"project_id": "p-1", "name": "Holiday Clips"}]]
          and o.get("planOnRow") is True and o.get("buildCall") == [["/api/request-build", {"project_id": "p-1"}]] and o.get("cancelCall") == [["/api/request-cancel", {}]] and o.get("holeSynthetic") == 0 and o.get("holeTrusted") == 1, o)
    check("A8 the state word: Not started, Needs folders (a name with no folder), Planning, Ready to build, Building, Done, Stopped (failed or cancelled); another request's run reads as Not started",
          o.get("stateWords") == {"none": "Not started", "needs": "Needs folders", "planning": "Planning", "drafted": "Ready to build", "building": "Building", "built": "Done", "failed": "Stopped", "cancelled": "Stopped", "other": "Not started"}, o.get("stateWords"))
    check("A9 a failure is said under the row, with Details shut, once; the run's other words wait inside Details", o.get("failVisible") is True and o.get("failOnce") is True and o.get("draftWordsInDet") is True, o)
    check("A10 a finished film keeps its card in view (outside Details) with Open the folder and Play it here; what was found is behind Details; Open the folder still asks the app", o.get("filmCard") is True and o.get("foundInDet") is True and o.get("openCall") == [["/api/request-open-folder", {"project_id": "p-1"}]], o)
    check("A11 while it plans or builds, the progress ring and words are shown", o.get("progressShown") is True, o)
    check("A12 a block built with no list around it still shows its phrase as its line, with Details shut", o.get("noUi") is True, o)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
