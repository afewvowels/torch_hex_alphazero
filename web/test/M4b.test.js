// M4b acceptance checks: the JS rules port (web/hex.js), BRIEF M4b / SPEC §2.6.
//
// Acceptance checks (BRIEF M4b):
// 1. Every games.json game replays with identical winners after each move
//    (winners[i] = state.winner after move i) and an identical final board.
// 2. Every encode.json case gives identical planes, legal mask and the
//    toCanonicalAction/fromCanonicalAction maps.
// 3. play() on an illegal action or a finished game throws; play() does not
//    mutate the original.
// Plus the fixed §2.6 surface the build line demands ("exactly per §2.6,
// mirroring game.py line for line"): module names, constants, neighbour
// order, swapAction/rot180Action, field types, legalActions/swapAvailable/
// isTerminal/terminalValue and decodePolicy (real[a] = canonical[
// to_canonical[a]], SPEC M2).
//
// The fixtures in tests/fixtures/ are the shared source of truth: they are
// committed and were checked against the Python reference by M4a, so these
// tests compare against them, never against the implementation's own output.
// Hand-worked positions (the 2x2 finish, the off-diagonal swap) are written
// out with their expected values in the tests themselves.
//
// This file is read-only for the implementer: web/hex.js must make it pass.

import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import {
  BLACK,
  WHITE,
  EMPTY,
  NEIGHBOR_OFFSETS,
  swapAction,
  rot180Action,
  HexState,
} from '../hex.js';

const FIXTURES = new URL('../../tests/fixtures/', import.meta.url);

async function loadFixture(name) {
  return JSON.parse(await readFile(new URL(name, FIXTURES), 'utf8'));
}

const flat = (arr) => Array.from(arr);

// --- acceptance check 1: games.json replays exactly -------------------------

test('every games.json game replays with identical winners after each move and an identical final board', async () => {
  const entries = await loadFixture('games.json');
  assert.ok(
    Array.isArray(entries) && entries.length >= 25,
    `expected at least the 25 committed games, got ${entries?.length}`,
  );
  const byName = Object.fromEntries(entries.map((e) => [e.name, e]));
  for (const required of ['black_wins_3', 'white_wins_3', 'swap_offdiag_3', 'swap_diag_5', 'swap_wins_4']) {
    assert.ok(byName[required], `games.json is missing the named case ${required}`);
  }
  for (const e of entries) {
    assert.equal(e.winners.length, e.moves.length, `${e.name}: winners per move`);
    let state = new HexState(e.n, e.swap_rule);
    const winners = [];
    for (const a of e.moves) {
      state = state.play(a);
      winners.push(state.winner);
    }
    assert.deepEqual(winners, e.winners, `${e.name}: winners after each move`);
    assert.ok(state.isTerminal(), `${e.name}: fixture game is not finished`);
    assert.ok(
      state.winner === BLACK || state.winner === WHITE,
      `${e.name}: expected a winner`,
    );
    assert.ok(
      state.board instanceof Int8Array && state.board.length === e.n * e.n,
      `${e.name}: board must be an Int8Array of length n*n`,
    );
    assert.deepEqual(flat(state.board), e.final_board, `${e.name}: final board`);
    assert.deepEqual(state.moves, e.moves, `${e.name}: recorded moves`);
    // fromMoves must agree with the step-by-step replay.
    const full = HexState.fromMoves(e.n, e.swap_rule, e.moves);
    assert.deepEqual(flat(full.board), e.final_board, `${e.name}: fromMoves board`);
    assert.equal(full.winner, state.winner, `${e.name}: fromMoves winner`);
  }
});

// --- acceptance check 2: encode.json matches exactly ------------------------

test('every encode.json case gives identical planes, legal mask, and canonical action maps', async () => {
  const entries = await loadFixture('encode.json');
  assert.ok(
    Array.isArray(entries) && entries.length >= 11,
    `expected at least the 11 committed encode cases, got ${entries?.length}`,
  );
  for (const e of entries) {
    const n = e.n;
    const state = HexState.fromMoves(n, e.swap_rule, e.moves);
    assert.equal(state.toMove, e.to_move, `${e.name}: to_move`);

    const planes = state.encode();
    assert.ok(
      planes instanceof Float32Array,
      `${e.name}: encode() must return a Float32Array`,
    );
    assert.equal(planes.length, 4 * n * n, `${e.name}: planes length`);
    assert.deepEqual(flat(planes), e.planes, `${e.name}: planes`);

    const mask = state.legalMask();
    assert.ok(
      mask instanceof Uint8Array,
      `${e.name}: legalMask() must return a Uint8Array`,
    );
    assert.equal(mask.length, n * n + 1, `${e.name}: mask length`);
    assert.deepEqual(flat(mask), e.legal_mask, `${e.name}: legal mask`);

    assert.equal(e.to_canonical.length, n * n + 1, `${e.name}: to_canonical length`);
    assert.equal(e.from_canonical.length, n * n + 1, `${e.name}: from_canonical length`);
    for (let a = 0; a <= n * n; a++) {
      assert.equal(
        state.toCanonicalAction(a),
        e.to_canonical[a],
        `${e.name}: toCanonicalAction(${a})`,
      );
      assert.equal(
        state.fromCanonicalAction(a),
        e.from_canonical[a],
        `${e.name}: fromCanonicalAction(${a})`,
      );
    }
  }
});

