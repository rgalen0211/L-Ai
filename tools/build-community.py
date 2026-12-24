#!/usr/bin/env python3
"""Build the public Community page (Beta 1) and the recipes help page from community-source/community.json (WEB 12-06; Ryan 21:11: Community beta 1 live on Thursday).
    python tools/build-community.py            # writes community/index.html and help/recipes/index.html
    python tools/build-community.py --check    # exits 1 if a page on disk is not what the source makes
    python tools/build-community.py --words    # prints every public word the two pages show (for Ryan's yes)
The page is READ-ONLY: it lists recipes (downloads of a closed JSON file, no media, no script) and Ryagram's own data films (a picture and a link to the film).
Nobody uploads anything; "Share your own: coming soon". Every word is FOR RYAN'S YES (WORDS below; BUILDER's never-list is read from assets/community-rules.js,
ENGINE's help words are proposals/ENGINE-BUILD-YOUR-OWN-ENGINE-HELP-DRAFT-1206.md). Options for the tests: --source P --out P --help-out P --files-dir P."""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'community-source', 'community.json')
OUT = os.path.join(ROOT, 'community', 'index.html')
COPY_OUT = os.path.join(ROOT, 'copyright', 'index.html')
PROFILE_OUT = os.path.join(ROOT, 'community', 'profile', 'index.html')
POST_OUT = os.path.join(ROOT, 'community', 'post', 'index.html')
HELP_OUT = os.path.join(ROOT, 'help', 'recipes', 'index.html')
FILES = os.path.join(ROOT, 'community', 'files')
FILES_URL = '/community/files/'
RULES = os.path.join(ROOT, 'assets', 'community-rules.js')
WORDS = {
    'title': 'Community', 'tag': 'Beta',
    'desc': 'Recipes for making films from your own videos, and films Ryagram has made from public data. Sharing your own is coming soon.',
    'lede': 'Recipes and films shared by Ryagram. A recipe is a way of making a film, without the footage: download one, then give it your own videos on your own computer.',
    'soon': 'Share your own: coming soon.', 'soonnote': 'For now this page only shows recipes and films that Ryagram posts. The films are made by us from public data.',
    'how': 'How recipes work', 'back': 'Back to Ryagram',
    'recipes_h': 'Recipes', 'films_h': 'Films made by Ryagram',
    'sample': 'Sample recipe', 'use': 'Use this recipe', 'needs': 'You will need:', 'licence': 'Licence:',
    'watch': 'Watch the full film', 'nowatch': 'The full film is not posted yet.', 'madeby': 'Made by Ryagram.',
    'about_h': 'About Community', 'side_button': 'About Community and rules', 'short_lede': 'Recipes and films shared by Ryagram.',
    'recipe_about': 'A recipe is a way of making a film, without the footage: download one, then give it your own videos on your own computer.',
    'sort_label': 'Sort', 'hot': 'Hot', 'new': 'New', 'top': 'Top', 'later': 'soon', 'show_label': 'Show', 'all': 'All', 'only_recipes': 'Recipes', 'only_films': 'Films', 'only_videos': 'Videos',
    'post_button': 'Post: posting opens soon',
    'never_h': 'What Community never shows', 'report_h': 'Report a problem',
    'report': 'If something here should not be here, tell us. We look at every report.', 'report_link': 'Report a problem',
}
# EVERY SENTENCE IN COPY_WORDS AND THE TWO NEW COMMUNITY LINES IS DRAFT, PENDING LEGAL REVIEW (WEB 12-21; proposals/WEB-ATTORNEY-PACKET-STATUS.md, "Community report and copyright words (12-21)").
# The copyright page is proposals/BUILDER-DMCA-AGENT-AND-TAKEDOWN-1204.md section 2's DRAFT text (section 6 items 1 and 2): THE-AGENT-... are that paper's own placeholders.
COPY_WORDS = {
    'title': 'Copyright', 'banner': 'Draft, pending legal review', 'back': 'Back to Community',
    'desc': 'How to send a copyright notice about something shown on Ryagram. Draft, pending legal review.',
    'lead1': 'Ryagram respects copyright, and we ask the people who use it to do the same.',
    'lead2': 'If you believe a film shown on Ryagram copies your work without permission, send a notice to our designated agent.',
    'agent': "Designated agent: THE-AGENT-NAME, L'Ai, LLC, THE-AGENT-POSTAL-ADDRESS. Phone: THE-AGENT-PHONE. Email: THE-AGENT-ADDRESS.",
    'notice_h': 'Your notice must include:',
    'notice': ['Your physical or electronic signature, or that of someone allowed to act for the owner.',
               'Which copyrighted work you say was copied, or a list if there are several.',
               'Which film or clip you say infringes, with enough to find it, such as the link to the film page.',
               'How to reach you: your name, address, phone and email.',
               'A statement that you believe in good faith that the use is not allowed by the owner, its agent or the law.',
               'A statement that the notice is accurate and, under penalty of perjury, that you may act for the owner.'],
    'notice_note': 'A notice that leaves out these items may not be acted on. You may be liable for a notice that knowingly misstates that something infringes.',
    'hide': 'When we receive a valid notice, we hide the film and tell the person who shared it.',
    'counter_h': 'If your film was hidden and you believe it was a mistake, you can send a counter-notice with:',
    'counter': ['Your physical or electronic signature.',
                'Which film was taken down and where it was before, such as the link.',
                'A statement under penalty of perjury that you believe in good faith it was removed by mistake or misidentification.',
                'Your name, address and phone; your consent to the federal court for your address (or, outside the United States, any district where we can be found); and that you will accept service from the person who sent the notice.'],
    'restore': 'We send the counter-notice to the person who sent the notice. Unless they tell us they have filed a court action, we restore the film in 10 to 14 business days.',
    'repeat': 'We close the accounts of people who repeatedly share films that infringe copyright, in appropriate circumstances.',
    'other': 'For other problems with a film (child safety, private information, harassment), use the Report page.',
    'other_link': 'Report a problem',
    'advice': 'This page does not give legal advice. If you are unsure whether a use is allowed, ask a lawyer.',
}
COMMUNITY_REPORT_WORDS = {
    'draft': 'Draft, pending legal review.',
    'copyright': 'To make a copyright claim, use the copyright notice page.', 'copyright_link': 'Copyright notice',
}
# Community v1 (WEB 12-21): the static words of the profile page, the post page and the feed's one link. DRAFT, PENDING LEGAL REVIEW (listed in WEB-ATTORNEY-PACKET-STATUS.md, "Community v1 (12-21)").
# The sentences the script writes (cards, notes, answers) are in assets/community-v1.js WORDS.
V1_WORDS = {
    'post_link': 'Post to Community', 'feed_h': 'Latest posts', 'more': 'Load more',
    'profile_title': 'Profile', 'profile_desc': 'A Community profile: the name, the short bio and the posts of one person.', 'profile_back': 'Back to Community', 'profile_posts_h': 'Posts',
    'post_title': 'Post to Community', 'post_desc': 'Post a recipe you made to Community. Draft, pending legal review.',
    'post_lede': 'Share a recipe you made. It is checked on this page first and again on our server.',
    'post_signed_out': 'Sign in to post', 'post_closed': 'Posting opens soon',
    'post_profile_legend': 'Your Community profile',
    'post_profile_help': 'Pick a handle and the name to show. A handle is 3 to 30 lowercase letters, digits or dashes.',
    'post_handle': 'Handle', 'post_name': 'Name to show', 'post_bio': 'A short bio (optional)', 'post_profile_save': 'Save profile',
    'post_recipe_legend': 'Post a recipe',
    'post_file': 'Recipe file (the file you shared from the app)', 'post_recipe_title': 'Title', 'post_recipe_summary': 'Description', 'post_licence': 'Licence',
    'post_send': 'Check and post',
    'post_films': 'Post a film from your films in the app', 'post_films_link': 'Open the app',
    'post_mine_h': 'My posts',
}
HELP_WORDS = {
    'title': 'Share a recipe, use a recipe', 'back': 'Back to Community',
    'desc': 'How a Ryagram recipe works: what it holds, what it never holds, and how to share one and use one.',
    'home': 'Recipes are used in the Ryagram app on your computer.',
    'h1': 'What a recipe is', 'p1': 'A recipe is a short note that says HOW to make a film: the words to find, the order, the settings, and a named slot for each kind of video you bring. It holds none of your videos, none of what was said in them, and no folder names.',
    'h2': 'What it never holds', 'p2': 'No file or folder names. No show or episode names. No web addresses or e-mail addresses. No programs. If a recipe has any of these, it is refused when you share it, and the message says what to take out.',
    'h3': 'Share your recipe', 'o3': ['Pick a recipe you made.', 'Choose "Export recipe".', 'Send the file to a friend. The file is small; the limit is 256 KB.'],
    'h4': 'Use someone\'s recipe', 'o4': ['Choose "Use a recipe" and pick the file.', 'Read what it says it does and how many files of your own it asks for ("This recipe asks for N files of your own and uses no network.").', 'Pick your own videos for each slot.', 'Make the film on your computer.'],
    'p4': 'Opening a recipe never opens a video, never uses the network and writes nothing.',
    'h5': 'What stays yours', 'p5': 'Your videos stay on your computer. A recipe someone shares with you cannot send anything anywhere; it is only words and settings.',
    'h6': 'Your own files, your own rights', 'p6': 'A recipe gives you the method, not the footage. You supply the videos, and the same rules about your own use apply as for any film you make.',
}
e = lambda s: html.escape(str(s), quote=True)
ID = re.compile(r'[a-z0-9][a-z0-9-]{0,40}')

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

