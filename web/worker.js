// Search worker (SPEC §2.6; first version: M12). A module Web Worker that
// owns the onnxruntime-web session and runs MCTS off the main thread.
//
// Protocol (§2.6), every request carries a client-assigned integer `id`:
//   main -> worker: {type:"load", id, modelUrl, n}
//                   {type:"search", id, gameId, ply, n, swapRule, moves, sims, temperature, seed}
//                   {type:"cancel", id}                (id = the search to cancel)
//                   {type:"infer", id, n, swapRule, moves}   (M12 spike only; removed in M21)
//   worker -> main: {type:"loaded", id, n, ms}
//                   {type:"progress", id, gameId, ply, visits, q, sims}
//                   {type:"result", id, gameId, ply, action, visits, q, sims, ms, stopped}
//                   {type:"inferred", id, logits, value}  (spike only: raw outputs)
//                   {type:"error", id, message}        (id null: not tied to one request)
//
// All the logic lives in createWorkerHandler(deps), so node tests can import
// this file (no worker global is touched at import time) and drive it with a
// fake session. The worker bootstrap at the bottom only runs inside a real
// WorkerGlobalScope, and only then is onnxruntime-web imported.

import { HexState } from './hex.js';
import { MCTS, mulberry32, selectAction } from './mcts.js';

// The pinned onnxruntime-web release; must equal web/vendor/ort/VERSION and
// the literal version in the import path below (checked by web/test).
export const ORT_VERSION = '1.32.0';

// Load the vendored single-thread WASM build of onnxruntime-web.
export async function loadOrt() {
  const ort = await import('./vendor/ort/1.32.0/ort.wasm.min.mjs');
  ort.env.wasm.wasmPaths = new URL('./vendor/ort/1.32.0/', import.meta.url).href;
  ort.env.wasm.numThreads = 1;
  return ort;
}

export const C_PUCT = 1.5;

// Masked softmax over the canonical legal actions -> priors in REAL order.
// logits: canonical [n*n+1]; mask: Uint8Array canonical [n*n+1].
export function policyFromLogits(state, logits) {
  const mask = state.legalMask();
  const len = mask.length;
  if (logits.length !== len) {
    throw new Error(`policy_logits has length ${logits.length}, expected ${len}`);
  }
  let max = -Infinity;
  for (let a = 0; a < len; a++) {
    if (mask[a] && logits[a] > max) {
      max = logits[a];
    }
  }
  const canon = new Float64Array(len);
  let total = 0;
  for (let a = 0; a < len; a++) {
    if (mask[a]) {
      const e = Math.exp(logits[a] - max);
      canon[a] = e;
      total += e;
    }
  }
  if (!(total > 0) || !Number.isFinite(total)) {
    throw new Error('policy has no finite legal logits');
  }
  for (let a = 0; a < len; a++) {
    canon[a] /= total;
  }
  return Float64Array.from(state.decodePolicy(canon));
}

