// The Ryagram HOME PANEL in the AI chat (CONNECT, 2026-11-13; CC1's item 4 on Ryan's 07:05 order: "a Ryagram home panel in the chat to browse departments and open each one").
// What it is: one tool the AI can call (open_ryagram_home) whose result is the list of the person's departments, and one small page (an MCP App resource) that draws that list: what works today with a button that puts a
// starting line into the chat and a button that opens the site page; what is coming soon with its one honest line and nothing to press. OFF unless CONNECT_HOME_PANEL=on (and CONNECT_MCP_APP=on).
// WHICH departments exist and whether each WORKS for this person is the database's rule, the same one the site's top bar uses (connect_my_departments, a token-checked twin of my_departments()): a 'working' department the
// words below have no page for is NOT shown (never a dead link), a 'soon' one with no words is NOT shown (never an empty card), exactly the site's own rule (assets/app-departments.js normalize()).
// The words are ONE table here, equal to the site's for the departments the site has words for (tests/connect-home-panel.test.mjs compares them), except Geographic Intelligence, whose line GEO's paper replaces
// (proposals/GEO-HOME-PANEL-ENTRY-1113.md: the site's draft promised "where would a new shop do well", which GEO's own tools refuse to claim). Nothing here is a price, a date or a score.
// The page makes NO network request, uses textContent only, and is ES5 with no library (like the card page). Pure functions: no dependencies.

import type { DepartmentRow } from "./types.ts";
import { THEME_BADGE, THEME_BASE, THEME_BUTTONS, THEME_TOKENS, THEME_TYPE, themePanel } from "./chat_theme.ts";

export const HOME_MAX_BYTES = 16 * 1024;

export interface HomeWords { label: string; line: string; rules?: string[]; notYet?: string[]; starts?: string[]; page?: string }
/** The site's order. An id this table does not know is not shown. */
export const HOME_ORDER = ["data_films", "compilations", "geo_intelligence", "games", "animation_studio", "studio"] as const;
export const HOME_WORDS: Readonly<Record<string, HomeWords>> = Object.freeze({
  data_films: { label: "Data films", line: "Questions answered with public data, drawn as a short animated film, with every source shown.",
    starts: ["Make me a short film from public data: how adult obesity changed in each state."], page: "#/d/data_films" },
  compilations: { label: "Compilations", line: "Save a request for a phrase in your footage. The film needs the Ryagram app, not open to everyone yet.",
    starts: ["Show me where my compilation stands."], page: "#/d/compilations" },
  geo_intelligence: { label: "Opportunity Map", line: "Ask about places with free public data: who lives near a spot, what is close by, and how counties have changed. Every number says whether it was counted, calculated or estimated.",
    rules: ["It counts places, jobs, wages, permits and people. It has no sales data, so it does not say where a business would do well.", "No score and no ranking of places."],
    notYet: ["Not part of Ryagram's first release. Testers are trying an early version. No price and no date."] },
  games: { label: "Games", line: "Play with your own data and footage in small games you can share.",
    starts: ["Show me the games."], page: "#/d/games" },
  animation_studio: { label: "Animation Studio", line: "Simple cartoons you direct: characters you can pose, with mouths that move to your voice." },
  // Studio: the public wording is Ryan's own (Q639, yes 2026-11-17 22:4x), word for word; the one not-built sentence is from his fuller words. Nothing to start, nothing to open: it is not built.
  studio: { label: "Studio", line: "Your podcast’s camera crew and editor in one: Ryagram works with your cameras, cuts to the right camera as people talk, and finds the moments worth sharing.",
    notYet: ["Not built yet: none of this works today, there is no price and no date."] },
});
/** "My films" is not a department row: it is the person's own films, always there. */
export const MY_FILMS = Object.freeze({ id: "my_films", label: "My films", line: "Your films, and where each one stands.", starts: ["Show me my films."], page: "#/", pageOn: "#/films" });

/** The view picker on Data films: the site's own film types and words (assets/app-builder.js TYPE_WORDS; tests/connect-home-panel.test.mjs compares them). `say` is the one sentence the chosen view adds to the starting line;
 *  the first choice adds nothing, so the AI recommends the view from the data (the connector's rule: the person chooses, the AI recommends). */
