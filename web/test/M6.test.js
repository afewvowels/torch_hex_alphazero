import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

import { HexState, swapAction } from '../hex.js';
import { MCTS, mulberry32, selectAction, stubEvaluate } from '../mcts.js';

const fixtureUrl = new URL('../../tests/fixtures/search.json', import.meta.url);
const sum = (values) => values.reduce((total, value) => total + value, 0);

function referenceStub(state) {
  const weights = new Float64Array(state.n ** 2 + 1);
  for (const action of state.legalActions()) {
    weights[action] = 1 + ((action * 7 + state.moves.length) % 5);
  }
  const total = sum(weights);
  const weightedMoves = state.moves.reduce((total, move, i) => total + (i + 1) * move, 0);
  return {
    priors: weights.map((weight) => weight / total),
    value: ((weightedMoves % 9) - 4) / 4,
  };
}

// Each node keeps the value of every completed simulation that passed through
// it, from the node's perspective. A parent reads those values with the sign
// reversed when scoring its children.
function referenceSearch(state, sims, cPuct = 1.5) {
  function expand(position) {
    const { priors } = referenceStub(position);
    return position.legalActions().map((action) => ({
      action, prior: priors[action], values: [], children: null,
    }));
  }

  function visit(position, children) {
    const total = sum(children.map(({ values }) => values.length));
    let best;
    let bestScore = -Infinity;
    for (const child of children) {
      const count = child.values.length;
      const q = count === 0 ? 0 : -sum(child.values) / count;
      const score = q + cPuct * child.prior * Math.sqrt(total + 1) / (1 + count);
      if (score > bestScore) {
        best = child;
        bestScore = score;
      }
    }

    const next = position.play(best.action);
    let value;
    if (next.isTerminal()) {
      value = -1;
    } else if (best.children === null) {
      best.children = expand(next);
      value = referenceStub(next).value;
    } else {
      value = visit(next, best.children);
    }
    best.values.push(value);
    return -value;
  }

  const children = expand(state);
  let valueSum = 0;
  for (let i = 0; i < sims; i++) valueSum += visit(state, children);
  const visits = new Float64Array(state.n ** 2 + 1);
  for (const child of children) visits[child.action] = child.values.length;
  return { visits, q: valueSum / sims };
}

function assertSearch(actual, expected, label) {
  assert.ok(actual.visits instanceof Float64Array, label);
  assert.deepEqual([...actual.visits], [...expected.visits], label);
  assert.ok(Math.abs(actual.q - expected.q) <= 1e-12,
    `${label}: q=${actual.q}, expected ${expected.q}`);
}

test('every search.json case matches independent serial PUCT and JavaScript MCTS', async () => {
  const cases = JSON.parse(await readFile(fixtureUrl, 'utf8'));
  assert.ok(cases.length > 0);
  for (const entry of cases) {
    const state = HexState.fromMoves(entry.n, entry.swap_rule, entry.moves);
    assertSearch(referenceSearch(state, entry.sims, entry.c_puct), entry, entry.name);
    const result = await new MCTS(stubEvaluate, { cPuct: entry.c_puct })
      .search(state, entry.sims);
    assertSearch(result, entry, entry.name);
    assert.equal(result.stopped, false, entry.name);
  }
});

test('search.json covers deeper 3x3 and 4x4 searches and visits SWAP', async () => {
  const cases = JSON.parse(await readFile(fixtureUrl, 'utf8'));
  for (const n of [3, 4]) {
    assert.ok(cases.some((entry) => entry.n === n && entry.sims === 64),
      `missing a 64-simulation ${n}x${n} case`);
  }

  const deepSwapCases = cases.filter(({ swap_rule, sims }) =>
    swap_rule && (sims === 8 || sims === 64));
  assert.ok(deepSwapCases.some(({ moves }) => moves.length === 1),
    'missing a deeper case with SWAP available');
  assert.ok(deepSwapCases.some(({ n, moves }) => moves[1] === swapAction(n)),
    'missing a deeper post-SWAP case');
  assert.ok(deepSwapCases.some(({ n, moves, visits }) =>
    moves.length === 1 && visits[swapAction(n)] > 0),
    'a deeper swap-available case must actually visit SWAP');
});

test('stopping before simulation six returns five visits and progress at exact intervals', async () => {
  const state = new HexState(3, false);
  for (const [budget, progressEvery, stopAfter] of [
    [40, 2, 5],
    [8, 4, null],
    [9, 4, null],
    [3, 4, null],
    [17, undefined, null],
  ]) {
    let checks = 0;
    const reports = [];
    const result = await new MCTS(stubEvaluate, {}).search(state, budget, {
      progressEvery,
      shouldStop: () => ++checks > (stopAfter ?? budget),
      onProgress: ({ visits, q, sims }) => reports.push({ visits: Array.from(visits), q, sims }),
    });
    const completed = stopAfter ?? budget;
    const interval = progressEvery ?? 16;
    const expectedReports = Array.from({ length: Math.floor(completed / interval) }, (_, i) => {
      const sims = (i + 1) * interval;
      const { visits, q } = referenceSearch(state, sims);
      return { visits: Array.from(visits), q, sims };
    });
    assert.equal(result.stopped, stopAfter !== null);
    assert.equal(sum(result.visits), completed);
    assertSearch(result, referenceSearch(state, completed), 'final search result');
    assert.deepEqual(reports, expectedReports);
  }
});

