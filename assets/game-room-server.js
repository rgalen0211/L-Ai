// GAMES 11-29 (Games v2, proposals/GAMES-V2-SERVER-ROOMS-CLIENT-1129.md): the page side of BUILDER's server rooms (L-Ai builder-games-rooms-1127, migration
// 20261127001000_game_rooms, proposals/BUILDER-GAMES-ROOMS-1127.md). Thin wrappers over client.rpc('game_room_*') that return the server's own answers, plus the
// server's code shape. Used only when the config switch gameRoomsServer is on (after Ryan's step 83 PASS); with it off nothing calls this file.
// Rules kept here (tests/game-room-server.test.mjs):
//   - the code is 12 letters and digits from 23456789ABCDEFGHJKMNPQRSTUVWXYZ (no I, L, O, 0 or 1), typed in any case with spaces or dashes (game_code_norm);
//   - a refused join is the server's {ok:false, problem, words} as it came; a host call that the server refuses becomes {ok:false, words: <its message>};
//   - the seat token is only ever passed through: never stored, logged or put in a message by this file (the caller keeps it in page memory);
//   - this file makes no request of its own besides client.rpc, and touches no storage.
(function () {
  const LETTERS = '23456789ABCDEFGHJKMNPQRSTUVWXYZ', CODE_LEN = 12;
  const CODE_RE = /^[2-9A-HJKMNP-Z]{12}$/;
  const PROBLEMS = ['code_letters', 'player', 'name', 'door', 'slow_down', 'wrong_code', 'removed', 'locked', 'full', 'name_taken'];
  const CANNOT = 'The game room did not answer. Check your connection and try again.';
  // what a typed code becomes before the server hashes it: capitals, no spaces or dashes (the server's game_code_norm: upper(regexp_replace(code, '[[:space:]-]', '', 'g')))
  const normCode = s => String(s == null ? '' : s).replace(/[\s-]/g, '').toUpperCase();
  const isCode = s => CODE_RE.test(normCode(s));
  const showCode = s => { const c = normCode(s); return c.length === CODE_LEN ? `${c.slice(0, 4)}-${c.slice(4, 8)}-${c.slice(8)}` : c; };
  async function call(client, name, params) {
    let r;
    try { r = await client.rpc(name, params); } catch (e) { return { ok: false, words: CANNOT }; }
    if (!r || r.error) return { ok: false, words: (r && r.error && r.error.message) || CANNOT };
    return { ok: true, data: r.data };
  }
  async function host(client, name, params) {
    const r = await call(client, name, params);
    if (!r.ok) return r;
    return Object.assign({ ok: true }, r.data && typeof r.data === 'object' ? r.data : {});
  }
  const open = (client, hostPub) => host(client, 'game_room_open', { p_host_key: String(hostPub || '') });
  const beat = (client, room) => host(client, 'game_room_beat', { p_room: room });
  const lock = (client, room, on) => host(client, 'game_room_lock', { p_room: room, p_locked: !!on });
  const seats = (client, room, n) => host(client, 'game_room_seats', { p_room: room, p_seats: n });
  const kick = (client, room, pid) => host(client, 'game_room_kick', { p_room: room, p_player_id: String(pid || '') });
  const allow = (client, room, pid) => host(client, 'game_room_allow', { p_room: room, p_player_id: String(pid || '') });
  const close = (client, room) => host(client, 'game_room_close', { p_room: room });
  // a phone's join: ALWAYS the server's {ok, problem, words, ...}; the seat token goes out only when the caller has one (a rejoin)
  async function join(client, o) {
    const params = { p_code: normCode(o && o.code), p_player_id: String((o && o.pid) || ''), p_name: String((o && o.name) || '') };
    if (o && o.seatToken) params.p_seat_token = String(o.seatToken);
    const r = await call(client, 'game_room_join', params);
    if (!r.ok) return { ok: false, problem: 'network', words: r.words };
    const d = r.data && typeof r.data === 'object' ? r.data : {};
    if (d.ok === true && typeof d.channel === 'string' && typeof d.host_key === 'string') return d;
    if (d.ok === false) return { ok: false, problem: PROBLEMS.includes(d.problem) ? d.problem : 'other', words: String(d.words || CANNOT) };
    return { ok: false, problem: 'other', words: CANNOT };
  }
  window.ryagramGameRoomServer = Object.freeze({ LETTERS, CODE_LEN, PROBLEMS, normCode, isCode, showCode, open, join, beat, lock, seats, kick, allow, close });
})();
