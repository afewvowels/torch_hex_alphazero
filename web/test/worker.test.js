// Unit tests for web/worker.js (M12 first version), driven through
// createWorkerHandler with a fake onnxruntime session: no Worker global, no
// WASM.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { HexState, swapAction } from '../hex.js';
import { MCTS } from '../mcts.js';
import { ORT_VERSION, createWorkerHandler, policyFromLogits } from '../worker.js';

const WEB = new URL('../', import.meta.url);

// A fake session. `logitsFor(board, n)` gives the raw canonical logits;
// value is fixed. With `manual`, each run() waits until release() of its
// gate is called (to hold a run in flight).
function fakeSession({ n, value = 0, logitsFor = null, manual = false } = {}) {
  const s = {
    n,
    runs: [],
    released: 0,
    gates: [],
    async run(feeds) {
      const board = feeds.board;
      s.runs.push(board);
      if (manual) {
        await new Promise((resolve) => s.gates.push(resolve));
      }
      const len = n * n + 1;
      const logits = logitsFor ? logitsFor(board.data, n) : new Float32Array(len);
      return { policy_logits: { data: Float32Array.from(logits) }, value: { data: Float32Array.of(value) } };
    },
    release() {
      s.released += 1;
    },
  };
  return s;
}

function harness(sessionsByUrl) {
  const posted = [];
  const loadGates = {};
  const handler = createWorkerHandler({
    post: (m) => posted.push(m),
    createSession: async (url) => {
      if (loadGates[url]) {
        await loadGates[url];
      }
      if (!(url in sessionsByUrl)) {
        throw new Error(`404 ${url}`);
      }
      return sessionsByUrl[url];
    },
    makeTensor: (data, dims) => ({ data, dims }),
    now: () => 0,
  });
  return { handler, posted, loadGates };
}

async function settle(rounds = 50) {
  for (let i = 0; i < rounds; i++) {
    await new Promise((r) => setTimeout(r, 0));
  }
}

async function waitFor(pred, rounds = 2000) {
  for (let i = 0; i < rounds; i++) {
    if (pred()) {
      return;
    }
    await new Promise((r) => setTimeout(r, 0));
  }
  throw new Error('condition not reached');
}

const byId = (posted, id) => posted.filter((m) => m.id === id);

// --- policyFromLogits ------------------------------------------------------

test('policyFromLogits masks illegal canonical logits and maps to real order', () => {
  // 2x2, swap rule on, Black played 1 = (0,1); White to move, swap available.
  // Canonical view is the transpose: real (0,1) is canonical (1,0) = 2.
  const s = HexState.fromMoves(2, true, [1]);
  // canonical logits: [c0, c1, c2 (occupied), c3, swap]
  const logits = [0, Math.log(2), 100, Math.log(3), Math.log(4)];
  const p = policyFromLogits(s, logits);
  assert.ok(p instanceof Float64Array);
  // legal canonical: 0,1,3,swap with weights 1,2,3,4 (total 10).
  // real a = canonical toCanonicalAction(a): real 0->0, real 1->2, real 2->1, real 3->3.
  const want = [1 / 10, 0, 2 / 10, 3 / 10, 4 / 10];
  for (let a = 0; a < 5; a++) {
    assert.ok(Math.abs(p[a] - want[a]) < 1e-12, `action ${a}: ${p[a]} vs ${want[a]}`);
  }
});

test('policyFromLogits rejects a wrong-length policy', () => {
  assert.throws(() => policyFromLogits(new HexState(3), [0, 0, 0]));
});

// --- pinned ORT version ----------------------------------------------------