test('search yields to a timer that requests cancellation', async () => {
  const state = new HexState(3, false);
  let stop = false;
  let timer;
  try {
    const result = await new MCTS(stubEvaluate, {}).search(state, 40, {
      progressEvery: 5,
      yieldEvery: 2,
      shouldStop: () => stop,
      onProgress: () => {
        timer ??= setTimeout(() => { stop = true; }, 0);
      },
    });
    assert.equal(result.stopped, true);
    const completed = sum(result.visits);
    assert.ok(completed >= 5 && completed <= 6, `completed ${completed} simulations`);
    assertSearch(result, referenceSearch(state, completed), 'timer-cancelled result');
  } finally {
    clearTimeout(timer);
  }
});

test('async evaluator drives real-order SWAP descent and alternating backup', async () => {
  const swap = swapAction(3);
  const state = HexState.fromMoves(3, true, [2]);
  for (const [sims, q, expectedCalls] of [
    [1, -0.5, [[2], [2, swap]]],
    [2, 0, [[2], [2, swap], [2, swap, 0]]],
  ]) {
    const calls = [];
    const evaluate = async (position) => {
      calls.push([...position.moves]);
      const priors = new Float64Array(10);
      const atRoot = position.moves.length === 1;
      if (atRoot) {
        priors[swap] = 1;
      } else {
        const actions = position.legalActions();
        for (const action of actions) priors[action] = 1 / actions.length;
      }
      return { priors, value: atRoot ? 0.75 : 0.5 };
    };
    // The first leaf contributes -0.5 at the root. At depth two it
    // contributes +0.5. Equal post-swap priors select the lowest legal cell.
    const visits = new Float64Array(10);
    visits[swap] = sims;
    assertSearch(await new MCTS(evaluate, {}).search(state, sims), { visits, q }, 'SWAP backup');
    assert.deepEqual(calls, expectedCalls);
  }
});

test('stubEvaluate returns real-order priors and values before and after SWAP', async () => {
  for (const [moves, weights, total, expectedValue] of [
    [[2], [2, 4, 0, 3, 5, 2, 4, 1, 3, 5], 29, -0.5],
    [[2, 9], [3, 5, 2, 4, 1, 3, 0, 2, 4, 0], 24, -0.5],
    [[2, 9, 1], [4, 0, 3, 5, 2, 4, 0, 3, 5, 0], 26, 0.25],
  ]) {
    const { priors, value } = await stubEvaluate(HexState.fromMoves(3, true, moves));
    assert.ok(priors instanceof Float64Array);
    assert.equal(priors.length, weights.length);
    for (const [action, weight] of weights.entries()) {
      if (weight === 0) {
        assert.equal(priors[action], 0, `illegal action ${action}`);
      } else {
        assert.ok(Math.abs(priors[action] - weight / total) <= 1e-15, `action ${action}`);
      }
    }
    assert.equal(value, expectedValue);
  }
});

test('action selection breaks argmax ties and samples only visited actions by weight', () => {
  for (const [visits, expected] of [
    [[1, 5, 2, 5, 0], 1],
    [[5, 5], 0],
    [[0, 0, 3], 2],
  ]) {
    assert.equal(selectAction(Float64Array.from(visits), 0, mulberry32(1)), expected);
  }

  for (const [temperature, visits, probabilities] of [
    [1, [0, 10, 30, 0, 60], [0, 0.1, 0.3, 0, 0.6]],
    [0.5, [0, 1, 3, 0], [0, 0.1, 0.9, 0]],
  ]) {
    const rng = mulberry32(99);
    const counts = visits.map(() => 0);
    const weights = Float64Array.from(visits);
    const draws = 4096;
    for (let i = 0; i < draws; i++) {
      const action = selectAction(weights, temperature, rng);
      assert.ok(Number.isInteger(action) && visits[action] > 0, `invalid action ${action}`);
      counts[action]++;
    }
    for (const [action, probability] of probabilities.entries()) {
      assert.ok(Math.abs(counts[action] / draws - probability) <= 0.04,
        `temperature ${temperature}, action ${action}: ${counts[action]} draws`);
    }
  }
});

test('mulberry32 produces the standard seeded sequence', () => {
  for (const [seed, expected] of [
    [0, [0.26642920868471265, 0.0003297457005828619, 0.2232720274478197]],
    [12345, [0.9797282677609473, 0.3067522644996643, 0.484205421525985]],
  ]) {
    const rng = mulberry32(seed);
    assert.deepEqual(expected.map(() => rng()), expected);
  }
});
