// Hex rules (SPEC §2.3, §2.6). The JS port of hexaz/game.py: it mirrors the
// Python reference line for line in behaviour — same neighbour order, same
// errors (throws Error), same canonical maps. Pure JS: no DOM, no Node APIs.
//
// Board `board[r][c]`: r = row from the top, c = column from the left, stored
// flat row-major in an Int8Array of length n*n. Cell action a = r*n + c;
// SWAP = n*n (policy/mask vectors have length n*n + 1 with SWAP last).
// BLACK = 1 moves first and connects row 0 to row n-1; WHITE = -1 connects
// column 0 to column n-1.
//
// Canonical view (what the net sees): for Black to move it is the real board;
// for White to move it is the transpose with the colours' roles swapped, so
// the side to move always connects top<->bottom. Cell actions map (r, c) ->
// (c, r) for White and identically for Black; SWAP maps to itself.

export const BLACK = 1;
export const WHITE = -1;
export const EMPTY = 0;

// Offsets (dr, dc) in the fixed SPEC order. With these, (0, 0) and (n-1, n-1)
// are the acute corners: (0, 0)-(1, 1) and (n-2, n-2)-(n-1, n-1) are NOT
// neighbours (there is no (1, 1) offset), but (0, 1)-(1, 0) and friends are.
export const NEIGHBOR_OFFSETS = [
  [-1, 0],
  [-1, 1],
  [0, -1],
  [0, 1],
  [1, -1],
  [1, 0],
];

// The action index of the SWAP move for board size n.
export function swapAction(n) {
  return n * n;
}

// Validate an action index in [0, n*n] (SWAP included); returns it. game.py
// rejects anything that is not an int, bool included; a typed array or a
// string would silently index or coerce, so the port type-checks too.
function checkAction(n, a) {
  if (typeof a !== 'number' || !Number.isInteger(a)) {
    throw new Error(`action must be an int, got ${a}`);
  }
  if (!(a >= 0 && a <= n * n)) {
    throw new Error(`action out of range for n=${n}: ${a}`);
  }
  return a;
}

// 180-degree rotation (r, c) -> (n-1-r, n-1-c), i.e. a -> n*n-1-a; SWAP fixed.
export function rot180Action(n, a) {
  a = checkAction(n, a);
  if (a === n * n) {
    return a;
  }
  return n * n - 1 - a;
}

// True iff `color`'s stones connect its two edges (SPEC §2.3). BFS/DFS over
// NEIGHBOR_OFFSETS from every stone on the colour's start edge (row 0 for
// Black, column 0 for White); won if any reachable stone touches the far
// edge (row n-1 for Black, column n-1 for White). `board` is flat row-major.
function hasWon(board, n, color) {
  let seeds;
  let reachedFar;
  if (color === BLACK) {
    seeds = [];
    for (let c = 0; c < n; c++) {
      if (board[c] === color) seeds.push(c); // (0, c)
    }
    reachedFar = (idx) => Math.floor(idx / n) === n - 1;
  } else {
    seeds = [];
    for (let r = 0; r < n; r++) {
      if (board[r * n] === color) seeds.push(r * n); // (r, 0)
    }
    reachedFar = (idx) => idx % n === n - 1;
  }
  const seen = new Set();
  const stack = [];
  for (const idx of seeds) {
    if (!seen.has(idx)) {
      seen.add(idx);
      stack.push(idx);
      if (reachedFar(idx)) return true;
    }
  }
  while (stack.length > 0) {
    const idx = stack.pop();
    const r = Math.floor(idx / n);
    const c = idx % n;
    for (const [dr, dc] of NEIGHBOR_OFFSETS) {
      const rr = r + dr;
      const cc = c + dc;
      if (!(rr >= 0 && rr < n && cc >= 0 && cc < n)) continue;
      const nidx = rr * n + cc;
      if (seen.has(nidx) || board[nidx] !== color) continue;
      seen.add(nidx);
      if (reachedFar(nidx)) return true;
      stack.push(nidx);
    }
  }
  return false;
}

// One position in a Hex game. Immutable under `play`: it returns a new state.
export class HexState {
  constructor(n, swapRule = false) {
    if (typeof n !== 'number' || !Number.isInteger(n) || !(n >= 2 && n <= 13)) {
      throw new Error(`n must be an int in [2, 13], got ${n}`);
    }
    this.n = n;
    this.swapRule = Boolean(swapRule);
    this.board = new Int8Array(n * n);
    this.toMove = BLACK;
    this.moves = [];
    this.winner = EMPTY; // 0 until someone wins
  }

  // Piece-swap is legal only with the rule on, after exactly one move.
  swapAvailable() {
    return this.swapRule && this.moves.length === 1 && this.winner === EMPTY;
  }

  // Ascending empty-cell actions, plus SWAP last when available; [] if over.
  legalActions() {
    if (this.isTerminal()) return [];
    const n = this.n;
    const actions = [];
    for (let a = 0; a < n * n; a++) {
      if (this.board[a] === EMPTY) actions.push(a);
    }
    if (this.swapAvailable()) actions.push(swapAction(n));
    return actions;
  }