// --- acceptance check 3a: play() throws on illegal input --------------------

test('play throws on an illegal action or a finished game', () => {
  // Hand-worked finished game, 2x2, swap off: Black (0,1), White (1,0),
  // Black (1,1). (0,1) and (1,1) are neighbours ((0,1)+(1,0) = (1,1) under
  // the §2.3 offsets), so Black connects row 0 to row 1 and wins.
  const won = HexState.fromMoves(2, false, [1, 2, 3]);
  assert.equal(won.winner, BLACK, 'sanity: the hand-worked game is a Black win');
  assert.ok(won.isTerminal());
  assert.throws(() => won.play(0), Error, 'play on a finished game throws');
  assert.throws(() => won.play(3), Error, 'play (occupied cell) on a finished game throws');
  assert.throws(() => won.play(swapAction(2)), Error, 'SWAP on a finished game throws');

  // Occupied cell on a live game: cell 4 = (1, 1) on 3x3.
  const live = new HexState(3, false).play(4);
  assert.throws(() => live.play(4), Error, 'play on an occupied cell throws');

  // Out-of-range actions.
  const fresh = new HexState(3, false);
  assert.throws(() => fresh.play(10), Error, 'action above n*n throws');
  assert.throws(() => fresh.play(-1), Error, 'negative action throws');

  // Non-integer actions. game.py rejects anything that is not an int, bool
  // included; a typed array silently reads board['4'] or board[4.5] as
  // undefined or coerces the index, so the port must type-check too. Cell 4
  // is empty on this fresh board, so without a type check '4' would pass.
  assert.throws(() => fresh.play(1.5), Error, 'non-integer action throws');
  assert.throws(() => fresh.play('4'), Error, 'string action throws');
  assert.throws(() => fresh.play(true), Error, 'boolean action throws (game.py rejects bool)');

  // SWAP when the rule is off, or on at the wrong time.
  assert.throws(() => fresh.play(swapAction(3)), Error, 'SWAP with the rule off throws');
  const on = new HexState(3, true);
  assert.throws(() => on.play(swapAction(3)), Error, 'SWAP before any move throws');
  const afterTwo = on.play(2).play(0);
  assert.throws(() => afterTwo.play(swapAction(3)), Error, 'SWAP after two moves throws');

  // Control: the legal SWAP must NOT throw, so the assertions above cannot
  // pass with an implementation that throws everything.
  const swappable = HexState.fromMoves(3, true, [2]);
  const afterSwap = swappable.play(swapAction(3));
  assert.equal(afterSwap.toMove, BLACK, 'sanity: after a legal swap Black is to move');
});

// --- acceptance check 3b: play() never mutates the original -----------------

