// M12 throwaway browser spike: drives web/worker.js through the real
// Worker + onnxruntime-web WASM path, times cold load and whole moves, and
// checks raw ONNX outputs against fixture_<N>.json. Removed in M21.
//
// The model is loaded DIRECTLY from ../models/hex<N>_dev.onnx (never through
// the manifest). All URLs are relative to this module, so the page works
// under any subpath.
//
// The pure helpers are exported for node tests; nothing touches the DOM at
// import time.

export const TOLERANCE = 1e-4;
export const BENCH_SIMS = [64, 200, 400];

// The mid-game position: the (row, col) literals of hexaz.export's
// black_mid case (6 moves, Black to move), as actions on an n x n board.
const MID_MOVES = [[1, 1], [1, 2], [2, 2], [2, 1], [0, 3], [3, 0]];

export function midGameMoves(n) {
  return MID_MOVES.map(([r, c]) => r * n + c);
}

export function modelFile(n) {
  return `hex${n}_dev.onnx`;
}

// Compare one fixture case with an `inferred` reply: every logit and the
// value, raw, element by element. Returns {pass, maxDiff, reason}.
export function compareCase(fixtureCase, inferred, tol = TOLERANCE) {
  const want = fixtureCase.logits;
  const got = inferred.logits;
  if (!Array.isArray(got) || got.length !== want.length) {
    return { pass: false, maxDiff: Infinity, reason: `logits length ${got && got.length} != ${want.length}` };
  }
  let maxDiff = Math.abs(Number(inferred.value) - fixtureCase.value);
  if (!Number.isFinite(maxDiff)) {
    maxDiff = Infinity;
  }
  for (let i = 0; i < want.length; i++) {
    const d = Math.abs(Number(got[i]) - want[i]);
    if (!(d <= maxDiff)) {
      maxDiff = Number.isFinite(d) ? d : Infinity;
    }
  }
  const pass = maxDiff <= tol;
  return { pass, maxDiff, reason: pass ? '' : `max diff ${maxDiff} > ${tol}` };
}

// A fixture applies only to the model it was made from, at its size.
export function fixtureMatchesModel(fixture, loadedFile, n) {
  return fixture.model_file === loadedFile && fixture.n === n;
}

// One markdown table row for docs/SPIKE.md.
export function markdownRow({ device, n, what, sims, ms, move }) {
  const fmt = (x) => (x === null || x === undefined ? '' : String(x));
  return `| ${device} | ${n}x${n} | ${what} | ${fmt(sims)} | ${Math.round(ms)} | ${fmt(move)} |`;
}

// --------------------------------------------------------------- page logic

function describeMove(n, a) {
  if (a === null || a === undefined) {
    return '(none)';
  }
  if (a === n * n) {
    return 'SWAP';
  }
  const r = Math.floor(a / n);
  const c = a % n;
  return `${a} (${String.fromCharCode(97 + c)}${r + 1})`;
}