export interface PickerChoice { id: string; label: string; line: string; say: string }
export const VIEW_CHOICES: readonly PickerChoice[] = Object.freeze([
  { id: "auto", label: "Recommended", line: "Ryagram suggests the view that fits your data, and says why.", say: "" },
  { id: "map", label: "Map", line: "Shades each place by its value, year by year.", say: "Show it as a map." },
  { id: "bars", label: "Bar race", line: "Ranks the top places as bars that move as the years pass.", say: "Show it as a bar race." },
  { id: "line", label: "Lines", line: "Draws the top places as lines over time.", say: "Show it as lines." },
  { id: "paired", label: "Paired", line: "Shows two measures of the same places together.", say: "Show two measures of the same places together." },
].map((c) => Object.freeze(c)));
/** Upload your own data (the site's entry, assets/app-builder-flow.js, Ryan 12-15: #/make/upload). Whether uploads are open is the SITE's switch: the page there says so when they are not, and this panel promises nothing more. */
export interface OwnData { label: string; line: string; note: string; start: string; page: string }
export const OWN_DATA: Readonly<OwnData> = Object.freeze({ label: "Upload your own data", line: "Bring a spreadsheet (CSV) of your own and make a film from it. Ryagram shows what it found, and every problem, before anything is built.",
  note: "The upload happens in the Ryagram app. If uploads are not open for you yet, that page says so.", start: "I want to make a film from my own data. Tell me what the file needs to look like.", page: "#/make/upload" });
/** The look controls: they live in the editor (colours, text, background of a film that exists), so the panel's part is one honest button that asks the chat to open the editor. */
export interface LookHelp { label: string; line: string; start: string }
export const LOOK_HELP: Readonly<LookHelp> = Object.freeze({ label: "Change a film's look", line: "Colours, text and background of a film you already made, with the picture changing as you go.", start: "Open my latest film in the editor so I can change its look." });

export interface HomeEntry { id: string; label: string; status: "working" | "soon"; line: string; rules: string[]; not_yet: string[]; starts: string[]; page: string | null;
  views: PickerChoice[]; own_data: OwnData | null; look: LookHelp | null }
export interface HomeView { text: string; data: { departments: HomeEntry[]; coming_soon: string[]; note: string } }

const PAGE = /^#\/[A-Za-z0-9_\/-]{0,40}$/;

/** The database's rows become what the panel shows: only ids this file has words for, only the two statuses, each once, the site's order. `switches` is the person's own switch list: the My films link follows the site's rule
 *  (assets/app-departments.js: #/films when the account's myFilms switch is on, #/ when not); a list that could not be read is an empty one. */
export function homeEntries(rows: unknown, switches: unknown = []): HomeEntry[] {
  const out: HomeEntry[] = [];
  const filmsOn = Array.isArray(switches) && switches.includes("myFilms");
  const mine: HomeEntry = { id: MY_FILMS.id, label: MY_FILMS.label, status: "working", line: MY_FILMS.line, rules: [], not_yet: [], starts: [...MY_FILMS.starts], page: filmsOn ? MY_FILMS.pageOn : MY_FILMS.page, views: [], own_data: null, look: { ...LOOK_HELP } };
  const byId = new Map<string, DepartmentRow>();
  if (Array.isArray(rows)) for (const r of rows as DepartmentRow[]) { if (r && typeof r.id === "string" && !byId.has(r.id)) byId.set(r.id, r); }
  const working: HomeEntry[] = [], soon: HomeEntry[] = [];
  for (const id of HOME_ORDER) {
    const r = byId.get(id), w = HOME_WORDS[id];
    if (!r || !w) continue;
    const label = w.label;                                   // ONE name everywhere (Ryan 2026-11-13, Q601: Opportunity Map): the panel says its own word, whatever the database row still says
    if (r.status === "working" && w.page && PAGE.test(w.page)) working.push({ id, label, status: "working", line: w.line, rules: [...(w.rules ?? [])], not_yet: [...(w.notYet ?? [])], starts: [...(w.starts ?? [])], page: w.page, views: id === "data_films" ? VIEW_CHOICES.map((c) => ({ ...c })) : [], own_data: id === "data_films" ? { ...OWN_DATA } : null, look: null });
    else if (r.status === "soon") soon.push({ id, label, status: "soon", line: w.line, rules: [...(w.rules ?? [])], not_yet: [...(w.notYet ?? [])], starts: [], page: null, views: [], own_data: null, look: null });
  }
  out.push(...working, mine, ...soon);
  return out;
}