test('play returns a new state and does not mutate the original', async () => {
  const games = await loadFixture('games.json');
  const blackWins = games.find((e) => e.name === 'black_wins_3');
  assert.ok(blackWins, 'games.json is missing black_wins_3');

  // A single cell move: the original keeps its empty board, its empty move
  // list, Black to move, no winner; the two states share no mutable storage.
  const s0 = new HexState(3, false);
  const boardBefore = flat(s0.board);
  const movesBefore = [...s0.moves];
  const s1 = s0.play(4);
  assert.notStrictEqual(s0.board, s1.board, 'play must not share the board buffer');
  assert.notStrictEqual(s0.moves, s1.moves, 'play must not share the moves list');
  assert.deepEqual(flat(s0.board), boardBefore, 'original board unchanged');
  assert.deepEqual(flat(s0.board), [0, 0, 0, 0, 0, 0, 0, 0, 0], 'original board still empty');
  assert.deepEqual(s0.moves, movesBefore, 'original moves unchanged');
  assert.deepEqual(s0.moves, [], 'original move list still empty');
  assert.equal(s0.toMove, BLACK, 'original side to move unchanged');
  assert.equal(s0.winner, EMPTY, 'original winner unchanged');
  assert.equal(s1.board[4], BLACK, 'new state has the stone');
  assert.equal(s1.toMove, WHITE, 'new state flips the side to move');

  // A whole game replayed from a state we keep a reference to.
  let running = new HexState(blackWins.n, blackWins.swap_rule);
  const first = running;
  for (const a of blackWins.moves) running = running.play(a);
  assert.equal(running.winner, BLACK, 'sanity: black_wins_3 is a Black win');
  assert.deepEqual(flat(first.board), [0, 0, 0, 0, 0, 0, 0, 0, 0], 'first state stayed empty');
  assert.deepEqual(first.moves, [], 'first state recorded no moves');
  assert.equal(first.toMove, BLACK, 'first state kept Black to move');

  // The piece swap, off the diagonal: Black's stone at (0, 2) is removed and
  // a White stone is placed at (c, r) = (2, 0); Black is then to move. The
  // original (White to move, one Black stone at cell 2) must not change.
  const pre = HexState.fromMoves(3, true, [2]);
  assert.equal(pre.toMove, WHITE, 'sanity: White to move with swap available');
  // Cell 2 = (0, 2): Black's only stone, so flat index 2.
  assert.deepEqual(flat(pre.board), [0, 0, 1, 0, 0, 0, 0, 0, 0], 'sanity: Black at cell 2');
  const preBoard = flat(pre.board);
  const preMoves = [...pre.moves];
  const post = pre.play(swapAction(3));
  assert.notStrictEqual(pre.board, post.board, 'swap must not share the board buffer');
  assert.deepEqual(flat(pre.board), preBoard, 'swap left the original board alone');
  assert.deepEqual(flat(pre.board), [0, 0, 1, 0, 0, 0, 0, 0, 0], 'original board after a swap attempt');
  assert.deepEqual(pre.moves, preMoves, 'swap left the original moves alone');
  assert.deepEqual(pre.moves, [2], 'original move list after a swap attempt');
  assert.equal(pre.toMove, WHITE, 'original side to move after a swap attempt');
  assert.equal(pre.winner, EMPTY, 'original winner after a swap attempt');
  // Black's stone at (0, 2) is gone (index 2), White stands at (2, 0)
  // (index 6), nothing else changed.
  assert.deepEqual(flat(post.board), [0, 0, 0, 0, 0, 0, -1, 0, 0], 'swap result board');
  assert.deepEqual(post.moves, [2, swapAction(3)], 'swap result move list');
  assert.equal(post.toMove, BLACK, 'after a swap Black is to move');
  assert.equal(post.winner, EMPTY, 'a swap cannot end the game');

  // A winning move must not touch the original either: a port that only
  // mutates the receiver when a move wins (e.g. sets this.winner on the
  // state it was called on) would pass every check above. Hand-worked 2x2,
  // swap off: after [1, 2] the board is [0, 1, -1, 0] with Black to move;
  // move 3 = (1, 1) is a neighbour of Black's (0, 1) (offset (1, 0)), so
  // Black connects row 0 to row 1 and wins. (Block scope: `pre`/`post`
  // are already bound by the swap case above.)
  {
    const pre = HexState.fromMoves(2, false, [1, 2]);
    assert.equal(pre.toMove, BLACK, 'sanity: Black to move for the winning move');
    assert.deepEqual(flat(pre.board), [0, 1, -1, 0], 'sanity: board before the winning move');
    assert.deepEqual(pre.moves, [1, 2], 'sanity: moves before the winning move');
    const post = pre.play(3);
    assert.equal(post.winner, BLACK, 'the third move wins for Black');
    assert.deepEqual(flat(post.board), [0, 1, -1, 1], 'the winning move placed the stone');
    assert.equal(post.toMove, WHITE, 'the side to move flips even on the winning move');
    // The original is unchanged: board, moves, side to move, winner, terminal.
    assert.deepEqual(flat(pre.board), [0, 1, -1, 0], 'original board after a winning move');
    assert.deepEqual(pre.moves, [1, 2], 'original moves after a winning move');
    assert.equal(pre.toMove, BLACK, 'original side to move after a winning move');
    assert.equal(pre.winner, EMPTY, 'original winner after a winning move');
    assert.equal(pre.isTerminal(), false, 'original is not terminal after a winning move');
  }
});

// --- build line: the fixed §2.6 names and pure functions --------------------

