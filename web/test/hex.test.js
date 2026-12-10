// Ordinary unit tests for web/hex.js (the JS port of hexaz/game.py), per
// BRIEF §2.1 (ordinary tests live in web/test/<module>.test.js).
//
// The acceptance checks themselves are web/test/M4b.test.js (read-only).
// This file adds hand-worked positions and edge cases the fixture-driven
// grader does not cover: a hand-computed White win, the White-to-move
// canonical view with hand-derived planes/mask/maps, the diagonal swap,
// the rule planes, rot180 as an involution, constructor and action
// validation boundaries, decodePolicy length errors, and copy independence.
// Every expected value below is derived by hand from SPEC §2.3, never from
// the implementation's own output.

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  BLACK,
  WHITE,
  EMPTY,
  NEIGHBOR_OFFSETS,
  swapAction,
  rot180Action,
  HexState,
} from '../hex.js';

const flat = (arr) => Array.from(arr);

// --- hand-worked game: White wins on the anti-diagonal of a 3x3 -----------
//
// Moves (Black first): B(0,0)=0, W(0,2)=2, B(0,1)=1, W(1,1)=4, B(2,2)=8,
// W(2,0)=6. White's stones (0,2)-(1,1)-(2,0) are neighbours pairwise via
// offset (-1, 1), so White connects column 0 (seed (2,0)) to column 2
// ((0,2)) on the last move. Black never connects: its row-0 chain
// {(0,0),(0,1)} never reaches row 2, and (2,2) stays isolated.
const WHITE_WIN = [0, 2, 1, 4, 8, 6];

test('hand-worked 3x3 White win: per-move winners, board, terminal state', () => {
  let state = new HexState(3, false);
  const winners = [];
  for (const a of WHITE_WIN) {
    state = state.play(a);
    winners.push(state.winner);
  }
  assert.deepEqual(winners, [0, 0, 0, 0, 0, WHITE], 'winners after each move');
  assert.equal(state.winner, WHITE);
  assert.ok(state.isTerminal());
  assert.deepEqual(flat(state.board), [1, 1, -1, 0, -1, 0, -1, 0, 1], 'final board');
  assert.deepEqual(state.moves, WHITE_WIN, 'recorded moves');
  // The side to move flips even on the winning move: it is the loser.
  assert.equal(state.toMove, BLACK, 'Black is to move in the terminal state');
  assert.equal(state.terminalValue(), -1.0);
  assert.deepEqual(state.legalActions(), [], 'no legal actions when over');
  assert.equal(state.swapAvailable(), false);
  // fromMoves agrees with the step-by-step replay.
  const full = HexState.fromMoves(3, false, WHITE_WIN);
  assert.deepEqual(flat(full.board), flat(state.board));
  assert.equal(full.winner, state.winner);
});

test('hand-worked terminal encode: canonical planes and all-zero mask', () => {
  // Black is to move in the terminal state, so the canonical view is the
  // real board: plane 0 = Black at cells 0, 1, 8; plane 1 = White at 2, 4, 6;
  // planes 2/3 = 0 (rule off, nothing to swap).
  const state = HexState.fromMoves(3, false, WHITE_WIN);
  const planes = state.encode();
  assert.ok(planes instanceof Float32Array);
  assert.deepEqual(flat(planes), [
    1, 1, 0, 0, 0, 0, 0, 0, 1, // plane 0: Black stones
    0, 0, 1, 0, 1, 0, 1, 0, 0, // plane 1: White stones
    0, 0, 0, 0, 0, 0, 0, 0, 0, // plane 2: rule off
    0, 0, 0, 0, 0, 0, 0, 0, 0, // plane 3: swap not available
  ]);
  const mask = state.legalMask();
  assert.ok(mask instanceof Uint8Array);
  assert.deepEqual(flat(mask), new Array(10).fill(0), 'all-zero mask when terminal');
});

// --- hand-worked White-to-move canonical view ------------------------------
//
// After B(0,0)=0, W(0,2)=2, B(0,1)=1: White to move, rule off. The canonical
// view is the transpose with the roles swapped: White's stone at real (0,2)
// sits at canonical (2,0) = cell 6 in plane 0; Black's stones at real (0,0)
// and (0,1) sit at canonical (0,0) = 0 and (1,0) = 3 in plane 1.
const MID_MOVES = [0, 2, 1];