/** The result of open_ryagram_home: the words for a host with no panel, and the same list as data for the panel. */
export function homeView(rows: unknown, switches: unknown = []): HomeView {
  const deps = homeEntries(rows, switches);
  const works = deps.filter((d) => d.status === "working"), soon = deps.filter((d) => d.status === "soon");
  const text = ["Ryagram's departments for this person.",
    ...works.map((d) => `- ${d.label} (works today): ${d.line}${d.starts[0] ? ` To start: say "${d.starts[0]}"` : ""}`),
    ...(soon.length ? ["Coming soon (not built yet, nothing to start):", ...soon.map((d) => `- ${d.label}: ${d.line}${d.rules.length ? " " + d.rules.join(" ") : ""}${d.not_yet.length ? " " + d.not_yet.join(" ") : ""}`)] : []),
    "The panel below shows the same list with a button for each; the person can also just say what they want."].join("\n");
  return { text, data: { departments: deps, coming_soon: soon.map((d) => d.id), note: "Coming soon departments are shown for information only; there is nothing to start in them yet." } };
}

// ---------------------------------------------------------------------------------------------- the page
const STYLE = [
  THEME_TOKENS, THEME_BASE, THEME_TYPE, THEME_BUTTONS, THEME_BADGE, themePanel(".home", 720),
  ".home::before{content:\"\";position:absolute;inset:0;border-radius:inherit;background:radial-gradient(520px 200px at 20% -10%,rgba(255,138,61,.10),transparent 60%);pointer-events:none}",
  ".home>*{position:relative}", ".top{display:flex;align-items:center;gap:10px;margin:0 0 4px}",
  ".dept{margin:0 0 10px;padding:16px;border-radius:12px;border:1px solid var(--line);background:rgba(255,255,255,.03)}", ".dept.soon{background:transparent}",
  ".dept h3{display:flex;gap:8px;align-items:center;flex-wrap:wrap}",
  ".line{margin:2px 0;color:var(--ink-2)}", ".rule{margin:4px 0 0}", ".openfail{overflow-wrap:anywhere}",
  ".acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}",
  ".cap{margin:14px 0 6px;font:600 11px/1.3 var(--sans);letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}",
  ".chips{display:flex;flex-wrap:wrap;gap:8px}",
  "button.chip{padding:0 16px;font-size:13px}",
  "button.chip[aria-pressed=true]{background:rgba(255,138,61,.14);border-color:rgba(255,138,61,.55);color:var(--accent-2)}",
  ".picked{margin:8px 0 0;color:var(--ink-2);font-size:13px;min-height:1.3em}",
  ".own{margin-top:14px;padding-top:14px;border-top:1px solid var(--line)}", ".own h4{margin:0 0 2px;font:700 14px/1.3 var(--sans);color:var(--ink)}",
  ".example{margin:8px 0 0;padding:2px 0 2px 12px;border:0;border-left:3px solid #ff8a3d;color:var(--ink-2);min-width:0}", ".example p{margin:4px 0}",
  ".example .why{color:var(--muted);font-size:13px}", ".example .label{margin-bottom:0;font-size:12px;font-weight:650;letter-spacing:.04em;color:var(--accent-2)}",
  ".example .quote{font-style:italic;font-size:15px;overflow-wrap:anywhere}", ".example .diag,.example .hold{color:var(--muted);font-size:12px;overflow-wrap:anywhere}",
].join("");