test('hex.js exports the fixed names with the fixed values', () => {
  assert.equal(BLACK, 1);
  assert.equal(WHITE, -1);
  assert.equal(EMPTY, 0);
  // §2.3 order, so (0, 0) and (n-1, n-1) are the acute corners.
  assert.deepEqual(NEIGHBOR_OFFSETS, [
    [-1, 0],
    [-1, 1],
    [0, -1],
    [0, 1],
    [1, -1],
    [1, 0],
  ]);
  // SWAP is the action index n*n.
  assert.equal(swapAction(2), 4);
  assert.equal(swapAction(3), 9);
  assert.equal(swapAction(5), 25);
  assert.equal(swapAction(7), 49);
  assert.equal(swapAction(13), 169);
  // 180-degree rotation: cell a -> n*n-1-a; SWAP unchanged.
  assert.equal(rot180Action(3, 0), 8);
  assert.equal(rot180Action(3, 1), 7);
  assert.equal(rot180Action(3, 4), 4);
  assert.equal(rot180Action(3, 8), 0);
  assert.equal(rot180Action(3, 9), 9); // SWAP
  assert.equal(rot180Action(5, 0), 24);
  assert.equal(rot180Action(5, 12), 12);
  assert.equal(rot180Action(5, 25), 25); // SWAP
  assert.throws(() => rot180Action(3, -1), Error, 'rot180Action rejects out-of-range actions');
  assert.throws(() => rot180Action(3, 10), Error, 'rot180Action rejects out-of-range actions');
  // The constructor rejects board sizes outside [2, 13], as game.py does.
  assert.throws(() => new HexState(1), Error, 'n = 1 is rejected');
  assert.throws(() => new HexState(14), Error, 'n = 14 is rejected');
});

// --- build line: the §2.6 HexState surface ----------------------------------

test('HexState has the SPEC 2.6 API: fields, legalActions, swapAvailable, terminalValue, decodePolicy', async () => {
  const s = new HexState(3);
  assert.equal(s.n, 3);
  assert.equal(s.swapRule, false, 'swapRule defaults to false');
  assert.ok(s.board instanceof Int8Array && s.board.length === 9, 'board is Int8Array n*n');
  assert.deepEqual(flat(s.board), [0, 0, 0, 0, 0, 0, 0, 0, 0]);
  assert.equal(s.toMove, BLACK);
  assert.deepEqual(s.moves, []);
  assert.equal(s.winner, EMPTY);
  assert.equal(s.isTerminal(), false);
  assert.equal(s.terminalValue(), null, 'no terminal value while the game runs');
  assert.deepEqual(s.legalActions(), [0, 1, 2, 3, 4, 5, 6, 7, 8]);
  assert.equal(s.swapAvailable(), false);

  // Swap availability: rule on, exactly one move played, game not over.
  const on = new HexState(3, true);
  assert.equal(on.swapAvailable(), false, 'no moves played yet');
  const one = on.play(2);
  assert.equal(one.swapAvailable(), true, 'after exactly one move');
  assert.deepEqual(
    one.legalActions(),
    [0, 1, 3, 4, 5, 6, 7, 8, 9],
    'legal actions ascending with SWAP last',
  );
  const two = one.play(0);
  assert.equal(two.swapAvailable(), false, 'two moves played');

  // A finished game: no legal actions, terminal value -1.0 for the side to
  // move (the loser), swap not available.
  const won = HexState.fromMoves(2, false, [1, 2, 3]);
  assert.equal(won.isTerminal(), true);
  assert.equal(won.terminalValue(), -1.0);
  assert.deepEqual(won.legalActions(), []);
  assert.equal(won.swapAvailable(), false);

  // decodePolicy maps a canonical vector to real order: real[a] =
  // canonical[to_canonical[a]] (SPEC M2). The expected map comes from
  // encode.json (checked against the Python reference by M4a), never from
  // this state's own methods.
  for (const e of await loadFixture('encode.json')) {
    const n = e.n;
    const state = HexState.fromMoves(n, e.swap_rule, e.moves);
    const canonical = [];
    for (let i = 0; i < n * n + 1; i++) canonical.push((i * 7 + 3) % 11);
    const real = flat(state.decodePolicy(canonical));
    assert.equal(real.length, n * n + 1, `${e.name}: decodePolicy length`);
    for (let a = 0; a <= n * n; a++) {
      assert.equal(
        real[a],
        canonical[e.to_canonical[a]],
        `${e.name}: decodePolicy(${a})`,
      );
    }
  }
});
