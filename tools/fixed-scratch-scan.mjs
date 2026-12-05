// Finds fixed D:/Ryagram-scratch/<folder> paths written into CODE in tests/ and tools/ (WORKER 12-04, CC1 22:47 refill (2), RENDERER's 22:13 sweep).
// A fixed folder there means any session that runs the file writes into (or reads, or deletes in) that folder, usually another session's own scratch.
// Only string literals count: comments are skipped, and so are Python docstrings (a triple-quoted string that is a whole statement on its own lines).
// Python and node files (.py .mjs .js .cjs .ts). The known list, tests/fixed-session-scratch-known.json, may only SHRINK: tests/no-fixed-session-scratch.test.mjs.
//
//   node tools/fixed-scratch-scan.mjs [root]        prints one line per file and folder with its count, as JSON
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const CODE_EXTS = ['.py', '.mjs', '.js', '.cjs', '.ts'];
export const SHELL_EXTS = ['.cmd', '.bat', '.ps1', '.sh'];          // RENDERER 23:08: read line by line, like the Ryagram guard (BUILDER 5fc1a7cd)
export const EXTS = [...CODE_EXTS, ...SHELL_EXTS];

// The lines of a .cmd/.bat/.ps1/.sh file that are code: rem, ::, # lines and PowerShell <# ... #> help blocks are left out.
export function shellLines(src) {
  const out = [];
  let inHelp = false;
  for (const line of src.split(/\r?\n/)) {
    const t = line.trim();
    if (inHelp) { if (t.includes('#>')) inHelp = false; continue; }
    if (t.startsWith('<#')) { if (!t.includes('#>')) inHelp = true; continue; }
    if (/^(rem\b|::|#|@rem\b)/i.test(t)) continue;
    out.push(line);
  }
  return out;
}
const SKIP_DIRS = new Set(['node_modules', '__pycache__', '.git']);
const HIT = /Ryagram-scratch(?:\\\\|\\|\/)+([A-Za-z0-9_.-]+)/g;

export function listFiles(root) {
  const out = [];
  for (const top of ['tests', 'tools']) {
    const walk = (dir) => {
      let ents;
      try { ents = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
      for (const e of ents) {
        if (e.isSymbolicLink()) continue;                        // never through a link (a junction may point anywhere)
        const p = path.join(dir, e.name);
        if (e.isDirectory()) {
          if (!SKIP_DIRS.has(e.name) && !e.name.startsWith('.mut')) walk(p);
        } else if (EXTS.includes(path.extname(e.name))) out.push(p);
      }
    };
    walk(path.join(root, top));
  }
  return out.sort();
}

// The string literals of a Python file, without comments and without statement strings (docstrings).
export function pyStrings(src) {
  const out = [];
  let i = 0;
  const n = src.length;
  while (i < n) {
    const c = src[i];
    if (c === '#') { while (i < n && src[i] !== '\n') i++; continue; }
    if (c === '"' || c === "'") {
      let p = i;                                                 // string prefix letters (r, b, f, u, rb, ...) just before the quote
      while (p > 0 && /[rRbBuUfF]/.test(src[p - 1]) && p > i - 2) p--;
      const triple = src.startsWith(c.repeat(3), i);
      const q = triple ? c.repeat(3) : c;
      const raw = /[rR]/.test(src.slice(p, i));
      let j = i + q.length;
      while (j < n) {
        if (!raw && src[j] === '\\') { j += 2; continue; }
        if (raw && src[j] === '\\' && j + 1 < n && src[j + 1] === c) { j += 2; continue; }
        if (src.startsWith(q, j)) break;
        if (!triple && src[j] === '\n') break;
        j++;
      }
      const body = src.slice(i + q.length, j);
      const end = Math.min(n, j + q.length);
      let statement = false;
      if (triple) {
        const lineStart = src.lastIndexOf('\n', p - 1) + 1;
        const lineEnd = src.indexOf('\n', end);
        const before = src.slice(lineStart, p);
        const after = src.slice(end, lineEnd < 0 ? n : lineEnd);
        statement = /^\s*$/.test(before) && /^\s*(#.*)?$/.test(after);
      }
      if (!statement) out.push(body);
      i = end;
      continue;
    }
    i++;
  }
  return out;
}

// The string literals of a JavaScript/TypeScript file ('...', "...", `...`), without // and /* */ comments.
export function jsStrings(src) {
  const out = [];
  let i = 0;
  const n = src.length;
  while (i < n) {
    const c = src[i];
    if (c === '/' && src[i + 1] === '/') { while (i < n && src[i] !== '\n') i++; continue; }
    if (c === '/' && src[i + 1] === '*') { const e = src.indexOf('*/', i + 2); i = e < 0 ? n : e + 2; continue; }
    if (c === '"' || c === "'" || c === '`') {
      let j = i + 1;
      while (j < n && src[j] !== c) {
        if (src[j] === '\\') j++;
        else if (c !== '`' && src[j] === '\n') break;
        j++;
      }
      out.push(src.slice(i + 1, j));
      i = j + 1;
      continue;
    }
    i++;
  }
  return out;
}

// { "tests/x.py:WEB": 3, ... } for every file under root/tests and root/tools.
export function scan(root) {
  const counts = {};
  for (const f of listFiles(root)) {
    let src;
    try { src = fs.readFileSync(f, 'utf8'); } catch { continue; }
    if (!src.includes('Ryagram-scratch')) continue;
    const ext = path.extname(f);
    const strings = ext === '.py' ? pyStrings(src) : SHELL_EXTS.includes(ext) ? shellLines(src) : jsStrings(src);
    const rel = path.relative(root, f).split(path.sep).join('/');
    for (const s of strings) {
      for (const m of s.matchAll(HIT)) {
        const key = `${rel}:${m[1]}`;
        counts[key] = (counts[key] || 0) + 1;
      }
    }
  }
  return counts;
}

// New hits (not listed, or more than listed) and stale entries (listed but fewer or gone: lower the list).
export function compare(counts, known) {
  const over = [];
  const stale = [];
  for (const [k, v] of Object.entries(counts)) {
    const allowed = known[k] ? known[k].count : 0;
    if (v > allowed) over.push(`${k} found ${v}, allowed ${allowed}`);
  }
  for (const [k, e] of Object.entries(known)) {
    const v = counts[k] || 0;
    if (v < e.count) stale.push(`${k} listed ${e.count}, found ${v}`);
  }
  return { over, stale };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = path.resolve(process.argv[2] || path.join(path.dirname(fileURLToPath(import.meta.url)), '..'));
  process.stdout.write(JSON.stringify(scan(root), null, 1) + '\n');
}