const SCRIPT = [
  "(function(){",
  "var host=window.parent,pend={},nid=0,root=document.getElementById('home'),appUrl=document.body.getAttribute('data-app-url')||'';",
  "function post(m){m.jsonrpc='2.0';host.postMessage(m,'*');}",
  "function ask(method,params,done){var id=++nid;pend[id]=done;post({id:id,method:method,params:params});}",
  "function note(method,params){post({method:method,params:params});}",
  "var BAD=/[\\u0000-\\u001f\\u007f-\\u009f\\u202a-\\u202e\\u2066-\\u2069\\u200e\\u200f]/g;",
  "function clean(s,n){return String(s==null?'':s).replace(BAD,' ').slice(0,n||200);}",
  "var PAGE=/^#\\/[A-Za-z0-9_\\/-]{0,40}$/;",
  "function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}",
  "function btn(label,cls,fn){var b=el('button',cls||'',label);b.type='button';b.addEventListener('click',fn);return b;}",
  "var caps=null,Q1=String.fromCharCode(8220),Q2=String.fromCharCode(8221);",
  "function canSend(){return !(caps&&typeof caps==='object'&&!caps.message);}",
  "function refused(r){return !!(r&&(r.error||(r.result&&r.result.isError===true)));}",
  "function said(r){var e=r&&r.error;if(e&&typeof e==='object')return clean(e.message,120)+(e.code!=null?' ('+clean(e.code,12)+')':'');return 'it could not deliver the message';}",
  "function pick(x,q){try{var s=window.getSelection(),g=document.createRange();g.selectNodeContents(q);s.removeAllRanges();s.addRange(g);}catch(e){}}",
  "function copyLine(x,b,text){",
  " var q=x.querySelector('.said');",
  " function done(){b.textContent='Copied';}",
  " function hold(){var h=x.querySelector('.hold');if(!h){h=el('p','hold');x.insertBefore(h,x.querySelector('.diag'));}h.textContent='Press Ctrl+C (Cmd+C on a Mac) to copy it.';size();}",
  " function viaSelect(){pick(x,q);var ok=false;try{ok=document.execCommand('copy');}catch(e){}if(ok)done();else hold();}",
  " try{if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done,viaSelect);return;}}catch(e){}",
  " viaSelect();",
  "}",
  "function example(box,text,why,diag){",
  " var old=box.querySelector('.example');if(old)old.remove();",
  " var x=el('div','example'),q=el('p','quote'),w=el('span','said',text),b;",
  " x.appendChild(el('p','why',why));x.appendChild(el('p','label','Example:'));",
  " q.appendChild(document.createTextNode(Q1));q.appendChild(w);q.appendChild(document.createTextNode(Q2));x.appendChild(q);",
  " b=btn('Copy','quiet',function(){copyLine(x,b,text);});x.appendChild(b);",
  " if(diag)x.appendChild(el('p','diag',diag));",
  " box.appendChild(x);size();",
  "}",
  "function startLine(box,text){",
  " if(!canSend()){example(box,text,'Your chat app does not let this panel type for you.','');return;}",
  " function got(r,again){",
  "  if(!refused(r))return;",
  "  var e=r.error;",
  "  if(again&&e&&typeof e==='object'&&(e.code===-32602||/invalid|format/i.test(String(e.message||'')))){ask('ui/message',{role:'user',content:{type:'text',text:text}},function(r2){got(r2,false);});return;}",
  "  try{console.warn('ryagram-home: ui/message refused: '+JSON.stringify(r.error||r.result).slice(0,300));}catch(x){}",
  "  example(box,text,'Your chat app did not let this panel type for you.','The chat app answered: '+said(r));",
  " }",
  " ask('ui/message',{role:'user',content:[{type:'text',text:text}]},function(r){got(r,true);});",
  "}",
  // a host that will not open a link says so; the address is then given in words, once, to open by hand (the chat editor does the same)
  "function openFailed(url){var n=root.querySelector('.openfail');if(!n){n=el('p','hint openfail');n.setAttribute('role','alert');root.appendChild(n);}n.textContent='Your chat app did not open it. Open this address in your browser: '+url;size();}",
  "function openPage(page){if(appUrl&&PAGE.test(page||'')){ask('ui/open-link',{url:appUrl+page},function(r){if(refused(r))openFailed(appUrl+page);});}}",
  "function picker(box,d){",
  " var vs=Array.isArray(d.views)?d.views:[],say='',wrap=el('div','pick'),chips=el('div','chips'),shown=el('p','picked'),first=null;",
  " if(!vs.length)return {box:null,say:function(){return '';}};",
  " wrap.appendChild(el('p','cap','Show it on'));chips.setAttribute('role','group');chips.setAttribute('aria-label','Show it on');",
  " function choose(v,b){say=clean(v.say,120);shown.textContent=clean(v.line,160);var all=chips.childNodes;for(var k=0;k<all.length;k++)all[k].setAttribute('aria-pressed',all[k]===b?'true':'false');}",
  " for(var i=0;i<vs.length&&i<6;i++){(function(v){if(!v||typeof v!=='object')return;var b=btn(clean(v.label,24),'chip',function(){choose(v,b);});b.setAttribute('aria-pressed','false');chips.appendChild(b);if(!first){first=b;choose(v,b);}})(vs[i]);}",
  " wrap.appendChild(chips);wrap.appendChild(shown);",
  " return {box:wrap,say:function(){return say;}};",
  "}",
  "function own(box,o){",
  " var x=el('div','own');x.appendChild(el('h4','',clean(o.label,60)));x.appendChild(el('p','line',clean(o.line,300)));x.appendChild(el('p','rule',clean(o.note,200)));",
  " var acts=el('div','acts');",
  " if(typeof o.start==='string'&&o.start)acts.appendChild(btn(canSend()?'Ask in the chat':'Show what to say','',function(){startLine(box,clean(o.start,200));}));",
  " if(typeof o.page==='string'&&appUrl&&PAGE.test(o.page))acts.appendChild(btn(clean(o.label,40),'',function(){openPage(o.page);}));",
  " if(acts.childNodes.length)x.appendChild(acts);",
  " return x;",
  "}",
  "function dept(d){",
  " var box=el('section','dept'+(d.status==='soon'?' soon':'')),h=el('h3','',clean(d.label,60));",
  " if(d.status==='soon')h.appendChild(el('span','tag','Coming soon'));",
  " box.appendChild(h);box.appendChild(el('p','line',clean(d.line,400)));",
  " var rs=Array.isArray(d.rules)?d.rules:[],ns=Array.isArray(d.not_yet)?d.not_yet:[];",
  " for(var i=0;i<rs.length&&i<4;i++)box.appendChild(el('p','rule',clean(rs[i],240)));",
  " for(var j=0;j<ns.length&&j<2;j++)box.appendChild(el('p','rule',clean(ns[j],240)));",
  " if(d.status==='working'){",
  "  var acts=el('div','acts'),st=Array.isArray(d.starts)?d.starts:[],pk=picker(box,d);",
  "  if(pk.box)box.appendChild(pk.box);",
  "  if(st.length&&typeof st[0]==='string'){(function(t){acts.appendChild(btn(canSend()?'Start this in the chat':'Show what to say','primary',function(){var s=pk.say();startLine(box,s?t+' '+s:t);}));})(clean(st[0],200));}",
  "  if(typeof d.page==='string'&&appUrl&&PAGE.test(d.page)){(function(p){acts.appendChild(btn('Open on the site','quiet',function(){openPage(p);}));})(d.page);}",
  "  if(acts.childNodes.length)box.appendChild(acts);",
  "  if(d.own_data&&typeof d.own_data==='object')box.appendChild(own(box,d.own_data));",
  "  if(d.look&&typeof d.look==='object'&&typeof d.look.start==='string'){var lk=d.look;box.appendChild(el('p','cap',clean(lk.label,60)));box.appendChild(el('p','rule',clean(lk.line,200)));var la=el('div','acts');la.appendChild(btn(canSend()?'Ask in the chat':'Show what to say','',function(){startLine(box,clean(lk.start,200));}));box.appendChild(la);}",
  " }",
  " return box;",
  "}",
  "function paint(sc){",
  " var top=el('div','top');top.appendChild(el('h1','','Ryagram'));",
  " var kids=[top],ds=sc&&typeof sc==='object'&&Array.isArray(sc.departments)?sc.departments:null;",
  " if(!ds||!ds.length){kids.push(el('p','hint','Your Ryagram departments are listed in the conversation above.'));}",
  " else{",
  "  var w=[],s=[];for(var i=0;i<ds.length&&i<12;i++){var d=ds[i];if(!d||typeof d!=='object')continue;if(d.status==='working')w.push(d);else if(d.status==='soon')s.push(d);}",
  "  if(w.length){kids.push(el('h2','','Works today'));for(var a=0;a<w.length;a++)kids.push(dept(w[a]));}",
  "  if(s.length){kids.push(el('h2','','Coming soon'));for(var b=0;b<s.length;b++)kids.push(dept(s[b]));}",
  " }",
  " root.textContent='';for(var k=0;k<kids.length;k++)root.appendChild(kids[k]);size();",
  "}",
  "var last=0;",
  "function size(){var h=Math.ceil(document.documentElement.getBoundingClientRect().height);if(h&&h!==last){last=h;note('ui/notifications/size-changed',{width:Math.ceil(document.documentElement.getBoundingClientRect().width),height:h});}}",
  "window.addEventListener('message',function(ev){",
  " if(ev.source!==host)return;",
  " var m=ev.data;if(!m||typeof m!=='object'||m.jsonrpc!=='2.0')return;",
  " if(typeof m.method==='string'){",
  "  if(m.method==='ui/notifications/tool-result'){paint(m.params&&m.params.structuredContent);return;}",
  "  if(m.id!==undefined){if(m.method==='ui/resource-teardown'){post({id:m.id,result:{}});return;}post({id:m.id,error:{code:-32601,message:'Method not found'}});return;}",
  "  return;",
  " }",
  " if(m.id!==undefined&&pend[m.id]){var f=pend[m.id];delete pend[m.id];f(m);}",
  "});",
  "paint(null);",
  "if(typeof ResizeObserver==='function')new ResizeObserver(size).observe(document.body);",
  "ask('ui/initialize',{protocolVersion:'2026-01-26',appInfo:{name:'ryagram-home',version:'1'},appCapabilities:{availableDisplayModes:['inline']}},function(r){var c=r&&r.result&&r.result.hostCapabilities;caps=c&&typeof c==='object'?c:null;note('ui/notifications/initialized',{});size();});",
  "})();",
].join("\n");

