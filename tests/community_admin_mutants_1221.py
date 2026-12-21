"""Must-fail proof for the Community admin screens (BUILDER 12-21): each mutant breaks ONE promise in a SCRATCH COPY (the tree is never edited), and the
checks must then FAIL ON AN ASSERTION (a crash or a syntax error does not count as caught). Baseline first: the unmutated copy must pass.
    python tests/community_admin_mutants_1221.py                 node lane only (NODE_TESTS below), no database
    <pgvenv>/Scripts/python tests/community_admin_mutants_1221.py --pg   also the local-Postgres lane (supabase/tests/test_community_admin_screens_1221.py)
    python tests/community_admin_mutants_1221.py --check-targets  fast: every target text is in its file exactly once
Run from the repo root with TEMP on D:. ONE runner at a time in a tree. With --pg, take the Postgres slot first.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB, VIEW, DATA = "assets/app-library.js", "assets/app-community-admin.js", "assets/app-data.js"
COPY = ["assets/app-library.js", "assets/app-community-admin.js", "assets/app-data.js", "app/index.html", "community-source/community.json",
        "tests/community-admin-dom.mjs", "tests/community-admin-screens-1221.test.mjs", "tests/community_admin_pg_1221.mjs",
        "community-source/community-seed-1221.json", "assets/ryagram-config.js", "tests/community-posts-1221.test.mjs"]
NODE_TESTS = ["tests/community-admin-screens-1221.test.mjs", "tests/community-posts-1221.test.mjs"]
PG_TEST = "supabase/tests/test_community_admin_screens_1221.py"

# (name, file, from, to): each "from" must be in the file exactly once
MUTANTS = [
    ("gate dropped: the reports route skips isAppAdmin", LIB,
     "hash === '#/admin/community' && await data.isAppAdmin()", "hash === '#/admin/community'"),
    ("gate dropped: the copyright route skips isAppAdmin", LIB,
     "hash === '#/admin/community/copyright' && await data.isAppAdmin()", "hash === '#/admin/community/copyright'"),
    ("gate dropped: the reports route ignores the ops flag", LIB,
     "else if (opsOn() && hash === '#/admin/community' &&", "else if (hash === '#/admin/community' &&"),
    ("wrong decision value: Take down sends take-down", VIEW,
     "decide('take_down', W.takeDown, 'primary', 'take_down')", "decide('take-down', W.takeDown, 'primary', 'take_down')"),
    ("wrong decision value: Keep sends kept", VIEW,
     "decide('keep', W.keep, 'secondary', 'keep')", "decide('kept', W.keep, 'secondary', 'keep')"),
    ("wrong decision value: the data call always sends keep", DATA,
     "p_item_id: id, p_decision: decision }", "p_item_id: id, p_decision: 'keep' }"),
    ("no confirm on take down (reports)", VIEW,
     "if (decision === 'take_down' && !ask(W.confirmTakeDown(title))) return;", ""),
    ("no confirm on take down (copyright case)", VIEW,
     "downBtn.onclick = () => (ask(W.confirmCaseTakeDown(title)) ?", "downBtn.onclick = () => (true ?"),
    ("refusal swallowed: the decision's refusal is dropped", VIEW,
     "say(msg, W.decided[decision]); } catch (err) { say(error, refusal(err)); }", "say(msg, W.decided[decision]); } catch (err) { }"),
    ("refusal swallowed: every refusal becomes our generic line", VIEW,
     "return t || W.refusedEmpty; };", "return W.refusedEmpty; };"),
    ("refusal swallowed: a failed load shows nothing", VIEW,
     "catch (err) { out.replaceChildren(); say(error, refusal(err)); return; }", "catch (err) { out.replaceChildren(); return; }"),
    # Community version 1: the Posts tab and "Post to Community"
    ("gate dropped: the posts route skips isAppAdmin", LIB,
     "hash === '#/admin/community/posts' && await data.isAppAdmin()", "hash === '#/admin/community/posts'"),
    ("gate dropped: Post to Community shows with the switch off", LIB, "if (!communityPostsOn()) return null;", ""),
    ("approve without confirm", VIEW, "b.onclick = () => (ask(W.confirmApprove(title)) ?", "b.onclick = () => (true ?"),
    ("posting opened without confirm", VIEW, "openBtn.onclick = () => (ask(W.confirmOpen) ?", "openBtn.onclick = () => (true ?"),
    ("refusal swallowed: an action on a post", VIEW,
     "say(msg, typeof done === 'function' ? done(r) : done); } catch (err) { say(error, refusal(err)); }", "say(msg, typeof done === 'function' ? done(r) : done); } catch (err) { }"),
    ("refusal swallowed: Post to Community", LIB, "fail.textContent = String((err && err.message) || '').trim() || COMMUNITY_POST.noReason; fail.hidden = false;", ""),
    ("seed run twice adds twice: every run gets new keys", VIEW,
     "return data.adminCommunitySeed(items);", "root.zzN = (root.zzN || 0) + 1; return data.adminCommunitySeed(items.map(i => (i.kind === 'recipe' ? { ...i, key: `${i.key}-${root.zzN}` } : i)));"),
    ("the hold form loses the owner", VIEW, "f.owner.value = filled.owner || '';", ""),
]


def check_targets():
    bad = []
    for name, f, a, _ in MUTANTS:
        n = (ROOT / f).read_text(encoding="utf-8").count(a)
        if n != 1:
            bad.append(f"{name}: found {n} times in {f}")
    return bad


def make_copy(dest, pg):
    for rel in COPY:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest / rel)
    if pg:
        shutil.copytree(ROOT / "supabase", dest / "supabase")


def run_node(dest):
    p = subprocess.run(["node", "--test", *NODE_TESTS], cwd=dest, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    out = p.stdout + p.stderr
    fails = int((re.search(r"^\u2139 fail (\d+)", out, re.M) or re.search(r"^# fail (\d+)", out, re.M) or [0, -1])[1])
    passes = int((re.search(r"^\u2139 pass (\d+)", out, re.M) or re.search(r"^# pass (\d+)", out, re.M) or [0, -1])[1])
    return p.returncode, passes, fails, ("ERR_ASSERTION" in out or "AssertionError" in out), out


def run_pg(dest):
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", PG_TEST], cwd=dest, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    out = p.stdout + p.stderr
    ran = int((re.search(r"^Ran (\d+) test", out, re.M) or [0, -1])[1])
    return p.returncode, ran, len(re.findall(r"^FAIL: ", out, re.M)), len(re.findall(r"^ERROR: ", out, re.M)), out


def main():
    if "--check-targets" in sys.argv:
        bad = check_targets()
        print("\n".join(bad) or f"all {len(MUTANTS)} targets found exactly once")
        return 1 if bad else 0
    pg = "--pg" in sys.argv
    bad = check_targets()
    if bad:
        print("STOP: " + "; ".join(bad))
        return 2
    base = Path(os.environ.get("TEMP") or tempfile.gettempdir()) / f"community-admin-mut-{os.getpid()}"
    if base.exists():
        print(f"STOP: {base} exists")
        return 2
    results, rc = [], 0
    try:
        # the baseline: the unmutated copy passes every lane
        dest = base / "baseline"
        make_copy(dest, pg)
        nrc, npass, nfail, _, nout = run_node(dest)
        line = f"BASELINE node rc={nrc} pass={npass} fail={nfail}"
        ok = nrc == 0 and nfail == 0 and npass > 0
        if pg:
            prc, ran, f, e, pout = run_pg(dest)
            line += f" | pg rc={prc} ran={ran} FAIL={f} ERROR={e}"
            ok = ok and prc == 0 and ran > 0 and f == 0 and e == 0
        print(line, flush=True)
        if not ok:
            print((nout + (pout if pg else ""))[-3000:])
            return 2
        shutil.rmtree(dest)
        for i, (name, f, a, b) in enumerate(MUTANTS, 1):
            dest = base / f"m{i}"
            make_copy(dest, pg)
            p = dest / f
            p.write_bytes(p.read_bytes().decode("utf-8").replace(a, b, 1).encode("utf-8"))
            nrc, npass, nfail, nassert, _ = run_node(dest)
            node_caught = nrc != 0 and nfail > 0 and nassert
            verdict, extra = node_caught, ""
            if pg:
                prc, ran, pf, pe, _ = run_pg(dest)
                extra = f" | pg ran={ran} FAIL={pf} ERROR={pe}"
                pg_caught = prc != 0 and pf > 0
                verdict = node_caught or pg_caught
                extra += " (pg caught)" if pg_caught else " (pg missed)"
            results.append((name, verdict))
            print(f"{'CAUGHT' if verdict else 'MISSED'} m{i} {name}: node fail={nfail} pass={npass}{extra}", flush=True)
            shutil.rmtree(dest)
        missed = [n for n, v in results if not v]
        print(f"SUMMARY {len(results) - len(missed)}/{len(results)} caught" + (f"; MISSED: {missed}" if missed else ""))
        rc = 1 if missed else 0
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