def never_words():
    s = open(RULES, encoding='utf-8').read()
    m = re.search(r"never_declaration:\s*'((?:[^'\\]|\\.)*)'", s)
    if not m:
        sys.exit('never_declaration not found in community-rules.js')
    return m.group(1).replace("\\'", "'")

def declaration_words():
    s = open(RULES, encoding='utf-8').read()
    m = re.search(r"\n    declaration:\s*'((?:[^'\\]|\\.)*)'", s)
    if not m:
        sys.exit('declaration not found in community-rules.js')
    return m.group(1).replace("\\'", "'")

CSP = "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'"
FOOT = '''<footer><div class="container footer-row"><span>Ryagram. Operated by L'Ai, LLC.</span><a href="/ryagram/">About Ryagram</a><a href="/terms/">Terms of Use</a><a href="/privacy-policy.html">Privacy Policy</a><a href="/ai-content/">AI content</a></div></footer>'''
HEADER = '<header><div class="container nav"><a class="brand" href="/ryagram/" aria-label="Ryagram"><span class="brand-mark" aria-hidden="true"></span><span class="wordmark" aria-hidden="true">Ryagram</span></a></div></header>'
SUPA = 'https://jxtkfishqfxuptwjzczz.supabase.co'          # the same project, library version and integrity hash as app/index.html
SUPA_JS = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.117.2/dist/umd/supabase.js'
SUPA_SRI = 'sha384-Rj26LVGvoeRVR6+mwQmFfcR3QOBEwT+ZmuCWpuiqeTzJpCs0ER4ITAWGb4Hiy3Ok'
def community_csp(post=False):
    # the video frame is allowed only from the no-cookie player (the page puts one in only after a click); the post page also reads its own rules lists
    return (f"default-src 'self'; script-src 'self' {SUPA_JS}; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            f"connect-src {chr(39) + 'self' + chr(39) + ' ' if post else ''}{SUPA} wss://{SUPA[len('https://'):]}; img-src 'self' {SUPA}; frame-src https://www.youtube-nocookie.com; base-uri 'none'; form-action 'none'; object-src 'none'")
COMMUNITY_CSP = community_csp()
COMMUNITY_CSS = '<link rel="stylesheet" href="/assets/recipes.css?v=20261224fu1">\n'
COMMUNITY_SCRIPTS = (f'<script src="/assets/ryagram-config.js?v=20261208cfg1"></script>\n<script src="{SUPA_JS}" integrity="{SUPA_SRI}" crossorigin="anonymous"></script>\n'
                     '<script src="/assets/community-rules.js?v=20261221cr1"></script>\n<script src="/assets/community-report.js?v=20261223cl1"></script>\n<script src="/assets/community-v1.js?v=20261224fu1"></script>\n')
OG_IMG = 'https://ryagram.com/assets/ryagram-og.jpg'
OG_ALT = 'The Ryagram logo beside a film frame: the Interstate Highway System drawn on a map of the United States.'
CSS_LINK = '<link rel="stylesheet" href="/assets/recipes.css?v=20261224fu1">\n'

def head(title, desc, canon, csp=None, noindex=False, css=None, body_attr=''):
    t = f'{title} | Ryagram'
    csp = csp or CSP
    css = css or CSS_LINK
    meta = ('<meta name="robots" content="noindex">\n' if noindex else f'''<meta property="og:site_name" content="Ryagram">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(t)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="https://ryagram.com{canon}">
<meta property="og:image" content="{OG_IMG}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(OG_ALT)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="https://ryagram.com{canon}">
''')
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<!-- Built by tools/build-community.py from community-source/community.json. Do not edit by hand: edit the source and rebuild. -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{e(t)}</title>
<meta name="description" content="{e(desc)}">
{meta}<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Display:wght@100&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/workflow-audit.css?v=20261023a">
<link rel="stylesheet" href="/assets/help.css?v=20261118a">
<link rel="icon" href="/favicon.ico?v=20261205lg" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/assets/icons/ryagram-32.png?v=20261205lg"><link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png?v=20261205lg"><link rel="manifest" href="/site.webmanifest"><link rel="stylesheet" href="/assets/ryagram-look.css?v=20261126w1">
{css}</head>
<body class="ryagram-look"{body_attr}>
{HEADER}
'''

def recipe_card(x, files_dir):
    rid = x['id']
    if not ID.fullmatch(rid):
        sys.exit(f'bad recipe id: {rid!r}')
    if not os.path.exists(os.path.join(files_dir, rid + '.json')):
        sys.exit(f'recipe file missing: {rid}.json')
    out = [f'    <section class="recipe-card" id="{e(rid)}" data-community-kind="recipe">', f'      <h3>{e(x["listing"]["title"])}</h3>']
    if x.get('sample'):
        out.append(f'      <p class="rg-tag">{e(WORDS["sample"])}</p>')
    out += [f'      <p>{e(x["listing"]["summary"])}</p>',
            f'      <p class="form-note">{e(WORDS["needs"])} {e(x["needs"])}</p>',
            f'      <p class="form-note">{e(WORDS["licence"])} {e(x["listing"]["licence"]["id"])}</p>',
            f'      <p><a class="button primary recipe-use" href="{FILES_URL}{e(rid)}.json" download>{e(WORDS["use"])}</a></p>',
            '    </section>']
    return '\n'.join(out)

def film_card(x):
    it = x['item']
    out = [f'    <section class="recipe-card film-card" id="{e(x["id"])}" data-community-kind="media">',
           f'      <img class="film-pic" src="{e(x["poster"])}" width="960" height="540" loading="lazy" alt="{e(x["poster_alt"])}">',
           f'      <h3>{e(it["title"])}</h3>', f'      <p>{e(it["summary"])}</p>',
           f'      <p class="form-note">{e(WORDS["madeby"])} {e(x["data"])}</p>',
           f'      <p class="form-note">{e(WORDS["licence"])} {e(it["licence"])}</p>']
    if x.get('watch'):
        out.append(f'      <p><a class="recipe-tap" href="{e(x["watch"])}" rel="noopener">{e(WORDS["watch"])}</a></p>')
    else:
        out.append(f'      <p class="form-note">{e(WORDS["nowatch"])}</p>')
    out.append('    </section>')
    return '\n'.join(out)

def community_page(src, files_dir):
    w = WORDS
    body = f'''<main class="container help-main community-main" id="main">
  <p><a class="recipe-tap" href="/ryagram/">{e(w["back"])}</a></p>
  <h1>{e(w["title"])} <span class="rg-tag">{e(w["tag"])}</span></h1>
  <p class="help-lede">{e(w["short_lede"])}</p>
  <p><button type="button" class="button community-side-button" aria-expanded="false" aria-controls="community-side" data-community-side-button hidden>{e(w["side_button"])}</button></p>
  <div class="community-layout" data-community-layout>
  <div class="community-column">
  <div class="community-bar" data-community-bar hidden>
    <div class="community-sorts" role="group" aria-label="{e(w["sort_label"])}">
      <button type="button" disabled>{e(w["hot"])} <span class="community-soon">{e(w["later"])}</span></button>
      <button type="button" aria-pressed="true">{e(w["new"])}</button>
      <button type="button" disabled>{e(w["top"])} <span class="community-soon">{e(w["later"])}</span></button>
    </div>
    <div class="community-filters" role="group" aria-label="{e(w["show_label"])}">
      <button type="button" data-community-filter="" aria-pressed="true">{e(w["all"])}</button>
      <button type="button" data-community-filter="recipe" aria-pressed="false">{e(w["only_recipes"])}</button>
      <button type="button" data-community-filter="film" aria-pressed="false">{e(w["only_films"])}</button>
      <button type="button" data-community-filter="video" aria-pressed="false">{e(w["only_videos"])}</button>
    </div>
  </div>
  <p class="form-note" role="status" aria-live="polite" data-community-note hidden></p>
  <h2 class="community-sr" data-community-feed-h hidden>{e(V1_WORDS["feed_h"])}</h2>
  <div data-community-feed></div>
  <p class="community-empty" role="status" data-community-empty hidden></p>
  <p><button type="button" class="button" data-community-more hidden>{e(V1_WORDS["more"])}</button></p>
  <div data-community-static>
  <h2>{e(w["recipes_h"])}</h2>
''' + '\n'.join(recipe_card(x, files_dir) for x in src['recipes']) + f'''
  <h2>{e(w["films_h"])}</h2>
''' + '\n'.join(film_card(x) for x in src['examples']) + f'''
  </div>
  </div>
  <aside class="community-side" id="community-side">
    <div class="community-box">
      <h2>{e(w["about_h"])}</h2>
      <p>{e(w["recipe_about"])}</p>
      <p>{e(w["soon"])}</p>
      <p>{e(w["soonnote"])}</p>
      <p><button type="button" class="community-post-button" disabled>{e(w["post_button"])}</button></p>
      <p><a class="recipe-tap" href="/community/post/">{e(V1_WORDS["post_link"])}</a></p>
    </div>
    <div class="community-box">
      <h2>{e(w["never_h"])}</h2>
      <p>{e(never_words())}</p>
    </div>
    <div class="community-box">
      <h2>{e(w["how"])}</h2>
      <p>{e(HELP_WORDS["p1"])}</p>
      <p><a class="recipe-tap" href="/help/recipes/">{e(w["how"])}</a></p>
    </div>
    <div class="community-box">
      <h2>{e(w["report_h"])}</h2>
      <p>{e(w["report"])}</p>
      <p><a class="recipe-tap" href="/report/">{e(w["report_link"])}</a></p>
      <p class="form-note">{e(COMMUNITY_REPORT_WORDS["copyright"])} <a href="/copyright/">{e(COMMUNITY_REPORT_WORDS["copyright_link"])}</a>. {e(COMMUNITY_REPORT_WORDS["draft"])}</p>
    </div>
  </aside>
  </div>
</main>
'''
    return head(w['title'], w['desc'], '/community/', COMMUNITY_CSP, css=COMMUNITY_CSS, body_attr=' data-community-page="feed"') + body + FOOT + '\n' + COMMUNITY_SCRIPTS + '</body>\n</html>\n'

def profile_page():
    w = V1_WORDS
    body = f'''<main class="container help-main" id="main">
  <p><a class="recipe-tap" href="/community/">{e(w["profile_back"])}</a></p>
  <h1 data-profile-name>{e(w["profile_title"])}</h1>
  <p class="form-note" role="status" aria-live="polite" data-profile-status></p>
  <div data-profile-box hidden>
    <p class="form-note" data-profile-handle></p>
    <p class="rg-tag community-mark" data-profile-mark hidden></p>
    <p data-profile-bio></p>
    <h2>{e(w["profile_posts_h"])}</h2>
    <div data-profile-posts></div>
  </div>
</main>
'''
    return (head(w['profile_title'], w['profile_desc'], '/community/profile/', community_csp(), noindex=True, css=COMMUNITY_CSS, body_attr=' data-community-page="profile"')
            + body + FOOT + '\n' + COMMUNITY_SCRIPTS + '</body>\n</html>\n')

def post_page():
    w = V1_WORDS
    body = f'''<main class="container help-main" id="main">
  <p><a class="recipe-tap" href="/community/">{e(w["profile_back"])}</a></p>
  <h1>{e(w["post_title"])}</h1>
  <p class="help-lede">{e(w["post_lede"])}</p>
  <p class="form-note" role="status" aria-live="polite" data-post-status hidden></p>
  <p data-post-signedout hidden><a class="button primary" href="/app/">{e(w["post_signed_out"])}</a></p>
  <p data-post-closed hidden>{e(w["post_closed"])}</p>
  <form class="post-form" data-form="profile" data-post-profile novalidate hidden>
    <fieldset><legend>{e(w["post_profile_legend"])}</legend>
      <p class="form-note">{e(w["post_profile_help"])}</p>
      <div><label for="pf-handle">{e(w["post_handle"])}</label><input id="pf-handle" type="text" data-field="handle" autocomplete="off" maxlength="30"></div>
      <div><label for="pf-name">{e(w["post_name"])}</label><input id="pf-name" type="text" data-field="name" autocomplete="off" maxlength="40"></div>
      <div><label for="pf-bio">{e(w["post_bio"])}</label><textarea id="pf-bio" rows="3" data-field="bio" maxlength="200"></textarea></div>
    </fieldset>
    <p><button type="submit" class="button primary">{e(w["post_profile_save"])}</button></p>
  </form>
  <form class="post-form" data-form="recipe" data-post-recipe novalidate hidden>
    <fieldset><legend>{e(w["post_recipe_legend"])}</legend>
      <div><label for="pr-file">{e(w["post_file"])}</label><input id="pr-file" type="file" data-field="file" accept=".json,application/json"></div>
      <div><label for="pr-title">{e(w["post_recipe_title"])}</label><input id="pr-title" type="text" data-field="title" autocomplete="off" maxlength="60"></div>
      <div><label for="pr-summary">{e(w["post_recipe_summary"])}</label><textarea id="pr-summary" rows="3" data-field="summary" maxlength="300"></textarea></div>
      <div><label for="pr-licence">{e(w["post_licence"])}</label><select id="pr-licence" data-field="licence"><option value="CC0-1.0">CC0-1.0</option><option value="CC-BY-4.0">CC-BY-4.0</option></select></div>
      <label class="choice"><input type="checkbox" data-field="declared"> {e(declaration_words())}</label>
    </fieldset>
    <p><button type="submit" class="button primary">{e(w["post_send"])}</button></p>
    <div data-post-sentences aria-live="polite"></div>
  </form>
  <p data-post-films hidden>{e(w["post_films"])}. <a href="/app/">{e(w["post_films_link"])}</a></p>
  <div data-post-mine hidden>
    <h2>{e(w["post_mine_h"])}</h2>
    <ul class="post-mine" data-post-mine-list></ul>
  </div>
</main>
'''
    return (head(w['post_title'], w['post_desc'], '/community/post/', community_csp(post=True), noindex=True, css=COMMUNITY_CSS, body_attr=' data-community-page="post"')
            + body + FOOT + '\n' + COMMUNITY_SCRIPTS + '</body>\n</html>\n')

def copyright_page():
    w = COPY_WORDS
    ol = lambda xs: '<ol class="copyright-list">' + ''.join(f'<li>{e(x)}</li>' for x in xs) + '</ol>'
    body = f'''<main class="container help-main" id="main">
  <p class="draft-banner" role="note">{e(w["banner"])}</p>
  <p><a class="recipe-tap" href="/community/">{e(w["back"])}</a></p>
  <h1>{e(w["title"])}</h1>
  <p class="help-lede">{e(w["lead1"])}</p>
  <p>{e(w["lead2"])}</p>
  <p>{e(w["agent"])}</p>
  <h2>{e(w["notice_h"])}</h2>
  {ol(w["notice"])}
  <p>{e(w["notice_note"])}</p>
  <p>{e(w["hide"])}</p>
  <h2>{e(w["counter_h"])}</h2>
  {ol(w["counter"])}
  <p>{e(w["restore"])}</p>
  <p>{e(w["repeat"])}</p>
  <p>{e(w["other"])} <a href="/report/">{e(w["other_link"])}</a>.</p>
  <p class="form-note">{e(w["advice"])}</p>
</main>
'''
    return head(w['title'], w['desc'], '/copyright/', noindex=True) + body + FOOT + '\n</body>\n</html>\n'

def help_page():
    w = HELP_WORDS
    li = lambda xs: '<ol>' + ''.join(f'<li>{e(x)}</li>' for x in xs) + '</ol>'
    body = f'''<main class="container help-main" id="main">
  <p><a class="recipe-tap" href="/community/">{e(w["back"])}</a></p>
  <h1>{e(w["title"])}</h1>
  <p class="help-lede">{e(w["home"])}</p>
  <h2>{e(w["h1"])}</h2>
  <p>{e(w["p1"])}</p>
  <h2>{e(w["h2"])}</h2>
  <p>{e(w["p2"])}</p>
  <h2>{e(w["h3"])}</h2>
  {li(w["o3"])}
  <h2>{e(w["h4"])}</h2>
  {li(w["o4"])}
  <p>{e(w["p4"])}</p>
  <h2>{e(w["h5"])}</h2>
  <p>{e(w["p5"])}</p>
  <h2>{e(w["h6"])}</h2>
  <p>{e(w["p6"])}</p>
</main>
'''
    return head(w['title'], w['desc'], '/help/recipes/') + body + FOOT + '\n</body>\n</html>\n'

def all_words(src):
    out = list(WORDS.values()) + [never_words()]
    for x in src['recipes']:
        out += [x['listing']['title'], x['listing']['summary'], x['needs']]
    for x in src['examples']:
        out += [x['item']['title'], x['item']['summary'], x['poster_alt'], x['data']]
    for v in list(COPY_WORDS.values()) + list(COMMUNITY_REPORT_WORDS.values()) + list(V1_WORDS.values()):
        out += v if isinstance(v, list) else [v]
    for v in HELP_WORDS.values():
        out += v if isinstance(v, list) else [v]
    return out

def main():
    src = json.load(open(arg('--source', SRC), encoding='utf-8'))
    files_dir, out_path, help_path, copy_path = arg('--files-dir', FILES), arg('--out', OUT), arg('--help-out', HELP_OUT), arg('--copyright-out', COPY_OUT)
    if '--words' in sys.argv:
        print('\n'.join(dict.fromkeys(all_words(src))))
        return
    pages = [(out_path, community_page(src, files_dir)), (help_path, help_page()), (copy_path, copyright_page()), (arg('--profile-out', PROFILE_OUT), profile_page()), (arg('--post-out', POST_OUT), post_page())]
    if '--check' in sys.argv:
        ok = True
        for p, txt in pages:
            cur = open(p, encoding='utf-8', newline='').read().replace('\r\n', '\n') if os.path.exists(p) else None
            ok = ok and cur == txt
        sys.exit(0 if ok else 1)
    for p, txt in pages:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8', newline='').write(txt)
        print('wrote', p)

main()
