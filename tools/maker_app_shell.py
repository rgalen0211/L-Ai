"""The desktop app's SHELL (12-06): a top bar on one page, a Home of tiles, and views (Home, Compilations, Game night, My films, Settings) that
the address's hash switches (#home #compilations #games #films #settings), so the app needs no new server route and every element of the old page keeps its id. Standard library only.

Nothing here reaches the network. The stylesheet is the website's app-shell look (from its app mockup) plus the compact Settings rules at its end.
The pages are ASCII: the middle dot in a tab title is the entity &middot; here and \\u00b7 in the page script."""

WEBSITE = "https://ryagram.com/"          # the site's public address; the app knows no other (the --site address is the node API, not the website)

# the five views, in the bar's order: (hash name, bar words, tab title)
VIEWS = (("home", "Home", "Home"), ("compilations", "Compilations", "Compilations"), ("games", "Game night", "Game night"), ("films", "My films", "My films"), ("settings", "Settings", "Settings"))
TITLE_SUFFIX = " &middot; Ryagram"

APP_SHELL_CSS = r"""/* The app's shell. A top bar, a home of tiles, Settings. Uses maker.css's tokens; no inline style, no script, no external file. */
.app-top{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:var(--s3);padding:0 var(--s5);min-height:64px;background:rgba(11,12,17,.92);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
.app-brand{display:flex;align-items:center;gap:10px;min-height:44px;color:var(--ink);text-decoration:none;font:600 1.6rem/1 var(--serif);letter-spacing:-.01em;margin-right:var(--s3)}
.app-brand img{display:block;width:32px;height:32px}
.app-nav{display:flex;gap:2px;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none}
.app-nav a{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border-radius:999px;color:var(--ink-2);font-weight:600;text-decoration:none;white-space:nowrap}
.app-nav a:hover{color:var(--ink);background:rgba(255,255,255,.05)}
.app-nav a[aria-current=page]{color:var(--ink);background:var(--surface-2);box-shadow:inset 0 -2px 0 var(--accent)}
.app-nav .beta-tag{margin-left:6px}
.app-top .app-account{margin-left:auto;display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border-radius:999px;border:1px solid var(--line-2);color:var(--ink-2);font-size:var(--t-small);text-decoration:none;white-space:nowrap}
.app-main{max-width:1040px;margin:0 auto;padding:var(--s6) var(--s5) var(--s8)}
.app-main h1{margin-top:0}
.app-request{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:var(--s3);padding:var(--s3) var(--s4);margin:0 0 var(--s5);border-radius:var(--radius-sm);background:#1e2c40;border:1px solid rgba(169,200,242,.3);color:#a9c8f2}
.app-request p{margin:0}
.app-tiles{display:grid;gap:var(--s4);grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
a.app-tile{color:inherit;text-decoration:none}
.app-tile{display:grid;gap:var(--s2);align-content:start;padding:var(--s5);border-radius:var(--radius);border:1px solid var(--line);background:var(--surface);box-shadow:var(--shadow-1)}
.app-tile h2{margin:0;font:650 1.35rem/1.25 var(--sans);letter-spacing:-.01em}
.app-tile p{margin:0;color:var(--ink-2)}
.app-tile .app-tag{justify-self:start;margin:0 0 var(--s1);padding:2px 10px;border:1px solid var(--accent);border-radius:999px;color:var(--accent-2);font-size:var(--t-caption);font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.app-tile .button{justify-self:start;margin-top:var(--s2)}
.app-tile.is-soon{opacity:.75}
.app-settings{display:grid;gap:var(--s2)}
.app-settings>section{margin:0}
.app-foot{margin-top:var(--s7);padding-top:var(--s4);border-top:1px solid var(--line);color:var(--muted);font-size:var(--t-small)}
@media (max-width:640px){
  .app-top{flex-wrap:wrap;row-gap:0;padding:0 var(--s4)}
  .app-nav{order:3;flex-basis:100%}
  .app-top .app-account{margin-left:auto}
  .app-main{padding:var(--s5) var(--s4) var(--s7)}
  .app-tiles{grid-template-columns:1fr}
}
.app-tile.is-waiting{border-color:rgba(169,200,242,.45);background:linear-gradient(180deg,#1e2c40,#18222f)}
.app-tile:hover{border-color:var(--line-strong);transform:translateY(-1px)}

/* 12-06 17:53 notes: the whole card is the control; Settings is a compact list; a slim link to the website */
a.app-tile{cursor:pointer;min-height:112px}
a.app-tile:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-color:var(--line-strong)}
a.app-tile:active{transform:none}
.app-slim{margin:var(--s5) 0 0;font-size:var(--t-small)}
.app-slim a{display:inline-flex;align-items:center;min-height:44px}
.app-account{max-width:16rem;overflow:hidden;text-overflow:ellipsis}
.app-settings{display:block;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);overflow:hidden}
.app-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:var(--s2) var(--s4);padding:var(--s3) var(--s4);margin:0;border:0;border-radius:0;background:none;box-shadow:none}
.app-row+.app-row{border-top:1px solid var(--line)}
.app-row h2{margin:0;font:650 1rem/1.3 var(--sans);letter-spacing:0}
.app-row p{margin:2px 0 0;color:var(--ink-2);font-size:var(--t-small)}
.app-row-act{display:flex;flex-wrap:wrap;gap:var(--s2)}
.app-row .logswitch{display:inline-flex;align-items:center;gap:8px;min-height:44px;margin:0}
/* Settings is a compact list (small headings, tight padding), and a hidden view or card stays hidden whatever its display rule */
[hidden]{display:none!important}
.app-view>.banner{margin:0 0 var(--s4)}
.app-view>h1:focus{outline:none}
.app-tile h2{font-size:1.35rem}
.app-tile .app-count{color:var(--accent-2);font-weight:600}
.app-settings{display:block;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);overflow:hidden}
.app-settings>.logbox{margin:0;padding:var(--s3) var(--s4);border:0;border-radius:0;background:none;box-shadow:none}
.app-settings>.logbox+.logbox{border-top:1px solid var(--line)}
.app-settings>.logbox h2{margin:0 0 2px;font:650 1rem/1.3 var(--sans);letter-spacing:0}
.app-settings>.logbox p{margin:2px 0;font-size:var(--t-small);line-height:1.4}
.app-settings>.logbox .note{margin:2px 0}
.app-settings>.logbox .row{display:flex;flex-wrap:wrap;gap:var(--s2);margin:var(--s2) 0 0}
.app-settings>.logbox .button{width:auto}
.app-settings>.logbox .logswitch{margin:0;font-size:var(--t-small)}
.app-settings>.logbox ul{margin:2px 0;padding-left:var(--s4);font-size:var(--t-small)}
.app-settings>.logbox .code{margin:2px 0}
@media (max-width:640px){.app-settings>.logbox .button{width:100%}}
"""


