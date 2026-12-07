#!/usr/bin/env python3
"""Build the read-only Recipes page from recipes-source/recipes.json (WEB 12-06, Ryan's 11:50 line: Community beta 1).
    python tools/build-recipes.py            # writes landing-drafts/recipes/index.html
    python tools/build-recipes.py --check    # exits 1 if the page on disk is not what the source makes
A recipe is a program with holes where the footage was (ENGINE-RECIPE-FORMAT-V0): the file holds no media, no path, no script. This page only lists recipes and links to their files;
nobody uploads anything. The page is an UNLISTED DRAFT (noindex, linked from nowhere) until Ryan says yes. Every word the page shows is FOR RYAN'S YES.
Options for the tests: --source P --out P --files-dir P."""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'recipes-source', 'recipes.json')
OUT = os.path.join(ROOT, 'landing-drafts', 'recipes', 'index.html')
FILES = os.path.join(ROOT, 'landing-drafts', 'recipes', 'files')
FILES_URL = '/landing-drafts/recipes/files/'
WORDS = {
    'title': 'Recipes', 'lede': 'A recipe is a way of making a film, without the footage. Download one, then give it your own videos on your own computer.',
    'sample': 'Sample recipe', 'use': 'Use this recipe', 'needs': 'You will need:', 'licence': 'Licence:', 'preview': 'Preview:',
    'nopreview': 'No preview yet.', 'soon': 'Sharing your own recipes and videos: coming soon.', 'soonnote': 'For now this page only shows recipes and examples that Ryagram posts. Examples are public domain or made by us.', 'back': 'Back to Ryagram', 'how': 'To use a recipe, download it and open it in the Ryagram app on your Windows computer. The app asks for your own videos. The recipe holds no video of anyone.',
}
e = lambda s: html.escape(str(s), quote=True)
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,40}')

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

def card(x, files_dir):
    rid = x['id']
    if not ID.fullmatch(rid):
        sys.exit(f'bad recipe id: {rid!r}')
    if not os.path.exists(os.path.join(files_dir, rid + '.json')):
        sys.exit(f'recipe file missing: {rid}.json')
    out = [f'    <section class="recipe-card" id="{e(rid)}">', f'      <h2>{e(x["listing"]["title"])}</h2>']
    if x.get('sample'):
        out.append(f'      <p class="rg-tag">{e(WORDS["sample"])}</p>')
    out.append(f'      <p>{e(x["listing"]["summary"])}</p>')
    out.append(f'      <p class="form-note">{e(WORDS["needs"])} {e(x["needs"])}</p>')
    out.append(f'      <p class="form-note">{e(WORDS["licence"])} {e(x["listing"]["licence"]["id"])}</p>')
    pv = x['listing'].get('preview')
    if pv:
        out.append(f'      <p class="form-note">{e(WORDS["preview"])} {e(pv["credit"])}</p>')
    else:
        out.append(f'      <p class="form-note">{e(WORDS["nopreview"])}</p>')
    out.append(f'      <p><a class="button recipe-use" href="{FILES_URL}{e(rid)}.json" download>{e(WORDS["use"])}</a></p>')
    out.append('    </section>')
    return '\n'.join(out)

def page(src, files_dir):
    head = f'''<!DOCTYPE html>
<html lang="en">
<head>
<!-- Built from recipes-source/recipes.json by tools/build-recipes.py. Do not edit by hand: edit the source and rebuild. -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="robots" content="noindex, nofollow">
<title>{e(WORDS["title"])} | Ryagram</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Display:wght@100&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/workflow-audit.css?v=20261023a">
<link rel="stylesheet" href="/assets/help.css?v=20261118a">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="stylesheet" href="/assets/ryagram-look.css?v=20261126w1">
<link rel="stylesheet" href="/assets/recipes.css?v=20261206rc1">
</head>
<body class="ryagram-look">
<header><div class="container nav"><a class="brand" href="/ryagram/" aria-label="Ryagram"><span class="wordmark" aria-hidden="true">Ryagram</span></a></div></header>
<main class="container help-main" id="main">
  <p><a class="recipe-tap" href="/ryagram/">{e(WORDS["back"])}</a></p>
  <h1>{e(WORDS["title"])}</h1>
  <p class="help-lede">{e(WORDS["lede"])}</p>
  <p>{e(WORDS["how"])}</p>
  <p class="rg-tag">{e(WORDS["soon"])}</p>
  <p class="form-note">{e(WORDS["soonnote"])}</p>
'''
    body = '\n'.join(card(x, files_dir) for x in src['recipes'])
    tail = '''
</main>
<footer><div class="container footer-row"><span>Ryagram. Operated by L'Ai, LLC.</span><a href="/ryagram/">About Ryagram</a><a href="/terms/">Terms of Use</a><a href="/privacy-policy.html">Privacy Policy</a><a href="/ai-content/">AI content</a></div></footer>
</body>
</html>
'''
    return head + body + tail

def main():
    src_path, out_path, files_dir = arg('--source', SRC), arg('--out', OUT), arg('--files-dir', FILES)
    src = json.load(open(src_path, encoding='utf-8'))
    out = page(src, files_dir)
    if '--check' in sys.argv:
        cur = open(out_path, encoding='utf-8', newline='').read().replace('\r\n', '\n') if os.path.exists(out_path) else None
        sys.exit(0 if cur == out else 1)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, 'w', encoding='utf-8', newline='').write(out)
    print('wrote', out_path, len(src['recipes']), 'recipes')

main()