function initPage(doc) {
  const $ = (id) => doc.getElementById(id);
  const log = (text) => {
    $('log').textContent += `${text}\n`;
  };
  const device = `${navigator.userAgent} · cores ${navigator.hardwareConcurrency ?? '?'}`;
  $('env').textContent = device;
  const mdRows = [];

  let worker = null;
  let loaded = null; // {n, file}
  let nextId = 1;
  const pending = new Map();

  function request(msg) {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
      worker.postMessage({ ...msg, id });
    });
  }

  function onMessage(event) {
    const msg = event.data;
    if (msg.type === 'progress') {
      return;
    }
    if (msg.type === 'error' && msg.id === null) {
      log(`worker error: ${msg.message}`);
      for (const p of pending.values()) {
        p.reject(new Error(msg.message));
      }
      pending.clear();
      return;
    }
    const p = pending.get(msg.id);
    if (p === undefined) {
      return;
    }
    pending.delete(msg.id);
    if (msg.type === 'error') {
      p.reject(new Error(msg.message));
    } else {
      p.resolve(msg);
    }
  }

  function record(row) {
    const tr = doc.createElement('tr');
    for (const v of [`${row.n}x${row.n}`, row.what, row.sims ?? '', Math.round(row.ms), row.move ?? '']) {
      const td = doc.createElement('td');
      td.textContent = String(v);
      tr.appendChild(td);
    }
    $('results').tBodies[0].appendChild(tr);
    mdRows.push(markdownRow({ device, ...row }));
    $('md').value = mdRows.join('\n');
  }

  const size = () => Number($('size').value);
  const sims = () => Number($('sims').value);

  // A fresh Worker per load, so the time includes the worker start, the ORT
  // module + WASM fetch/compile and the session creation (a cold load).
  async function coldLoad(n) {
    if (worker !== null) {
      worker.terminate();
      for (const p of pending.values()) {
        p.reject(new Error('worker restarted'));
      }
      pending.clear();
    }
    loaded = null;
    $('loaded').textContent = 'loading…';
    const t0 = performance.now();
    worker = new Worker(new URL('../worker.js', import.meta.url), { type: 'module' });
    worker.onmessage = onMessage;
    worker.onerror = (e) => log(`worker error event: ${e.message}`);
    const file = modelFile(n);
    const modelUrl = new URL(`../models/${file}`, import.meta.url).href;
    const reply = await request({ type: 'load', modelUrl, n });
    const ms = performance.now() - t0;
    loaded = { n, file };
    $('loaded').textContent = `${file} loaded (cold ${Math.round(ms)} ms, session ${Math.round(reply.ms)} ms)`;
    record({ n, what: 'cold load', sims: null, ms, move: null });
  }

  async function ensureLoaded(n) {
    if (loaded === null || loaded.n !== n) {
      await coldLoad(n);
    }
  }

  async function move(n, moves, visits, what) {
    await ensureLoaded(n);
    const t0 = performance.now();
    const res = await request({
      type: 'search', gameId: 1, ply: moves.length, n, swapRule: false,
      moves, sims: visits, temperature: 0, seed: 0,
    });
    const ms = performance.now() - t0;
    const legal = res.action !== null && res.action < n * n && !moves.includes(res.action);
    record({ n, what, sims: visits, ms, move: `${describeMove(n, res.action)}${legal ? '' : ' ILLEGAL'}` });
    log(`${what} ${n}x${n} @${visits}: ${describeMove(n, res.action)} in ${Math.round(ms)} ms (q ${res.q.toFixed(3)}, worker ${Math.round(res.ms)} ms)`);
  }

  async function compare(n) {
    await ensureLoaded(n);
    const out = $('compare-out');
    out.textContent = '';
    const fixture = await (await fetch(new URL(`./fixture_${n}.json`, import.meta.url))).json();
    const lines = [];
    let allPass = true;
    if (!fixtureMatchesModel(fixture, loaded.file, n)) {
      allPass = false;
      lines.push(['model', false, `FAIL: fixture is for ${fixture.model_file} (n ${fixture.n}), loaded ${loaded.file}`]);
    }
    for (const c of fixture.cases) {
      const reply = await request({ type: 'infer', n, swapRule: c.swap_rule, moves: c.moves });
      const r = compareCase(c, reply);
      allPass = allPass && r.pass;
      lines.push([c.name, r.pass, `${r.pass ? 'PASS' : 'FAIL'} max diff ${r.maxDiff.toExponential(2)}`]);
    }
    for (const [name, pass, text] of lines) {
      const div = doc.createElement('div');
      div.innerHTML = `${name}: <span class="${pass ? 'pass' : 'fail'}"></span>`;
      div.lastChild.textContent = text;
      out.appendChild(div);
    }
    log(`compare ${n}x${n}: ${allPass ? 'ALL PASS' : 'FAIL'}`);
    mdRows.push(`<!-- compare ${n}x${n} on ${device}: ${lines.map(([nm, , t]) => `${nm} ${t}`).join('; ')} -->`);
    $('md').value = mdRows.join('\n');
  }

  async function bench(n) {
    await coldLoad(n);
    for (const visits of BENCH_SIMS) {
      await move(n, [], visits, 'move (empty)');
      await move(n, midGameMoves(n), visits, 'move (mid)');
    }
  }

  const guard = (fn) => async () => {
    try {
      await fn();
    } catch (e) {
      log(`error: ${e.message}`);
    }
  };
  $('load').onclick = guard(() => coldLoad(size()));
  $('move-empty').onclick = guard(() => move(size(), [], sims(), 'move (empty)'));
  $('move-mid').onclick = guard(() => move(size(), midGameMoves(size()), sims(), 'move (mid)'));
  $('compare').onclick = guard(() => compare(size()));
  $('bench').onclick = guard(() => bench(size()));
}

if (typeof document !== 'undefined' && document.getElementById('size')) {
  initPage(document);
}
