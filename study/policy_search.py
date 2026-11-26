"""Finite-class policy optimization. The training labels are pairs of costs."""

from functools import lru_cache
import numpy as np


def predicates(X, eta, clock):
    names = []
    cols = []

    def add(name, v):
        names.append(name)
        cols.append(v)

    for t in (-180, -120, -60, 0, 60, 120, 180):
        add(f"ETA G-O <= {t}", eta[:, 0] - eta[:, 1] <= t)
    for j, route in enumerate("GO"):
        ready = 180 + j * clock["R"][2]
        wait = eta[:, j] - ready - clock[route][2] - (360, 540)[j]
        assert min(wait) >= 0
        for t in (30, 90, 180, 300):
            add(f"{route} wait <= {t}", wait <= t)
        add(f"{route} no candidate", X[:, 17 + 29 * j] == 0)
        add(f"{route} headway <= 600", X[:, 14 + 29 * j] <= 600)
    return names, np.stack(cols, axis=1)


def fit_tree(P, Y, depth=3, minimum=50, greedy=False):
    """Return training cost, a nested policy, and subset-depth cache statistics.

    P[i,k] is the answer to test k. Y[i] stores integer seconds (Green, Orange).
    An action is 0 or 1. An internal node stores (test, yes_branch, no_branch).
    The exact and greedy variants share the same split menu and tie rules.
    """

    # Each bit represents a training row. Equivalent subproblems share the cache.
    def bits(col):
        return int.from_bytes(np.packbits(col, bitorder="little").tobytes(), "little")

    masks = list(map(bits, P.T))
    root = (1 << len(Y)) - 1

    @lru_cache(None)
    def leaf(S):
        flag = np.unpackbits(
            np.frombuffer(S.to_bytes((len(Y) + 7) // 8, "little"), dtype=np.uint8),
            bitorder="little",
        )[: len(Y)].view(bool)
        costs = Y[flag].sum(axis=0)
        return int(costs.min()), int(costs.argmin())

    @lru_cache(None)
    def solve(S, d):
        best = leaf(S)
        if not d:
            return best
        chosen = None
        for k, mask in enumerate(masks):
            # Intersect with the parent before taking its relative complement.
            L = S & mask
            R = S ^ L
            if min(L.bit_count(), R.bit_count()) < minimum:
                continue
            if greedy:
                score = leaf(L)[0] + leaf(R)[0]
                if score < best[0]:
                    best = (score, None)
                    chosen = k, L, R
            else:
                u, a = solve(L, d - 1)
                v, b = solve(R, d - 1)
                if u + v < best[0]:
                    best = (u + v, (k, a, b))
        # Only the greedy variant defers recursion until a split is chosen.
        if chosen:
            k, L, R = chosen
            u, a = solve(L, d - 1)
            v, b = solve(R, d - 1)
            return u + v, (k, a, b)
        return best

    cost, tree = solve(root, depth)
    return cost, tree, solve.cache_info()._asdict()


def predict(tree, P):
    if isinstance(tree, int):
        return np.full(len(P), tree)
    k, left, right = tree
    return np.where(P[:, k], predict(left, P), predict(right, P))


def check():
    # XOR has no useful single split, but two levels can get zero cost.
    P = np.array([[0, 0], [0, 1], [1, 0], [1, 1]], bool)
    Y = np.array([[0, 7], [7, 0], [7, 0], [0, 7]])
    assert fit_tree(P, Y, 2, 1, True)[0] == 14
    assert fit_tree(P, Y, 2, 1)[0] == 0
    assert fit_tree(P, Y, 2, 2)[0] == 14
    assert fit_tree(P, Y, 0, 1)[1] == 0
    # Independent enumeration of all depth-two policies on small random tables.
    rng = np.random.default_rng(51)
    for _ in range(20):
        P = rng.random((12, 4)) < 0.5
        Y = rng.integers(0, 100, (12, 2))
        stumps = [np.full(len(P), k) for k in (0, 1)] + [
            c.astype(int) for c in [*P.T, *~P.T]
        ]
        val = min(
            Y[np.arange(len(P)), np.where(p, a, b)].sum()
            for p in P.T
            for a in stumps
            for b in stumps
        )
        assert fit_tree(P, Y, 2, 1)[0] == val


if __name__ == "__main__":
    check()