const APP_URL = /^https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*(:\d{1,5})?(\/[A-Za-z0-9._~\/-]*)?$/;

/** The built page. `appUrl` is a config value (checked here, never request data); the pages it may open are fixed fragments checked again in the page. */
export function homeHtml(appUrl?: string): string {
  const link = appUrl && APP_URL.test(appUrl) ? appUrl : "";
  return "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">" +
    "<title>Ryagram home</title><style>" + STYLE + "</style></head><body data-app-url=\"" + link + "\">" +
    "<main class=\"home\" id=\"home\" aria-live=\"polite\"><div class=\"top\"><h1>Ryagram</h1></div><p class=\"hint\">Opening Ryagram...</p></main>" +
    "<script>" + SCRIPT + "</script></body></html>";
}

/** A short build id: a hash of the page made with no address, so the page's address changes whenever the page or its words do (a host that keeps pages by address never shows an old one). */
function buildId(): string {
  const s = homeHtml("") + JSON.stringify(HOME_WORDS) + JSON.stringify(MY_FILMS);
  let a = 0x811c9dc5, b = 0x01000193 ^ 0x5bd1e995;
  for (let i = 0; i < s.length; i++) { a = Math.imul(a ^ s.charCodeAt(i), 0x01000193) >>> 0; b = Math.imul(b + s.charCodeAt(i) + i, 0x85ebca6b) >>> 0; b = (b ^ (b >>> 13)) >>> 0; }      // unsigned: a signed b printed as '-45f...' and the address no longer matched its own shape (found by WEB-8's words change)
  return (a.toString(16).padStart(8, "0") + b.toString(16).padStart(8, "0")).slice(0, 12);
}
export const HOME_BUILD = buildId();
export const HOME_URI = "ui://ryagram/home-" + HOME_BUILD;
const HOME_ADDRESS = /^ui:\/\/ryagram\/home-[0-9a-f]{12}$/;
/** Any address of this shape (an earlier build a host still holds) is answered with the CURRENT page. */
export const isHomeUri = (u: unknown): boolean => typeof u === "string" && HOME_ADDRESS.test(u);