test('hand-worked White-to-move state: planes, mask and canonical maps', () => {
  const state = HexState.fromMoves(3, false, MID_MOVES);
  assert.equal(state.toMove, WHITE, 'sanity: White to move');

  assert.deepEqual(flat(state.encode()), [
    0, 0, 0, 0, 0, 0, 1, 0, 0, // plane 0: White at canonical (2, 0) = 6
    1, 0, 0, 1, 0, 0, 0, 0, 0, // plane 1: Black at canonical 0 and 3
    0, 0, 0, 0, 0, 0, 0, 0, 0, // plane 2: rule off
    0, 0, 0, 0, 0, 0, 0, 0, 0, // plane 3: swap not available
  ], 'canonical planes for White to move');

  // Real empty cells 3, 4, 5, 6, 7, 8 map to canonical 1, 4, 7, 2, 5, 8;
  // canonical 0, 3, 6 are the occupied real cells (0,0), (0,1), (0,2).
  assert.deepEqual(flat(state.legalMask()), [0, 1, 1, 0, 1, 1, 0, 1, 1, 0]);

  // The transpose map over every action, SWAP fixed.
  const expectedMap = [0, 3, 6, 1, 4, 7, 2, 5, 8, 9];
  for (let a = 0; a <= 9; a++) {
    assert.equal(state.toCanonicalAction(a), expectedMap[a], `toCanonicalAction(${a})`);
    assert.equal(state.fromCanonicalAction(a), expectedMap[a], `fromCanonicalAction(${a})`);
  }

  // decodePolicy with the identity vector: real[a] = canonical[toCanonical(a)]
  // = toCanonical(a) itself, i.e. the literal map above.
  const identity = [];
  for (let i = 0; i <= 9; i++) identity.push(i);
  assert.deepEqual(flat(state.decodePolicy(identity)), expectedMap);
  // A non-identity vector follows the same rule element by element.
  const vec = [];
  for (let i = 0; i <= 9; i++) vec.push((i * 3 + 1) % 7);
  const real = flat(state.decodePolicy(vec));
  for (let a = 0; a <= 9; a++) {
    assert.equal(real[a], vec[expectedMap[a]], `decodePolicy(${a})`);
  }
});

// --- the two swap geometries -----------------------------------------------

test('diagonal swap keeps the cell; off-diagonal swap moves the stone', () => {
  // Diagonal: Black at (1, 1) = cell 4. The swap removes it and places
  // White at (c, r) = (1, 1): the same cell.
  const diag = HexState.fromMoves(3, true, [4]).play(swapAction(3));
  assert.deepEqual(flat(diag.board), [0, 0, 0, 0, -1, 0, 0, 0, 0], 'diagonal swap board');
  assert.deepEqual(diag.moves, [4, swapAction(3)]);
  assert.equal(diag.toMove, BLACK, 'Black to move after the swap');
  assert.equal(diag.winner, EMPTY, 'a swap cannot end the game');
  assert.equal(diag.swapAvailable(), false, 'no swap after it was taken');
  assert.deepEqual(diag.legalActions(), [0, 1, 2, 3, 5, 6, 7, 8], 'cell 4 occupied, no SWAP');

  // Off-diagonal: Black at (0, 2) = cell 2; White lands at (2, 0) = cell 6.
  // Black to move, so the canonical view is the real board: plane 1 holds
  // White at cell 6, plane 2 is all ones (rule on), plane 3 all zeros.
  const off = HexState.fromMoves(3, true, [2, swapAction(3)]);
  assert.deepEqual(flat(off.board), [0, 0, 0, 0, 0, 0, -1, 0, 0], 'off-diagonal swap board');
  assert.deepEqual(flat(off.encode()), [
    0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 1, 0, 0,
    1, 1, 1, 1, 1, 1, 1, 1, 1,
    0, 0, 0, 0, 0, 0, 0, 0, 0,
  ]);
  // Black to move: every cell except 6 is legal; SWAP is not (two moves).
  assert.deepEqual(flat(off.legalMask()), [1, 1, 1, 1, 1, 1, 0, 1, 1, 0]);
});