def top_bar() -> str:
    cur = ' aria-current="page"'
    links = "".join('<a href="#' + h + '" data-view="' + h + '"' + (cur if h == "home" else "") + '>' + words + '</a>' for h, words, _t in VIEWS)
    return ('<header class="app-top"><a class="app-brand" href="#home" aria-label="Ryagram home"><img src="/ryagram-mark.png" alt="" width="32" height="32"><span>Ryagram</span></a>'
            '<nav class="app-nav" aria-label="Ryagram">' + links + '</nav>'
            '<a class="app-account" id="app-account" href="#settings" hidden></a></header>')


def _tile(tid: str, title: str, line: str, href: str, hidden: bool = False, extra_class: str = "", line_id: str = "") -> str:
    """ONE link is the whole tile: a real <a> holding the title and the line. Its name is the title; the line describes it. No button and no link inside."""
    return (f'<a class="app-tile{extra_class}" id="{tid}" href="{href}"{" hidden" if hidden else ""} aria-labelledby="{tid}-t" aria-describedby="{tid}-d">'
            f'<h2 id="{tid}-t">{title}</h2><p id="{tid}-d"{(" " + line_id) if line_id else ""}>{line}</p></a>')


def tiles(song_on: bool, kar_on: bool) -> str:
    t = [_tile("tile-compilations", "Make a compilation", "Find a word or phrase in your videos and cut a film.", "#compilations")]
    if song_on:
        t.append(_tile("song-link", "Make a song", "Your lines, matched to your clips, timed to your song.", "#mode=song"))      # the song board is a mode of the Compilations view (the mode strip); the old /song address lands there too
    t.append(_tile("tile-games", "Game night", "Games from your own videos, and Karaoke." if kar_on else "Games from your own videos.", "#games"))
    t.append(_tile("tile-ai", "What your AI asked for", "", "#compilations", hidden=True, extra_class=" is-waiting", line_id='class="app-count"'))
    t.append(_tile("tile-films", "My films", "Films made on this computer.", "#films"))
    return "".join(t)


LOG_NOTE = "Ryagram keeps a short log on this computer unless you turn it off. The log is never sent anywhere."


def log_note_line() -> str:
    """One plain line on Home so a first-time person sees, before the first step, that a small log is kept here and where to turn it off."""
    return f'<p class="app-slim" id="home-log-note">{LOG_NOTE} <a id="home-log-link" href="#settings">See Settings.</a></p>'


def data_films_link() -> str:
    return log_note_line() + f'<p class="app-slim"><a id="data-films-link" href="{WEBSITE}" target="_blank" rel="noopener noreferrer">Data films: make them on ryagram.com</a></p>'


def title_for(view: str) -> str:
    for h, _w, t in VIEWS:
        if h == view:
            return t + TITLE_SUFFIX
    return "Home" + TITLE_SUFFIX


def css_text() -> str:
    return APP_SHELL_CSS
