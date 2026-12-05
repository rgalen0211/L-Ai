#!/usr/bin/env python3
"""WEB 12-04: change the one public contact address everywhere in ONE command.

    python tools/swap-contact-address.py NEW_ADDRESS [--with-legal]

Run it in a clean worktree on the branch, then run the whole node test directory.
It changes: the public pages and scripts named in SITE_FILES, the six account email templates (html and txt), tests that pin the old
address, tests/contact-address.json (the single constant the must-fail test reads), and it gives every changed script a new ?v= stamp
(page, tests, tests/asset-versions.json) so a returning visitor gets the new address.
It does NOT touch: the mailbox itself, DNS, mail settings, Supabase (the six templates are re-pasted in the dashboard by hand),
the connector listing or fetch rules (CONNECT), the ops mailbox, the consulting pages (they keep their own address).
Terms and Privacy (and their two drafts) are the attorney's wording: they change only with --with-legal, and then they leave legal_pending in the json.
Without --with-legal the site would name two different contact addresses and about 8 tests that read the legal pages fail ON PURPOSE to show it:
the fully green run needs --with-legal (checked on a copy: 2628 pass, 63 fail, all 63 the missing ajv package).
"""
import hashlib, json, os, re, subprocess, sys

OLD = 'ryagram@uselai.com'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_FILES = ['ai-content/index.html', 'app/index.html', 'assets/app-connect.js', 'assets/app-data.js', 'assets/app-tester-wizard.js',
              'assets/creator-beta.js', 'assets/report.js', 'assets/ryagram.js', 'connect-ai/index.html', 'help/index.html',
              'report/index.html', 'ryagram/index.html', 'supabase/README.md']
LEGAL = ['terms/index.html', 'privacy-policy.html', 'legal-drafts/privacy-policy.html', 'legal-drafts/terms.html']
TEMPLATES = sorted(f'supabase/email-templates/{n}' for n in os.listdir(os.path.join(ROOT, 'supabase/email-templates')) if not n.endswith('subject.txt'))
STAMP = '20261205ct'

def rd(p): return open(os.path.join(ROOT, p), 'rb').read()
def wr(p, b): open(os.path.join(ROOT, p), 'wb').write(b)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1 or not re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', args[0]):
        sys.exit(__doc__)
    new, with_legal = args[0], '--with-legal' in sys.argv
    old_b, new_b = OLD.encode(), new.encode()
    esc_old, esc_new = OLD.replace('.', '\\.').encode(), new.replace('.', '\\.').encode()
    files = SITE_FILES + TEMPLATES + (LEGAL if with_legal else [])
    changed = []
    for f in files:
        b = rd(f)
        if old_b not in b: continue
        wr(f, b.replace(old_b, new_b)); changed.append(f)
    # tests that pin the old address (plain and regex-escaped), except the files that must keep it
    keep = {'tests/contact-address-1204.test.mjs'}
    tests = subprocess.check_output(['git', '-C', ROOT, 'ls-files', 'tests'], text=True).split('\n')
    for t in tests:
        if not t or t in keep or not re.search(r'\.(mjs|cjs|js|py)$', t): continue
        b = rd(t)
        if old_b not in b and esc_old not in b: continue
        # keep assertions about files this run does not change (legal pages, consulting, CONNECT's files) by editing only lines that do not name them
        out = []
        for line in b.split(b'\n'):
            if (old_b in line or esc_old in line) and not (with_legal is False and re.search(rb"terms|privacy-policy|listing|fetch_rules|ops_mail|supabase/(README|directory)", line)):
                line = line.replace(old_b, new_b).replace(esc_old, esc_new)
            if br'(?!uselai\.com)' in line:
                line = line.replace(br'(?!uselai\.com)', b'(?!' + new.split('@')[1].replace('.', r'\.').encode() + b')')
            if b'(?!mailto:ryagram|' in line:
                line = line.replace(b'(?!mailto:ryagram|', b'(?!mailto:' + new.split('@')[0].encode() + b'|')
            out.append(line)
        nb = b'\n'.join(out)
        if nb != b: wr(t, nb)
    # the single constant
    j = json.loads(rd('tests/contact-address.json'))
    j['address'] = new
    if with_legal: j['legal_pending'] = []
    wr('tests/contact-address.json', (json.dumps(j, indent=2) + '\n').encode())
    # new stamps for changed scripts
    versions = json.loads(rd('tests/asset-versions.json'))
    for f in [c for c in changed if c.startswith('assets/') and c.endswith('.js')]:
        name = os.path.basename(f)
        lf = rd(f).replace(b'\r\n', b'\n')
        pages = subprocess.check_output(['git', '-C', ROOT, 'grep', '-l', '-I', f'{name}?v=', '--', '*.html'], text=True).split()
        olds = set()
        for p in pages:
            b = rd(p); olds |= set(m.decode() for m in re.findall(rb'' + re.escape(name.encode()) + rb'\?v=([0-9A-Za-z]+)', b))
            wr(p, re.sub(rb'(' + re.escape(name.encode()) + rb'\?v=)[0-9A-Za-z]+', rb'\g<1>' + STAMP.encode(), b))
        for t in tests:
            if not t or not re.search(r'\.(mjs|cjs|js|py)$', t): continue
            b = rd(t); nb = b
            for o in olds:
                nb = nb.replace((name + '?v=' + o).encode(), (name + '?v=' + STAMP).encode()).replace((name.replace('.', '\\.') + '\\?v=' + o).encode(), (name.replace('.', '\\.') + '\\?v=' + STAMP).encode())
                nb = nb.replace(("'" + name + "', '" + o + "'").encode(), ("'" + name + "', '" + STAMP + "'").encode())
            if nb != b: wr(t, nb)
        if name in versions:
            versions[name][STAMP] = hashlib.sha256(lf).hexdigest()
    raw = rd('tests/asset-versions.json'); crlf = b'\r\n' in raw
    s = json.dumps(versions, indent=1, ensure_ascii=False) + '\n'
    wr('tests/asset-versions.json', (s.replace('\n', '\r\n') if crlf else s).encode())
    print('changed', len(changed), 'files:'); [print(' ', c) for c in changed]
    print('legal pages', 'changed' if with_legal else 'NOT changed (attorney); legal_pending kept')
    print('now run: node --test tests/*.test.mjs tests/*.test.cjs')

main()