test('rule planes follow the rule and the swap availability', () => {
  const emptyOff = new HexState(3, false).encode();
  assert.equal(flat(emptyOff)[2 * 9], 0, 'rule off: plane 2 all zero');
  assert.equal(flat(emptyOff)[3 * 9], 0, 'swap not available: plane 3 all zero');

  const emptyOn = new HexState(3, true).encode();
  for (let i = 0; i < 9; i++) {
    assert.equal(flat(emptyOn)[2 * 9 + i], 1, 'rule on: plane 2 all ones');
    assert.equal(flat(emptyOn)[3 * 9 + i], 0, 'no move played: plane 3 all zero');
  }

  const atSwap = new HexState(3, true).play(2).encode(); // White to move
  for (let i = 0; i < 9; i++) {
    assert.equal(flat(atSwap)[2 * 9 + i], 1, 'rule on: plane 2 all ones');
    assert.equal(flat(atSwap)[3 * 9 + i], 1, 'swap offered: plane 3 all ones');
  }
});

// --- rot180Action: an involution, SWAP fixed -------------------------------

test('rot180Action is an involution over every action, SWAP fixed', () => {
  for (const n of [2, 3, 4, 5, 7, 13]) {
    assert.equal(rot180Action(n, swapAction(n)), swapAction(n), `SWAP fixed at n=${n}`);
    for (let a = 0; a < n * n; a++) {
      const rotated = rot180Action(n, a);
      assert.equal(rotated, n * n - 1 - a, `rotation at n=${n}, a=${a}`);
      assert.equal(rot180Action(n, rotated), a, `involution at n=${n}, a=${a}`);
    }
  }
});

// --- validation boundaries --------------------------------------------------

test('the constructor accepts 2 and 13 and rejects everything else', () => {
  assert.equal(new HexState(2).n, 2, 'lower boundary accepted');
  assert.equal(new HexState(13).n, 13, 'upper boundary accepted');
  for (const bad of [1, 14, 2.5, '3', true, NaN, null, undefined, -1]) {
    assert.throws(() => new HexState(bad), Error, `n = ${String(bad)} is rejected`);
  }
});

test('play and rot180Action reject non-integer and out-of-range actions', () => {
  const fresh = new HexState(3, false);
  for (const bad of ['4', 1.5, true, NaN, null, undefined, -1, 9]) {
    assert.throws(() => fresh.play(bad), Error, `play(${String(bad)}) throws`);
  }
  for (const bad of [-1, 10, 1.5, '0', true]) {
    assert.throws(() => rot180Action(3, bad), Error, `rot180Action(${String(bad)}) throws`);
  }
  // SWAP with the rule off is out of range for a cell move, not an int error.
  assert.throws(() => fresh.play(swapAction(3)), Error, 'SWAP with the rule off throws');
});

test('decodePolicy rejects vectors of the wrong length', () => {
  const black = new HexState(3, false); // Black to move
  const white = HexState.fromMoves(3, false, [0]); // White to move
  for (const state of [black, white]) {
    assert.throws(() => state.decodePolicy([0, 1, 2]), Error, 'too short');
    assert.throws(() => state.decodePolicy(new Array(11).fill(0)), Error, 'too long');
    assert.throws(() => state.decodePolicy(null), Error, 'null vector');
    // Exactly the right length works.
    const ok = state.decodePolicy(new Array(10).fill(0.5));
    assert.equal(ok.length, 10);
    assert.equal(ok[0], 0.5);
    assert.equal(ok[9], 0.5);
  }
});

// --- copy independence by mutation ------------------------------------------

test('mutating a played state cannot reach the original', () => {
  const s0 = new HexState(3, true);
  const s1 = s0.play(2);
  s1.board[0] = WHITE;
  s1.moves.push(swapAction(3));
  s1.winner = BLACK;
  assert.deepEqual(flat(s0.board), new Array(9).fill(0), 'original board untouched');
  assert.deepEqual(s0.moves, [], 'original moves untouched');
  assert.equal(s0.winner, EMPTY, 'original winner untouched');
  assert.equal(s0.toMove, BLACK, 'original side to move untouched');
  // The two states also disagree structurally: s1 saw one move, s0 none.
  assert.equal(s1.swapAvailable(), false, 's1 has two moves, no swap');
  assert.equal(s0.swapAvailable(), false, 's0 has no moves');
});

// --- neighbour order is the fixed SPEC order --------------------------------

test('NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order', () => {
  assert.deepEqual(NEIGHBOR_OFFSETS, [
    [-1, 0],
    [-1, 1],
    [0, -1],
    [0, 1],
    [1, -1],
    [1, 0],
  ]);
  assert.equal(BLACK, 1);
  assert.equal(WHITE, -1);
  assert.equal(EMPTY, 0);
  assert.equal(swapAction(9), 81);
});
