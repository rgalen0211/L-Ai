// WEB 12-06 (Ryan's 11:50 line: home page refresh for the Beta). The tiles row on /ryagram/: Karaoke, Game night, Data films, each a real picture, one plain line, an honest label.
// All words are FOR RYAN'S YES. Karaoke and Game night join when their real stills land (GEO's/WORKER's/GAMES' files); until then only the tiles that have a real picture are on the page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'ryagram', 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const section = (html.match(/<section id="beta"[\s\S]*?<\/section>/) || [''])[0];
const tiles = [...section.matchAll(/<article class="rg-tile"[^>]*>([\s\S]*?)<\/article>/g)].map(m => m[1]);
const KNOWN = { 'Data films': null, 'Compilations': ['Beta'], 'Game night': ['Beta'], 'Karaoke': ['Beta'], 'Perfect City': ['Coming soon'], 'Forecasts': ['Coming soon'] };   // a feature that is off or not in the installer yet must carry a label

test('the tiles section exists, comes before the finished films, and has only known tiles', () => {
  assert.ok(section, 'no #beta section');
  assert.ok(html.indexOf('id="beta"') < html.indexOf('id="films"'));
  assert.ok(tiles.length >= 1 && tiles.length <= 6);
  for (const t of tiles) assert.ok(Object.keys(KNOWN).includes((t.match(/<h3>([^<]*)<\/h3>/) || [])[1]), 'unknown tile');
});

function tileProblems(t) {
  const bad = [];
  const title = (t.match(/<h3>([^<]*)<\/h3>/) || [])[1];
  if (!Object.keys(KNOWN).includes(title)) return ['unknown or missing title'];
  const img = t.match(/<img src="(\/assets\/[^"?]+)(?:\?v=[0-9a-z]+)?" width="(\d+)" height="(\d+)" loading="lazy" alt="([^"]+)">/);
  const vid = t.match(/<video class="rg-loop rg-tile-loop" muted loop playsinline preload="none" poster="(\/assets\/[^"?]+)" width="960" height="540" data-name="[^"]+" aria-label="[^"]{40,}"><source src="(\/assets\/[^"]+\.mp4)" type="video\/mp4"><\/video>/);
  if (!img && vid) { for (const f of vid.slice(1)) if (!fs.existsSync(path.join(root, f.slice(1)))) bad.push(`${title}: ${f} is missing`); }
  else if (!img) bad.push(`${title}: picture markup`);
  else {
    const f = path.join(root, img[1].slice(1));
    if (!fs.existsSync(f)) bad.push(`${title}: ${img[1]} is missing`);
    else if (fs.statSync(f).size > 200 * 1024) bad.push(`${title}: picture is over 200 KB`);
    if (!(Number(img[2]) >= 640 && Number(img[3]) >= 360)) bad.push(`${title}: size attributes`);
  }
  if ((t.match(/<p>/g) || []).length !== 1) bad.push(`${title}: one plain line`);
  const label = (t.match(/<p class="rg-tag">([^<]*)<\/p>/) || [])[1] || null;
  const need = KNOWN[title];
  if (need ? !need.includes(label) : label !== null) bad.push(`${title}: wrong label ${label}`);
  return bad;
}

test('every tile has a real picture (file present, size attributes, alt, lazy), one plain line, and the right label', () => {
  for (const t of tiles) assert.deepEqual(tileProblems(t), []);
});

test('the words: no dashes, no "AI", no old brand, no copyrighted names, no outside links, only the account link', () => {
  assert.ok(!/—|–/.test(section));
  assert.ok(!/L['’]Ai|Ryan|uselai/.test(section));
  assert.ok(!/\b(Disney|Spotify|Netflix|YouTube|Marvel|Taylor Swift|Beatles)\b/i.test(section));
  const hrefs = [...section.matchAll(/href="([^"]*)"/g)].map(m => m[1]);
  for (const h of hrefs) assert.ok(h === '/app/#/create-account' || h === 'https://youtu.be/UC4j77KYVQ8', h);   // the account link, and the lead tile's "Watch the full film"
});

test('the stylesheet has the tiles rules and the page asks for its new stamp; a phone gets one column, a wide screen three', () => {
  const css = fs.readFileSync(path.join(root, 'assets', 'ryagram.css'), 'utf8');
  assert.match(css, /\.rg-tiles\{display:grid;gap:22px/);
  assert.match(css, /@media\(min-width:900px\)\{\.rg-tiles\{grid-template-columns:repeat\(3,1fr\)/);
  assert.match(css, /\.rg-tile a\{[^}]*min-height:44px/);
  assert.match(html, /ryagram\.css\?v=20261206tl1/);
});

test('MUST-FAIL: a Karaoke tile with no label, a tile whose picture file is missing, a tile with two lines, and a label on Data films are caught', () => {
  const img = '<img src="/assets/ryagram-loop-obesity.jpg" width="960" height="540" loading="lazy" alt="x">';
  assert.deepEqual(tileProblems(`${img}<h3>Karaoke</h3><p>One.</p>`), ['Karaoke: wrong label null']);
  assert.deepEqual(tileProblems(`<img src="/assets/no-such-still.jpg" width="960" height="540" loading="lazy" alt="x"><h3>Game night</h3><p class="rg-tag">Beta</p><p>One.</p>`), ['Game night: /assets/no-such-still.jpg is missing']);
  assert.deepEqual(tileProblems(`${img}<h3>Data films</h3><p>One.</p><p>Two.</p>`), ['Data films: one plain line']);
  assert.deepEqual(tileProblems(`${img}<h3>Data films</h3><p class="rg-tag">Beta</p><p>One.</p>`), ['Data films: wrong label Beta']);
  assert.deepEqual(tileProblems(`${img}<h3>Karaoke</h3><p class="rg-tag">Beta</p><p>One.</p>`), []);
  assert.deepEqual(tileProblems(`${img}<h3>Perfect City</h3><p class="rg-tag">Beta</p><p>One.</p>`), ['Perfect City: wrong label Beta']);
});

test('the top bar names every department a visitor can use or look forward to, each link lands on its tile, and the page carries the AI line and "Ask us"', () => {
  const nav = (html.match(/<nav class="rg-depts"[^>]*>([\s\S]*?)<\/nav>/) || [])[1] || '';
  const links = [...nav.matchAll(/<a href="#([^"]+)">([^<]+)<\/a>/g)].map(m => [m[1], m[2]]);
  assert.deepEqual(links.map(l => l[1]), ['Data films', 'Compilations', 'Game night', 'Karaoke', 'Coming soon']);
  for (const [id] of links) assert.ok(html.includes(`id="${id}"`), `no tile ${id}`);
  assert.match(html, /<h3>Ask<\/h3><p>Ask us the question you want data to answer\.<\/p>/);
  assert.ok(!/Tell us the question/.test(html));
  assert.match(html, /<p class="rg-ai-line"><strong>Or just ask your AI\.<\/strong> Connect Ryagram to Claude or ChatGPT and make films by talking\./);
  const css = fs.readFileSync(path.join(root, 'assets', 'ryagram.css'), 'utf8');
  assert.match(css, /\.rg-brand\{display:flex;align-items:center;/, 'the logo is centred on the word, not on its baseline');
});
