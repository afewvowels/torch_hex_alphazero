"""PUCT Monte Carlo tree search (BRIEF M5). The JS port (M6) copies these rules.

Evaluator interface: an object with `evaluate(states: list[HexState]) ->
(priors, values)`, where `priors` is np.float64 [B, n*n+1] in REAL action
order (masked to the legal actions and normalised) and `values` is
np.float64 [B], each from that state's side to move.

Search rules (all exact):
- The root is expanded with one evaluator call that is not a simulation. A
  terminal root raises ValueError. With `add_noise`, root priors become
  (1-frac)*P + frac*Dirichlet(alpha) over the legal actions (ascending, SWAP
  last), drawn from the numpy Generator `rng`.
- Each edge stores N, W (from the perspective of the player who made the
  move) and P. Score = q + c_puct * p * sqrt(total + 1) / (1 + n), q = W/N
  (0 if N == 0), total = sum of the children's N; the first maximum in
  ascending action order wins (np.argmax returns the first maximum).
- A leaf is a node not yet expanded. A terminal leaf has value
  terminal_value() (-1.0) and needs no evaluator call; it is a simulation.
- Backup: v = leaf value from the leaf's side to move; the edge into the leaf
  gets W += -v, the edge above it W += v, and so on (SWAP is an ordinary ply).
- leaf_batch > 1: collect up to leaf_batch leaves per evaluator call with a
  virtual loss (N += 1, W -= 1) on every edge of each pending path, reverted
  at backup. A selection that reaches an already-pending leaf keeps no
  virtual loss and ends the batch. A selection that reaches a terminal leaf
  is backed up at once (no evaluator call, no virtual loss) and collection
  continues. Virtual loss is kept in a separate per-edge counter, so N and W
  themselves only ever change at backup and leaf_batch = 1 is bit-identical
  to plain serial search.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from hexaz.game import HexState


@dataclass
class SearchResult:
    """visits: root child N in real order (float64 [n*n+1], 0 for illegal);
    q: sum(W)/sum(N) over the root children (root side to move's view);
    priors: root priors after noise (float64 [n*n+1], real order)."""

    visits: np.ndarray
    q: float
    priors: np.ndarray


# --- evaluators ----------------------------------------------------------------


class StubEvaluator:
    """Deterministic test evaluator, mirrored in JS (`stubEvaluate`).

    w[a] = 1 + ((a*7 + len(moves)) % 5) over legal actions, priors w / sum(w);
    value = ((sum((i+1)*m for i, m in enumerate(moves)) % 9) - 4) / 4.
    """

    def evaluate(self, states):
        states = list(states)
        a_len = states[0].n * states[0].n + 1 if states else 0
        priors = np.zeros((len(states), a_len), dtype=np.float64)
        values = np.zeros(len(states), dtype=np.float64)
        for i, s in enumerate(states):
            m = len(s.moves)
            w = np.zeros(s.n * s.n + 1, dtype=np.float64)
            for a in s.legal_actions():
                w[a] = 1 + ((a * 7 + m) % 5)
            priors[i] = w / w.sum()
            values[i] = ((sum((j + 1) * mv for j, mv in enumerate(s.moves)) % 9) - 4) / 4
        return priors, values


class UniformEvaluator:
    """Uniform priors over the legal actions (SWAP included), value 0."""

    def evaluate(self, states):
        states = list(states)
        a_len = states[0].n * states[0].n + 1 if states else 0
        priors = np.zeros((len(states), a_len), dtype=np.float64)
        for i, s in enumerate(states):
            legal = s.legal_actions()
            priors[i, legal] = 1.0 / len(legal)
        return priors, np.zeros(len(states), dtype=np.float64)


class NetEvaluator:
    """Wraps a policy/value net: `net(x) -> (logits [B, n*n+1] canonical,
    value [B, 1] or [B])`.

    Stacks `encode()` into one float32 batch, runs one forward pass under
    torch.no_grad(), sets illegal canonical logits to -inf, softmaxes (in
    float64) and maps each row to real order with `decode_policy`. The net
    is put in eval mode (inference only).
    """

    def __init__(self, net, device="cpu"):
        import torch

        self.device = torch.device(device)
        self.net = net.to(self.device)
        self.net.eval()

    def evaluate(self, states):
        import torch

        states = list(states)
        x = torch.from_numpy(np.stack([s.encode() for s in states])).to(self.device)
        masks = torch.from_numpy(np.stack([s.legal_mask() for s in states]).astype(bool)).to(self.device)
        with torch.no_grad():
            logits, values = self.net(x)
            logits = logits.to(torch.float64).masked_fill(~masks, float("-inf"))
            probs = torch.softmax(logits, dim=1)
        probs = probs.cpu().numpy()
        values = values.reshape(len(states)).to(torch.float64).cpu().numpy()
        priors = np.stack([s.decode_policy(p) for s, p in zip(states, probs)]).astype(np.float64)
        return priors, np.asarray(values, dtype=np.float64)


# --- tree ----------------------------------------------------------------------


class _Node:
    __slots__ = ("state", "expanded", "pending", "actions", "P", "N", "W", "VL", "children")

    def __init__(self, state: HexState):
        self.state = state
        self.expanded = False
        self.pending = False  # waiting in the current leaf batch
        self.actions = None  # np.int64 legal actions, ascending (SWAP last)
        self.P = self.N = self.W = self.VL = None
        self.children = None

    def expand(self, priors_real):
        acts = self.state.legal_actions()
        self.actions = np.array(acts, dtype=np.int64)
        self.P = np.asarray(priors_real, dtype=np.float64)[self.actions].copy()
        k = len(acts)
        self.N = np.zeros(k, dtype=np.float64)
        self.W = np.zeros(k, dtype=np.float64)
        self.VL = np.zeros(k, dtype=np.float64)
        self.children = [None] * k
        self.expanded = True

    def select(self, c_puct: float) -> int:
        """Index (into self.actions) of the best edge; virtual loss included."""
        n = self.N + self.VL
        w = self.W - self.VL
        q = np.zeros_like(n)
        np.divide(w, n, out=q, where=n > 0)
        total = float(n.sum())
        score = q + c_puct * self.P * math.sqrt(total + 1) / (1 + n)
        return int(np.argmax(score))


class MCTS:
    def __init__(self, evaluator, c_puct=1.5, dirichlet_alpha=0.3, dirichlet_frac=0.25, leaf_batch=1):
        if int(leaf_batch) < 1:
            raise ValueError(f"leaf_batch must be >= 1, got {leaf_batch!r}")
        self.evaluator = evaluator
        self.c_puct = float(c_puct)
        self.dirichlet_alpha = float(dirichlet_alpha)
        self.dirichlet_frac = float(dirichlet_frac)
        self.leaf_batch = int(leaf_batch)

    # one descent from the root; returns (path of (node, index), leaf node)
    def _descend(self, root):
        node = root
        path = []
        while node.expanded:
            i = node.select(self.c_puct)
            child = node.children[i]
            if child is None:
                child = _Node(node.state.play(int(node.actions[i])))
                node.children[i] = child
            path.append((node, i))
            node = child
        return path, node

    @staticmethod
    def _backup(path, v):
        for node, i in reversed(path):
            v = -v
            node.N[i] += 1
            node.W[i] += v

    def search(self, state: HexState, sims: int, add_noise: bool = False, rng=None) -> SearchResult:
        if state.is_terminal():
            raise ValueError("cannot search a terminal state")
        n = state.n
        root = _Node(state)
        pri, _ = self.evaluator.evaluate([state])
        root.expand(pri[0])
        if add_noise:
            if rng is None:
                rng = np.random.default_rng()
            eta = rng.dirichlet(np.full(len(root.actions), self.dirichlet_alpha))
            frac = self.dirichlet_frac
            root.P = (1 - frac) * root.P + frac * eta

        done = 0
        while done < sims:
            pending = []  # (leaf, path)
            while len(pending) < self.leaf_batch and done + len(pending) < sims:
                path, leaf = self._descend(root)
                if leaf.state.is_terminal():
                    self._backup(path, leaf.state.terminal_value())
                    done += 1
                    continue
                if leaf.pending:
                    break  # collision: no virtual loss kept, batch ends
                for node, i in path:
                    node.VL[i] += 1
                leaf.pending = True
                pending.append((leaf, path))
            if not pending:
                continue
            priors, values = self.evaluator.evaluate([leaf.state for leaf, _ in pending])
            for k, (leaf, path) in enumerate(pending):
                for node, i in path:
                    node.VL[i] -= 1
                leaf.pending = False
                leaf.expand(priors[k])
                self._backup(path, float(values[k]))
            done += len(pending)

        visits = np.zeros(n * n + 1, dtype=np.float64)
        visits[root.actions] = root.N
        total_n = root.N.sum()
        q = float(root.W.sum() / total_n) if total_n > 0 else 0.0
        priors_out = np.zeros(n * n + 1, dtype=np.float64)
        priors_out[root.actions] = root.P
        return SearchResult(visits=visits, q=q, priors=priors_out)


def select_action(visits, temperature, rng) -> int:
    """Temperature 0: argmax (lowest index on ties). Otherwise sample with
    probability proportional to visits ** (1/temperature) from numpy `rng`."""
    v = np.asarray(visits, dtype=np.float64)
    if temperature == 0:
        return int(np.argmax(v))
    if temperature < 0 or not v.max() > 0:
        raise ValueError("sampling needs temperature > 0 and at least one visit")
    scaled = v / v.max()  # avoids overflow for small temperatures
    p = scaled ** (1.0 / float(temperature))
    p = p / p.sum()
    return int(rng.choice(len(v), p=p))
