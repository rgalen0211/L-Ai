#!/usr/bin/env python3
"""WEB 12-05: build ryagram.com/help/setup/ from the ONE help source (help-source/setup-help.json).

    python tools/build-help-setup.py            # writes help/setup/index.html
    python tools/build-help-setup.py --check    # exits 1 if the page on disk is not what the source makes

The same file is read by the connector tool get_help (CONNECT), so the page and the person's AI always say the same words.
The words of the steps are WORKER's; the few words around them (the headings below) are FOR RYAN'S YES."""
import html, json, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'help-source', 'setup-help.json')
OUT = os.path.join(ROOT, 'help', 'setup', 'index.html')
IMG_DIR = os.path.join(ROOT, 'help', 'img')

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
WORDS = {
    'title': 'Setting up Ryagram', 'lede': 'Step by step, for Windows and Mac. If you see a message you do not understand, find it below.',
    'which': 'Which computer do you have?', 'windows': 'Windows', 'mac': 'Mac', 'both': 'On either computer',
    'see': 'You see:', 'stop': 'Stop here.', 'checked': 'Last checked:', 'back': 'Back to Help',
    'stuck': 'Still stuck?',
}
SECTIONS = [('windows', 'windows'), ('mac', 'mac'), ('both', 'both')]
e = lambda s: html.escape(str(s), quote=True)

def contact():
    return json.load(open(os.path.join(ROOT, 'tests', 'contact-address.json'), encoding='utf-8'))['address']

def png_size(path):
    b = open(path, 'rb').read(24)
    if b[:8] != bytes([137, 80, 78, 71, 13, 10, 26, 10]) or b[12:16] != b'IHDR':
        sys.exit(f'{path}: not a PNG')
    return struct.unpack('>II', b[16:24])

def figure(img, img_dir):
    # An optional picture per entry (GEO-HELP-SCREENSHOTS-PLAN-1206): {file, alt, captured, on, by}. Only file and alt reach the page.
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*\.png', img.get('file', '')):
        sys.exit(f'bad picture file name: {img.get("file")!r}')
    w, h = png_size(os.path.join(img_dir, img['file']))
    return f'      <p class="help-shot"><img src="/help/img/{e(img["file"])}" alt="{e(img["alt"])}" width="{w}" height="{h}" loading="lazy"></p>'

def entry(x, img_dir=None):
    out = [f'    <section class="help-entry" id="{e(x["id"])}">', f'      <h3>{e(x["title"])}</h3>']
    for s in x.get('see') or []:
        out.append(f'      <p class="help-see"><strong>{e(WORDS["see"])}</strong> &ldquo;{e(s)}&rdquo;</p>')
    if x.get('stop'):
        out.append(f'      <p class="help-stop"><strong>{e(WORDS["stop"])}</strong></p>')
    out.append('      <ol>')
    out += [f'        <li>{e(s)}</li>' for s in x['steps']]
    out.append('      </ol>')
    if x.get('image'):
        out.append(figure(x['image'], img_dir or IMG_DIR))
    if x.get('last_checked'):
        out.append(f'      <p class="form-note">{e(WORDS["checked"])} {e(re.sub(r"^L-Ai [0-9a-f]{7,40}, ", "", x["last_checked"]))}</p>')   # the repository's name and commit are our own note, not for the reader
    out.append('    </section>')
    return '\n'.join(out)

def page(src, img_dir=None):
    entries = src['entries']
    head = f'''<!DOCTYPE html>
<html lang="en">
<head>
<!-- Built from help-source/setup-help.json by tools/build-help-setup.py. Do not edit by hand: edit the source and rebuild. -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{e(WORDS["title"])} | Ryagram help</title>
<meta name="description" content="Step by step setup help for Ryagram on Windows and Mac, and what to do when you see a message.">
<meta property="og:site_name" content="Ryagram">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(WORDS["title"])} | Ryagram help">
<meta property="og:description" content="Step by step setup help for Ryagram on Windows and Mac, and what to do when you see a message.">
<meta property="og:url" content="https://ryagram.com/help/setup/">
<meta property="og:image" content="https://ryagram.com/assets/ryagram-og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The Ryagram logo beside a film frame: the Interstate Highway System drawn on a map of the United States.">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://ryagram.com/help/setup/">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Display:wght@100&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/workflow-audit.css?v=20261023a">
<link rel="stylesheet" href="/assets/help.css?v=20261118a">
<link rel="icon" href="/favicon.ico?v=20261205lg" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/assets/icons/ryagram-32.png?v=20261205lg"><link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png?v=20261205lg"><link rel="manifest" href="/site.webmanifest"><link rel="stylesheet" href="/assets/ryagram-look.css?v=20261126w1">
<link rel="stylesheet" href="/assets/help-setup.css?v=20261225hs2">
</head>
<body class="ryagram-look">
<header><div class="container nav"><a class="brand" href="/ryagram/" aria-label="Ryagram"><span class="brand-mark" aria-hidden="true"></span><span class="wordmark" aria-hidden="true">Ryagram</span></a></div></header>
<main class="container help-main" id="main">
  <p><a class="help-tap" href="/help/">{e(WORDS["back"])}</a></p>
  <h1>{e(WORDS["title"])}</h1>
  <p class="help-lede">{e(WORDS["lede"])}</p>
  <h2>{e(WORDS["which"])}</h2>
  <p><a class="button" href="#windows">{e(WORDS["windows"])}</a> <a class="button" href="#mac">{e(WORDS["mac"])}</a></p>
'''
    body = []
    for plat, label in SECTIONS:
        items = [x for x in entries if x['platform'] == plat]
        if not items: continue
        body.append(f'  <section id="{plat}" aria-label="{e(WORDS[label])}">\n  <h2>{e(WORDS[label])}</h2>')
        body += [entry(x, img_dir) for x in items]
        body.append('  </section>')
    tail = f'''  <h2>{e(WORDS["stuck"])}</h2>
  <p>If you are signed in, open <a class="help-tap" href="/app/#/help">Get help</a> in the app. Otherwise write to <a class="help-tap" href="mailto:{e(contact())}">{e(contact())}</a> and say what you see on the screen. We reply within 2 working days.</p>
</main>
<footer><div class="container footer-row"><span>Ryagram. Operated by L'Ai, LLC.</span><a href="/ryagram/">About Ryagram</a><a href="/terms/">Terms of Use</a><a href="/privacy-policy.html">Privacy Policy</a><a href="/ai-content/">AI content</a></div></footer>
</body>
</html>
'''
    return head + '\n'.join(body) + '\n' + tail

def main():
    src_path, out_path, img_dir = arg('--source', SRC), arg('--out', OUT), arg('--img-dir', IMG_DIR)   # the three options are for the tests (placeholder pictures)
    src = json.load(open(src_path, encoding='utf-8'))
    out = page(src, img_dir)
    if '--check' in sys.argv:
        cur = open(out_path, encoding='utf-8', newline='').read().replace('\r\n', '\n') if os.path.exists(out_path) else None
        sys.exit(0 if cur == out else 1)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, 'w', encoding='utf-8', newline='').write(out)
    print('wrote', out_path, len(src['entries']), 'entries')

main()
