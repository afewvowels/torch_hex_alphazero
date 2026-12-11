// Ordinary unit tests for web/mcts.js (BRIEF M6). The grader is
// web/test/M6.test.js; these are the implementer's own checks with
// hand-computed values (never the implementation's own output).
import assert from 'node:assert/strict';
import test from 'node:test';

import { HexState, swapAction } from '../hex.js';
import { MCTS, mulberry32, selectAction, stubEvaluate } from '../mcts.js';

// --- stubEvaluate, hand-computed -----------------------------------------

test('stubEvaluate: empty 2x2 weights [1,3,5,2]/11, value -1', async () => {
  const { priors, value } = await stubEvaluate(new HexState(2, false));
  assert.ok(priors instanceof Float64Array);
  assert.equal(priors.length, 5);
  // w[a] = 1 + ((7a + 0) % 5): a=0 -> 1, a=1 -> 3, a=2 -> 5, a=3 -> 2.
  for (const [a, w] of [1, 3, 5, 2, 0].entries()) {
    assert.ok(Math.abs(priors[a] - w / 11) <= 1e-15, `action ${a}`);
  }
  assert.equal(value, -1.0); // ((0 % 9) - 4) / 4
});

test('stubEvaluate: 3x3 swap-available and post-swap, hand-computed', async () => {
  // [2]: White to move, SWAP offered. w[a] = 1 + ((7a + 1) % 5) on the
  // legal actions; cell 2 is occupied, so its prior is exactly 0.
  const a = await stubEvaluate(HexState.fromMoves(3, true, [2]));
  const weightsA = [2, 4, 0, 3, 5, 2, 4, 1, 3, 5];
  for (const [action, w] of weightsA.entries()) {
    if (w === 0) {
      assert.equal(a.priors[action], 0, `illegal action ${action}`);
    } else {
      assert.ok(Math.abs(a.priors[action] - w / 29) <= 1e-15, `action ${action}`);
    }
  }
  assert.equal(a.value, -0.5); // ((1*2 % 9) - 4) / 4
  // [2, 9]: after the swap, Black to move, White stone at 6, no SWAP.
  const b = await stubEvaluate(HexState.fromMoves(3, true, [2, 9]));
  const weightsB = [3, 5, 2, 4, 1, 3, 0, 2, 4, 0];
  for (const [action, w] of weightsB.entries()) {
    if (w === 0) {
      assert.equal(b.priors[action], 0, `illegal action ${action}`);
    } else {
      assert.ok(Math.abs(b.priors[action] - w / 24) <= 1e-15, `action ${action}`);
    }
  }
  assert.equal(b.value, -0.5); // ((1*2 + 2*9) % 9 - 4) / 4 = (2 - 4) / 4
  // The legal priors sum to 1.
  let sum = 0;
  for (const p of a.priors) sum += p;
  assert.ok(Math.abs(sum - 1) <= 1e-12);
});

// --- mulberry32 properties -------------------------------------------------

test('mulberry32: deterministic per seed, draws in [0, 1)', () => {
  const rngA = mulberry32(42);
  const rngB = mulberry32(42);
  for (let i = 0; i < 1000; i++) {
    const x = rngA();
    assert.ok(x >= 0 && x < 1, `draw out of range: ${x}`);
    assert.equal(rngB(), x, 'the same seed must reproduce the same sequence');
  }
});

// --- the search itself, hand-traced ----------------------------------------

test('search: empty 2x2 at 1 and 2 sims, hand-traced', async () => {
  const state = new HexState(2, false);
  // Sim 1: every edge has N = 0, so the score is proportional to the stub
  // prior [1, 3, 5, 2]/11 -> action 2 (prior 5/11). The leaf [2] (White to
  // move) gets stub value ((1*2 % 9) - 4)/4 = -0.5; the root edge into it
  // takes +0.5. visits [0, 0, 1, 0, 0], q = 0.5.
  const r1 = await new MCTS(stubEvaluate, {}).search(state, 1);
  assert.deepEqual([...r1.visits], [0, 0, 1, 0, 0]);
  assert.equal(r1.q, 0.5);
  assert.equal(r1.stopped, false);

  // Sim 2: the root scores edge 2 at 0.5 + 1.5*(5/11)*sqrt(2)/2 ~ 0.982,
  // above every other edge (max ~0.289), so it descends 2 again. Inside
  // [2] the stub priors over legal [0, 1, 3] are [2, 4, 3]/9 with all
  // N = 0, so action 1 (prior 4/9) wins. The leaf [2, 1] has stub value
  // ((1*2 + 2*1) % 9 - 4)/4 = 0, which backs up as 0 through both edges.
  // Root: N[2] = 2, W[2] = 0.5 -> q = 0.25.
  const r2 = await new MCTS(stubEvaluate, {}).search(state, 2);
  assert.deepEqual([...r2.visits], [0, 0, 2, 0, 0]);
  assert.equal(r2.q, 0.25);
});

