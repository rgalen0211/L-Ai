// The REAL connector code (dispatch, the two Community tools, connect/db.ts) with its database calls answered by the caller over stdin/stdout, one JSON per line.
// supabase/tests/test_connect_community_1221.py runs each statement on a local Postgres AS connect_runner. Nothing here talks to a network.
//   in : {"tool": "community_feed", "args": {}}      out: {"q": sql, "p": params} (zero or more), then {"done": toolResult}
//   in : {"r": value} or {"err": "sqlstate"}         (the answer to the last {"q"})
import { createInterface } from 'node:readline';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../../supabase/functions/connect-core/fake.ts';
import { ConnectDb } from '../../supabase/functions/connect/db.ts';

const lines = createInterface({ input: process.stdin })[Symbol.asyncIterator]();
const read = async () => { const n = await lines.next(); return n.done ? null : JSON.parse(n.value); };
const write = (o) => process.stdout.write(JSON.stringify(o) + '\n');

const db = new ConnectDb(async (q, p) => {
  write({ q, p });
  const a = await read();
  if (a.err) throw Object.assign(new Error('database text that must not reach the AI'), { code: a.err });
  return [{ r: a.r }];
}, 'https://ryagram.com/app/');

const world = new FakeWorld();                                   // only the gate (scope, rate, log): the DATA is the real database
world.addUser('u', 'u.invalid', 0);
world.invite('u', 'client-u', ['read']);
const principal = { tokenHash: 'h-u', userId: 'u', clientId: 'client-u' };
const compile = makeCompile(Ajv2020);

for (;;) {
  const cmd = await read();
  if (!cmd) break;
  const r = await callTool(cmd.tool, cmd.args ?? {}, principal, { data: db.data(principal), policy: world.policy(), deps: { compile } });
  write({ done: r });
}
