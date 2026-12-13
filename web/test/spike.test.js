// Unit tests for the pure helpers of web/spike/spike.js (M12).
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';

import { HexState } from '../hex.js';
import {
  compareCase,
  fixtureMatchesModel,
  markdownRow,
  midGameMoves,
  modelFile,
} from '../spike/spike.js';

const WEB = new URL('../', import.meta.url);

test('midGameMoves is a legal, non-terminal 6-move position with Black to move', () => {
  for (const n of [7, 9, 11]) {
    const s = HexState.fromMoves(n, false, midGameMoves(n));
    assert.equal(s.moves.length, 6);
    assert.equal(s.isTerminal(), false);
    assert.equal(s.toMove, 1);
  }
  assert.deepEqual(midGameMoves(7), [8, 9, 16, 15, 3, 21]);
});

test('compareCase passes within 1e-4 and fails on any element beyond it', () => {
  const c = { logits: [0.5, -1, 2], value: 0.1 };
  assert.deepEqual(compareCase(c, { logits: [0.5, -1, 2], value: 0.1 }).pass, true);
  const near = compareCase(c, { logits: [0.50005, -1, 2], value: 0.1 });
  assert.equal(near.pass, true);
  assert.ok(Math.abs(near.maxDiff - 5e-5) < 1e-9);
  const far = compareCase(c, { logits: [0.5, -1, 2.0002], value: 0.1 });
  assert.equal(far.pass, false);
  assert.ok(Math.abs(far.maxDiff - 2e-4) < 1e-9);
  assert.equal(compareCase(c, { logits: [0.5, -1, 2], value: 0.3 }).pass, false);
  assert.equal(compareCase(c, { logits: [0.5, -1], value: 0.1 }).pass, false);
  assert.equal(compareCase(c, { logits: [0.5, NaN, 2], value: 0.1 }).pass, false);
  assert.equal(compareCase(c, { logits: [0.5, -1, 2], value: NaN }).pass, false);
});

test('fixtureMatchesModel needs the loaded file name and size', () => {
  const f = { model_file: 'hex7_dev.onnx', n: 7 };
  assert.equal(fixtureMatchesModel(f, modelFile(7), 7), true);
  assert.equal(fixtureMatchesModel(f, modelFile(9), 9), false);
  assert.equal(fixtureMatchesModel(f, 'hex7_beginner_0123abcd.onnx', 7), false);
});

test('markdownRow formats one SPIKE.md table row', () => {
  assert.equal(
    markdownRow({ device: 'laptop', n: 7, what: 'move (empty)', sims: 64, ms: 812.4, move: '24 (d4)' }),
    '| laptop | 7x7 | move (empty) | 64 | 812 | 24 (d4) |',
  );
  assert.equal(
    markdownRow({ device: 'phone', n: 9, what: 'cold load', sims: null, ms: 1500, move: null }),
    '| phone | 9x9 | cold load |  | 1500 |  |',
  );
});

test('spike page files use only relative URLs', () => {
  for (const f of ['spike/index.html', 'spike/spike.js', 'worker.js']) {
    const src = readFileSync(new URL(f, WEB), 'utf8');
    assert.doesNotMatch(src, /(src|href)="\//, f);
    assert.doesNotMatch(src, /new URL\('\//, f);
    assert.doesNotMatch(src, /fetch\('\//, f);
  }
});

// The generated assets are checked when present (they are produced by
// scripts/make_spike_assets.py, which needs onnx/onnxruntime).
test('dev fixtures, when generated, name their model and hold the five cases', (t) => {
  for (const n of [7, 9, 11]) {
    const url = new URL(`spike/fixture_${n}.json`, WEB);
    if (!existsSync(url)) {
      t.diagnostic(`fixture_${n}.json not generated yet`);
      continue;
    }
    const f = JSON.parse(readFileSync(url, 'utf8'));
    assert.equal(f.model_file, modelFile(n));
    assert.equal(f.n, n);
    assert.deepEqual(f.cases.map((c) => c.name), ['empty_off', 'black_mid', 'white_mid', 'white_swap_turn', 'after_swap']);
    assert.ok(existsSync(new URL(`models/${modelFile(n)}`, WEB)), `models/${modelFile(n)}`);
  }
});