// deps:
//   post(msg)                    send a reply to the main thread
//   createSession(modelUrl)      -> Promise<session>; session.run({board: tensor})
//                                   -> Promise<{policy_logits: {data}, value: {data}}>,
//                                   session.release() -> Promise|undefined
//   makeTensor(Float32Array, dims) -> the session's input tensor
//   now()                        milliseconds (performance.now in the worker)
export function createWorkerHandler(deps) {
  const { post, createSession, makeTensor, now } = deps;

  let newestLoadId = null;
  let current = null; // {session, n, inflight, retired, released}
  let running = null; // {id, entry, stop}

  function maybeRelease(entry) {
    if (entry.retired && entry.inflight === 0 && !entry.released) {
      entry.released = true;
      Promise.resolve()
        .then(() => entry.session.release())
        .catch(() => {});
    }
  }

  // One forward pass on `entry`'s session (counted as in flight).
  async function run(entry, state) {
    if (entry.released) {
      throw new Error('session released');
    }
    const n = state.n;
    const board = makeTensor(state.encode(), [1, 4, n, n]);
    entry.inflight += 1;
    try {
      const out = await entry.session.run({ board });
      return { logits: out.policy_logits.data, value: Number(out.value.data[0]) };
    } finally {
      entry.inflight -= 1;
      maybeRelease(entry);
    }
  }

  function stopRunning() {
    if (running !== null) {
      running.stop = true;
      running = null;
    }
  }

  async function onLoad(msg) {
    const { id, modelUrl, n } = msg;
    newestLoadId = id;
    const t0 = now();
    let session;
    try {
      session = await createSession(modelUrl);
    } catch (e) {
      post({ type: 'error', id, message: String((e && e.message) || e) });
      return;
    }
    if (id !== newestLoadId) {
      Promise.resolve()
        .then(() => session.release())
        .catch(() => {});
      post({ type: 'error', id, message: 'superseded' });
      return;
    }
    const old = current;
    current = { session, n, inflight: 0, retired: false, released: false };
    if (old !== null) {
      if (running !== null && running.entry === old) {
        stopRunning();
      }
      old.retired = true;
      maybeRelease(old);
    }
    post({ type: 'loaded', id, n, ms: now() - t0 });
  }

  // Shared checks for search/infer; returns the session entry or null.
  function sessionFor(msg) {
    if (current === null) {
      post({ type: 'error', id: msg.id, message: 'no model' });
      return null;
    }
    if (msg.n !== current.n) {
      post({ type: 'error', id: msg.id, message: 'size mismatch' });
      return null;
    }
    return current;
  }

  async function onSearch(msg) {
    stopRunning();
    const { id, gameId, ply, n, swapRule, moves, sims, temperature, seed } = msg;
    const entry = sessionFor(msg);
    if (entry === null) {
      return;
    }
    const token = { id, entry, stop: false };
    running = token;
    const t0 = now();
    try {
      const state = HexState.fromMoves(n, swapRule, moves);
      const mcts = new MCTS(
        async (s) => {
          const { logits, value } = await run(entry, s);
          return { priors: policyFromLogits(s, logits), value };
        },
        { cPuct: C_PUCT },
      );
      const res = await mcts.search(state, sims, {
        shouldStop: () => token.stop,
        onProgress: ({ visits, q, sims: done }) => {
          if (!token.stop) {
            post({ type: 'progress', id, gameId, ply, visits: Array.from(visits), q, sims: done });
          }
        },
      });
      const stopped = res.stopped || token.stop;
      let done = 0;
      for (const v of res.visits) {
        done += v;
      }
      const action = stopped
        ? null
        : selectAction(res.visits, temperature, mulberry32(seed));
      post({
        type: 'result', id, gameId, ply, action,
        visits: Array.from(res.visits), q: res.q, sims: done, ms: now() - t0, stopped,
      });
    } catch (e) {
      if (token.stop) {
        // Stopped while its session was being retired: report it as stopped.
        post({
          type: 'result', id, gameId, ply, action: null,
          visits: new Array(n * n + 1).fill(0), q: 0, sims: 0, ms: now() - t0, stopped: true,
        });
      } else {
        post({ type: 'error', id, message: String((e && e.message) || e) });
      }
    } finally {
      if (running === token) {
        running = null;
      }
    }
  }

  function onCancel(msg) {
    if (running !== null && running.id === msg.id) {
      stopRunning();
    }
  }

  // Spike only (M12, removed in M21): the raw outputs for one position.
  async function onInfer(msg) {
    const { id, n, swapRule, moves } = msg;
    const entry = sessionFor(msg);
    if (entry === null) {
      return;
    }
    try {
      const state = HexState.fromMoves(n, swapRule, moves);
      const { logits, value } = await run(entry, state);
      post({ type: 'inferred', id, logits: Array.from(logits), value });
    } catch (e) {
      post({ type: 'error', id, message: String((e && e.message) || e) });
    }
  }

  function handle(msg) {
    switch (msg && msg.type) {
      case 'load':
        return onLoad(msg);
      case 'search':
        return onSearch(msg);
      case 'cancel':
        return onCancel(msg);
      case 'infer':
        return onInfer(msg);
      default: {
        const id = msg && Number.isInteger(msg.id) ? msg.id : null;
        post({ type: 'error', id, message: `unknown request type ${msg && msg.type}` });
        return undefined;
      }
    }
  }

  return { handle };
}

// ------------------------------------------------------------ worker bootstrap

function inWorker() {
  return (
    typeof WorkerGlobalScope !== 'undefined' &&
    typeof self !== 'undefined' &&
    self instanceof WorkerGlobalScope // eslint-disable-line no-undef
  );
}

if (inWorker()) {
  let ortModule = null; // set once ORT has loaded (before any session exists)
  const ortPromise = loadOrt().then((ort) => {
    ortModule = ort;
    return ort;
  });
  ortPromise.catch((e) =>
    self.postMessage({ type: 'error', id: null, message: `onnxruntime-web failed to load: ${e}` }),
  );
  const handler = createWorkerHandler({
    post: (msg) => self.postMessage(msg),
    createSession: async (modelUrl) => {
      const ort = await ortPromise;
      return ort.InferenceSession.create(modelUrl, { executionProviders: ['wasm'] });
    },
    // Only called after a session exists, so ortModule is set.
    makeTensor: (data, dims) => new ortModule.Tensor('float32', data, dims),
    now: () => performance.now(),
  });
  self.onmessage = (event) => {
    handler.handle(event.data);
  };
}
