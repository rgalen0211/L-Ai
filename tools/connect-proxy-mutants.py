# Fault checks for supabase/connect-proxy/worker.mjs (CONNECT 12-19): each line breaks the Worker in one way; tests/connect-proxy-1219.test.mjs must fail for every one.
# Run: python -B tools/connect-proxy-mutants.py   (restores the file at the end, even on an error)
import subprocess, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/") + "/"
F = ROOT + "supabase/connect-proxy/worker.mjs"
orig = open(F, encoding="utf-8", newline="").read()
M = [
 ('redirect: "manual"', 'redirect: "follow"'),
 ('if (url.hostname !== publicHost) return plain(404, "Not found.");', ''),
 ('|proxy-.*|content-length|cf-.*|x-forwarded-.*|x-real-ip|true-client-ip|forwarded|cookie)$/i', '|proxy-.*|content-length|cf-.*|x-forwarded-.*|x-real-ip|true-client-ip|forwarded)$/i'),
 ('if (!token || (request.method', 'if ((request.method'),
 ('|cf-.*|x-forwarded-.*|', '|cf-.*|'),
 ('new Set(["GET", "HEAD", "POST", "DELETE", "OPTIONS"])', 'new Set(["GET", "HEAD", "POST", "DELETE", "OPTIONS", "PUT"])'),
 ('|proxy-.*|set-cookie)$/i;', '|proxy-.*)$/i;'),
 ('if (!headers.has("Cache-Control")) headers.set("Cache-Control", "no-store");', ''),
 ('b.pathname.replace(/\\/+$/, "") + u.pathname', 'u.pathname'),
 ('new URL(b.origin + b.pathname', 'new URL(u.origin + b.pathname'),
 ('cf: { cacheTtl: 0, cacheEverything: false },', ''),
 ('return plain(502, "Ryagram could not be reached just now. Try again in a moment.");', 'return plain(502, String(upstream));'),
 ('body: hasBody ? request.body : undefined,', 'body: request.body,'),
 ('if (!publicHost || !/^https:', 'if (!/^https:'),
 ('^https:\\/\\/[a-z0-9.-]+\\/functions\\/v1\\/connect\\/?$', '^https?:\\/\\/[a-z0-9.-]+\\/.*$'),
]
env = dict(os.environ)
caught = 0; missed = []
try:
    for i, (a, b) in enumerate(M):
        if orig.count(a) != 1:
            print("MUTANT %d target not found once: %s" % (i, a[:60])); missed.append(i); continue
        open(F, "w", encoding="utf-8", newline="").write(orig.replace(a, b))
        r = subprocess.run(["node", "--test", "tests/connect-proxy-1219.test.mjs"], cwd=ROOT, env=env, capture_output=True, text=True)
        if r.returncode != 0: caught += 1
        else: missed.append(i); print("MISSED %d: %s" % (i, a[:70]))
finally:
    open(F, "w", encoding="utf-8", newline="").write(orig)
print("caught %d of %d; missed %s" % (caught, len(M), missed))
print("restored", open(F, encoding="utf-8", newline="").read() == orig)
sys.exit(1 if missed else 0)