test('search: terminal root throws, zero sims is empty, state is not mutated', async () => {
  const terminal = HexState.fromMoves(3, false, [0, 7, 3, 8, 6]);
  assert.ok(terminal.isTerminal());
  await assert.rejects(() => new MCTS(stubEvaluate, {}).search(terminal, 8), /terminal/);

  const state = new HexState(3, true);
  const boardBefore = Array.from(state.board);
  const zero = await new MCTS(stubEvaluate, {}).search(state, 0);
  assert.deepEqual([...zero.visits], new Array(10).fill(0));
  assert.equal(zero.q, 0);
  assert.equal(zero.stopped, false);

  // A real search leaves the caller's state untouched (play returns new
  // states; the search must not write into the root's board/moves).
  const r = await new MCTS(stubEvaluate, {}).search(state, 8);
  assert.equal([...r.visits].reduce((s, v) => s + v, 0), 8);
  assert.deepEqual(Array.from(state.board), boardBefore);
  assert.deepEqual(state.moves, []);
  assert.equal(state.toMove, 1);
  assert.equal(state.winner, 0);
});

test('search: shouldStop before the first sim stops with zero visits', async () => {
  const state = new HexState(3, false);
  const result = await new MCTS(stubEvaluate, {}).search(state, 10, {
    shouldStop: () => true,
  });
  assert.equal(result.stopped, true);
  assert.deepEqual([...result.visits], new Array(10).fill(0));
  assert.equal(result.q, 0);
});

test('search: onProgress fires at the default interval of 16', async () => {
  const state = new HexState(3, false);
  const reports = [];
  await new MCTS(stubEvaluate, {}).search(state, 20, {
    onProgress: ({ visits, q, sims }) =>
      reports.push({ visits: Array.from(visits), q, sims }),
  });
  assert.equal(reports.length, 1); // floor(20 / 16)
  assert.equal(reports[0].sims, 16);
  assert.equal(reports[0].visits.reduce((s, v) => s + v, 0), 16);
});

// --- selectAction ------------------------------------------------------------

test('selectAction: ties go to the lowest index; bad inputs throw', () => {
  assert.equal(selectAction(Float64Array.from([2, 5, 5, 1]), 0, mulberry32(1)), 1);
  assert.equal(selectAction(Float64Array.from([0, 0, 0]), 0, mulberry32(1)), 0);
  assert.throws(() => selectAction(Float64Array.from([1, 2]), -1, mulberry32(1)), /temperature/);
  assert.throws(
    () => selectAction(Float64Array.from([0, 0, 0]), 1, mulberry32(1)),
    /at least one visit/,
  );
});

test('selectAction: sampling never lands on a zero-visit action', () => {
  // Deterministic draws: rng() = 0 lands on the first positive-weight
  // edge, rng() near 1 on the last one. Zero-weight edges are skipped.
  const visits = Float64Array.from([0, 0, 5, 0]);
  assert.equal(selectAction(visits, 1, () => 0), 2);
  assert.equal(selectAction(visits, 1, () => 0.999999), 2);
  const visits2 = Float64Array.from([3, 0, 0, 0, 7]);
  assert.equal(selectAction(visits2, 1, () => 0), 0);
  assert.equal(selectAction(visits2, 1, () => 0.999999), 4);
  // The same holds for every seed of the standard PRNG.
  for (let seed = 0; seed < 50; seed++) {
    const rng = mulberry32(seed);
    for (let i = 0; i < 200; i++) {
      const action = selectAction(visits2, 1, rng);
      assert.ok(visits2[action] > 0, `seed ${seed} picked zero-visit action ${action}`);
    }
  }
});

// --- the SWAP edge is a real edge -------------------------------------------

test('search: with the swap rule the SWAP edge is descended and backed up', async () => {
  // 3x3, rule on, Black opened on 2. A hand-built evaluator puts all root
  // prior on SWAP, so the one simulation descends the SWAP edge; the
  // post-swap leaf [2, 9] (Black to move) returns value 0.5, which backs
  // up as -0.5 on the root's SWAP edge.
  const swap = swapAction(3);
  const state = HexState.fromMoves(3, true, [2]);
  const seen = [];
  const evaluate = async (position) => {
    seen.push([...position.moves]);
    const priors = new Float64Array(10);
    if (position.moves.length === 1) {
      priors[swap] = 1; // all prior mass on SWAP at the root
      return { priors, value: 0 };
    }
    const actions = position.legalActions();
    for (const a of actions) priors[a] = 1 / actions.length;
    return { priors, value: 0.5 };
  };
  const result = await new MCTS(evaluate, {}).search(state, 1);
  assert.deepEqual(seen, [[2], [2, swap]]); // SWAP was actually played
  assert.equal(result.visits[swap], 1);
  assert.equal([...result.visits].reduce((s, v) => s + v, 0), 1);
  assert.equal(result.q, -0.5);
});