  // Play action `a`; returns a new state, leaving this one unchanged.
  //
  // Throws Error for a finished game or an illegal action. A cell move places
  // the mover's stone and checks only the mover for a win. SWAP removes
  // Black's single stone at (r, c) and places a White stone at (c, r) (the
  // same cell when r == c); Black is then to move.
  play(a) {
    if (this.isTerminal()) {
      throw new Error('game is over');
    }
    if (typeof a !== 'number' || !Number.isInteger(a)) {
      throw new Error(`action must be an int, got ${a}`);
    }
    const n = this.n;
    const swap = swapAction(n);
    if (a === swap) {
      if (!this.swapAvailable()) {
        throw new Error('swap is not available');
      }
      const next = this.copy();
      const first = this.moves[0]; // Black's single stone
      const r = Math.floor(first / n);
      const c = first % n;
      next.board[r * n + c] = EMPTY;
      next.board[c * n + r] = WHITE;
      next.moves.push(swap);
      next.toMove = BLACK;
      // No win check: after a swap White has exactly one stone, which cannot
      // span column 0 to column n-1 for n >= 2.
      return next;
    }
    if (!(a >= 0 && a < n * n)) {
      throw new Error(`action out of range: ${a}`);
    }
    if (this.board[a] !== EMPTY) {
      throw new Error(`cell ${a} is not empty`);
    }
    const next = this.copy();
    const mover = this.toMove;
    next.board[a] = mover;
    next.moves.push(a);
    if (hasWon(next.board, n, mover)) {
      next.winner = mover;
    }
    next.toMove = -mover; // flipped even on the winning move: terminalValue
    // is -1.0 for the side to move, i.e. the loser (SPEC §2.3).
    return next;
  }

  isTerminal() {
    return this.winner !== EMPTY;
  }

  // -1.0 when the game is over (side to move has lost), else null (§2.3).
  terminalValue() {
    return this.isTerminal() ? -1.0 : null;
  }

  copy() {
    const next = new HexState(this.n, this.swapRule);
    next.board = this.board.slice(); // fresh Int8Array, no shared buffer
    next.toMove = this.toMove;
    next.moves = this.moves.slice(); // fresh array
    next.winner = this.winner;
    return next;
  }

  // Replay `moves` from the empty board (each must be legal).
  static fromMoves(n, swapRule, moves) {
    let state = new HexState(n, swapRule);
    for (const a of moves) {
      state = state.play(a);
    }
    return state;
  }

  // --- Canonical view (SPEC §2.3) ------------------------------------------

  // Real action -> canonical: (r, c) -> (c, r) for White, identity for Black.
  toCanonicalAction(a) {
    a = checkAction(this.n, a);
    const n = this.n;
    if (a === n * n || this.toMove === BLACK) {
      return a;
    }
    const r = Math.floor(a / n);
    const c = a % n;
    return c * n + r;
  }

  // Canonical action -> real. The transpose is its own inverse.
  fromCanonicalAction(a) {
    return this.toCanonicalAction(a);
  }

  // Float32Array [4, n, n] laid out [plane][r][c]: own stones, opponent
  // stones (both canonical), all-ones if the swap rule is on, all-ones if
  // swap is available now.
  encode() {
    const n = this.n;
    const nn = n * n;
    const me = this.toMove;
    const white = me === WHITE;
    const planes = new Float32Array(4 * nn);
    for (let a = 0; a < nn; a++) {
      const r = Math.floor(a / n);
      const c = a % n;
      // Canonical position of real cell a: the transpose for White.
      const canon = white ? c * n + r : a;
      if (this.board[a] === me) {
        planes[canon] = 1;
      } else if (this.board[a] === -me) {
        planes[nn + canon] = 1;
      }
    }
    if (this.swapRule) {
      planes.fill(1, 2 * nn, 3 * nn);
    }
    if (this.swapAvailable()) {
      planes.fill(1, 3 * nn);
    }
    return planes;
  }

  // Uint8Array [n*n+1] in canonical order: empty cells, plus SWAP iff
  // available. All zeros when the game is over.
  legalMask() {
    const n = this.n;
    const mask = new Uint8Array(n * n + 1);
    if (this.isTerminal()) {
      return mask;
    }
    const white = this.toMove === WHITE;
    for (let a = 0; a < n * n; a++) {
      if (this.board[a] === EMPTY) {
        const r = Math.floor(a / n);
        const c = a % n;
        mask[white ? c * n + r : a] = 1;
      }
    }
    if (this.swapAvailable()) {
      mask[n * n] = 1;
    }
    return mask;
  }

  // Canonical [n*n+1] vector -> real order, as a NEW array: real[a] =
  // canonical[toCanonicalAction(a)].
  decodePolicy(canonicalVec) {
    const n = this.n;
    if (
      canonicalVec == null ||
      typeof canonicalVec.length !== 'number' ||
      canonicalVec.length !== n * n + 1
    ) {
      const got = canonicalVec == null ? canonicalVec : canonicalVec.length;
      throw new Error(`policy must have shape [${n * n + 1}], got ${got}`);
    }
    const real = new Array(n * n + 1);
    for (let a = 0; a <= n * n; a++) {
      real[a] = canonicalVec[this.toCanonicalAction(a)];
    }
    return real;
  }
}