test('worker.js imports the ORT version written in web/vendor/ort/VERSION, literally', () => {
  const version = readFileSync(new URL('vendor/ort/VERSION', WEB), 'utf8').trim();
  assert.equal(ORT_VERSION, version);
  const src = readFileSync(new URL('worker.js', WEB), 'utf8');
  const paths = [...src.matchAll(/\.\/vendor\/ort\/([^/'"]+)\//g)].map((m) => m[1]);
  assert.ok(paths.length >= 2, 'import path and wasmPaths');
  assert.deepEqual(new Set(paths), new Set([version]));
  assert.match(src, /numThreads = 1/);
});

// --- load / search / infer -------------------------------------------------

test('load replies loaded with n; search without a model or at the wrong size errors', async () => {
  const { handler, posted } = harness({ m7: fakeSession({ n: 7 }) });
  await handler.handle({ type: 'search', id: 1, gameId: 1, ply: 0, n: 7, swapRule: false, moves: [], sims: 4, temperature: 0, seed: 0 });
  assert.deepEqual(byId(posted, 1), [{ type: 'error', id: 1, message: 'no model' }]);
  await handler.handle({ type: 'load', id: 2, modelUrl: 'm7', n: 7 });
  assert.deepEqual(byId(posted, 2), [{ type: 'loaded', id: 2, n: 7, ms: 0 }]);
  await handler.handle({ type: 'search', id: 3, gameId: 1, ply: 0, n: 9, swapRule: false, moves: [], sims: 4, temperature: 0, seed: 0 });
  assert.deepEqual(byId(posted, 3), [{ type: 'error', id: 3, message: 'size mismatch' }]);
  await handler.handle({ type: 'load', id: 4, modelUrl: 'missing', n: 7 });
  assert.equal(byId(posted, 4)[0].type, 'error');
});

test('search runs MCTS on the net evaluator and picks the argmax at temperature 0', async () => {
  const n = 3;
  // Canonical logit = action index / 4, value 0.25.
  const logitsFor = () => Array.from({ length: n * n + 1 }, (_, a) => a / 4);
  const sess = fakeSession({ n, value: 0.25, logitsFor });
  const { handler, posted } = harness({ m: sess });
  await handler.handle({ type: 'load', id: 1, modelUrl: 'm', n });
  const moves = [4]; // White to move, swap rule off
  await handler.handle({ type: 'search', id: 2, gameId: 7, ply: 1, n, swapRule: false, moves, sims: 40, temperature: 0, seed: 0 });
  const result = byId(posted, 2).find((m) => m.type === 'result');
  // Reference: the same search with an evaluator written out by hand.
  const ref = await new MCTS(async (s) => {
    const mask = s.legalMask();
    const w = Array.from(mask, (m, a) => (m ? Math.exp(a / 4) : 0));
    const tot = w.reduce((x, y) => x + y, 0);
    const real = new Float64Array(n * n + 1);
    for (let a = 0; a <= n * n; a++) {
      real[a] = w[s.toCanonicalAction(a)] / tot;
    }
    return { priors: real, value: 0.25 };
  }, { cPuct: 1.5 }).search(HexState.fromMoves(n, false, moves), 40);
  assert.equal(result.gameId, 7);
  assert.equal(result.ply, 1);
  assert.equal(result.stopped, false);
  assert.equal(result.sims, 40);
  assert.ok(Array.isArray(result.visits) && result.visits.length === n * n + 1);
  for (let a = 0; a <= n * n; a++) {
    assert.equal(result.visits[a], ref.visits[a], `visits[${a}]`);
  }
  assert.ok(Math.abs(result.q - ref.q) < 1e-12);
  let best = 0;
  for (let a = 1; a <= n * n; a++) {
    if (ref.visits[a] > ref.visits[best]) best = a;
  }
  assert.equal(result.action, best);
  assert.notEqual(result.action, 4);
  // Every forward pass saw a [1, 4, n, n] board.
  assert.ok(sess.runs.every((b) => b.dims.join() === `1,4,${n},${n}` && b.data.length === 4 * n * n));
});

test('infer returns the raw session outputs for fromMoves(...).encode()', async () => {
  const n = 4;
  const logitsFor = (board) => Array.from({ length: n * n + 1 }, (_, a) => board[a] * 10 + a);
  const sess = fakeSession({ n, value: -0.5, logitsFor });
  const { handler, posted } = harness({ m: sess });
  await handler.handle({ type: 'load', id: 1, modelUrl: 'm', n });
  const moves = [2, swapAction(n)];
  await handler.handle({ type: 'infer', id: 2, n, swapRule: true, moves });
  const [reply] = byId(posted, 2);
  assert.equal(reply.type, 'inferred');
  const enc = HexState.fromMoves(n, true, moves).encode();
  assert.deepEqual(Array.from(sess.runs[0].data), Array.from(enc));
  assert.deepEqual(reply.logits, Array.from({ length: n * n + 1 }, (_, a) => Math.fround(enc[a] * 10 + a)));
  assert.equal(reply.value, -0.5);
  assert.ok(Array.isArray(reply.logits));
});

test('an older load that finishes after a newer one is superseded and released', async () => {
  const a = fakeSession({ n: 5 });
  const b = fakeSession({ n: 7 });
  const { handler, posted, loadGates } = harness({ a, b });
  let openA;
  loadGates.a = new Promise((r) => {
    openA = r;
  });
  const pa = handler.handle({ type: 'load', id: 1, modelUrl: 'a', n: 5 });
  await handler.handle({ type: 'load', id: 2, modelUrl: 'b', n: 7 });
  openA();
  await pa;
  await settle();
  assert.deepEqual(byId(posted, 1), [{ type: 'error', id: 1, message: 'superseded' }]);
  assert.equal(a.released, 1);
  assert.equal(b.released, 0);
  await handler.handle({ type: 'infer', id: 3, n: 7, swapRule: false, moves: [] });
  assert.equal(byId(posted, 3)[0].type, 'inferred');
});

test('a new search stops the running one; a stopped search posts no progress after its result', async () => {
  const sess = fakeSession({ n: 5 });
  const { handler, posted } = harness({ m: sess });
  await handler.handle({ type: 'load', id: 1, modelUrl: 'm', n: 5 });
  const base = { type: 'search', gameId: 1, ply: 0, n: 5, swapRule: false, moves: [], temperature: 0, seed: 0 };
  const first = handler.handle({ ...base, id: 2, sims: 100000 });
  await waitFor(() => byId(posted, 2).some((m) => m.type === 'progress'));
  const second = handler.handle({ ...base, id: 3, sims: 32 });
  await Promise.all([first, second]);
  await settle();
  const msgs = byId(posted, 2);
  const resultAt = msgs.findIndex((m) => m.type === 'result');
  assert.equal(resultAt, msgs.length - 1, 'nothing after the result');
  assert.equal(msgs[resultAt].stopped, true);
  assert.ok(msgs[resultAt].sims < 100000);
  const r3 = byId(posted, 3).find((m) => m.type === 'result');
  assert.equal(r3.stopped, false);
  assert.equal(r3.sims, 32);
});

test('cancel stops only the named search', async () => {
  const { handler, posted } = harness({ m: fakeSession({ n: 5 }) });
  await handler.handle({ type: 'load', id: 1, modelUrl: 'm', n: 5 });
  const p = handler.handle({ type: 'search', id: 2, gameId: 1, ply: 0, n: 5, swapRule: false, moves: [], sims: 100000, temperature: 0, seed: 0 });
  await waitFor(() => byId(posted, 2).length > 0);
  handler.handle({ type: 'cancel', id: 99 });
  await settle(5);
  assert.ok(!byId(posted, 2).some((m) => m.type === 'result'));
  handler.handle({ type: 'cancel', id: 2 });
  await p;
  const result = byId(posted, 2).find((m) => m.type === 'result');
  assert.equal(result.stopped, true);
  assert.equal(result.action, null);
});

test('a newer load stops the search on the old session and releases it only after its run settles', async () => {
  const old = fakeSession({ n: 5, manual: true });
  const fresh = fakeSession({ n: 5 });
  const { handler, posted } = harness({ old, fresh });
  await handler.handle({ type: 'load', id: 1, modelUrl: 'old', n: 5 });
  const p = handler.handle({ type: 'search', id: 2, gameId: 1, ply: 0, n: 5, swapRule: false, moves: [], sims: 50, temperature: 0, seed: 0 });
  await waitFor(() => old.gates.length === 1); // the root evaluation is in flight
  await handler.handle({ type: 'load', id: 3, modelUrl: 'fresh', n: 5 });
  await settle(5);
  assert.equal(old.released, 0, 'not released while a run is in flight');
  old.gates.shift()();
  await p;
  await settle();
  assert.equal(old.released, 1);
  const result = byId(posted, 2).find((m) => m.type === 'result');
  assert.equal(result.stopped, true);
  assert.equal(old.runs.length, 1, 'no run on the retired session after the stop');
  assert.equal(fresh.released, 0);
});

test('unknown request types are reported', async () => {
  const { handler, posted } = harness({});
  handler.handle({ type: 'nope', id: 5 });
  handler.handle(null);
  assert.equal(posted[0].id, 5);
  assert.equal(posted[0].type, 'error');
  assert.equal(posted[1].id, null);
});
