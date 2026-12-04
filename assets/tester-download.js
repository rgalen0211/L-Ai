// The tester download page (/download/, branch only; WEB 11-28). It fills the file record (name, size, SHA-256) from the SAME record the Account card uses (assets/windows-release.js, window.ryagramWindowsApp),
// but only when that record is a setup exe (Ryagram-Setup-<version>.exe) with a 64-hex SHA-256. Anything else leaves the page's words "shown here when the file is ready". It never invents a number.
// THE DOOR: while TESTER_PAGE_DOOR is false the button stays closed and the page holds no link to an exe (12-03: it is now true). Even when it is true the page opens a link only for a record whose address is a plain https link
// (a record that points at the invite-only app-download function needs a signed-in session, which this page does not have, so it stays closed). Flip it only with Ryan's yes, once the file is hosted.
(function () {
  'use strict';
  if (typeof document === 'undefined') return;
  const TESTER_PAGE_DOOR = true;      // 12-03 (launch, FOR RYAN'S YES): the file is hosted (R2 PASS 22:05). Undo: false.
  const SETUP_NAME = /^Ryagram-Setup-[A-Za-z0-9._-]+\.exe$/;
  const FN = /^https:\/\/[a-z0-9-]+\.supabase\.co\/functions\/v1\/app-download$/;
  const rel = window.ryagramWindowsApp;
  const ok = !!rel && typeof rel.fileName === 'string' && SETUP_NAME.test(rel.fileName) && typeof rel.sha256 === 'string' && /^[0-9a-f]{64}$/.test(rel.sha256);
  const cell = key => document.querySelector(`[data-record="${key}"]`);
  const code = text => { const c = document.createElement('code'); c.textContent = text; return c; };
  if (ok) {
    const file = cell('file'); if (file) file.replaceChildren(code(rel.fileName));
    const size = cell('size'); if (size && Number.isInteger(rel.sizeBytes) && rel.sizeBytes > 0) size.textContent = `${(rel.sizeBytes / 1048576).toFixed(1)} MB (${String(rel.sizeBytes).replace(/\B(?=(\d{3})+(?!\d))/g, ',')} bytes)`;
    else if (size && Number.isFinite(rel.sizeMb) && rel.sizeMb > 0) size.textContent = `about ${rel.sizeMb} MB.`;
    const sha = cell('sha256'); if (sha) sha.replaceChildren(code(rel.sha256));
    const line = cell('hashline'); if (line) line.textContent = `Get-FileHash ${rel.fileName} -Algorithm SHA256`;
  } else {
    for (const dd of document.querySelectorAll('.td-facts dd')) dd.setAttribute('data-filled', 'no');
  }
  if (TESTER_PAGE_DOOR === true && ok && typeof rel.url === 'string' && /^https:\/\/[^\s]+$/.test(rel.url) && !FN.test(rel.url)) {
    const box = document.getElementById('td-button');
    const closed = document.getElementById('td-closed');
    if (box) {
      const a = document.createElement('a');
      a.className = 'rg-btn'; a.href = rel.url; a.rel = 'noopener'; a.setAttribute('download', rel.fileName); a.textContent = 'Download Ryagram for Windows';
      box.replaceChildren(a);
    }
    if (closed) closed.remove();
    document.querySelector('main').setAttribute('data-tester-download', 'open');
  }
})();
