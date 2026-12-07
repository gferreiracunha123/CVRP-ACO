"""Penalized local search: capacity and route-length violations are allowed during the search and
charged in the objective, with penalty weights adapted to a target fraction of feasible results
(the strategy of Vidal et al.'s Hybrid Genetic Search, HGS).

Searching through slightly infeasible solutions lets the search move customers between routes that
are full, which the feasible-only VND cannot do. This matters most when the constraints are tight
(e.g. Li_22/25/27, whose route-length limit is close to the capacity) and for removing a route.

Solutions are lists of routes [0, c1, c2, ...] (0-based, depot first, implicit return), as in
heuristicas.Heuristicas. Distances are assumed symmetric (EUC_2D instances).
"""
import random

import numpy as np

import ls_kernels

EPS = 1e-6


class PenalizedSearch:

    def __init__(self, heuristicas, target_feasible: float = 0.3, granular: int = None, rng=random):
        """
        :param heuristicas: Heuristicas bound to the instance (cost matrix, limits, intra-route cache)
        :param target_feasible: target fraction of feasible educated solutions (penalty adaptation)
        :param granular: neighbor-list size (default: the Heuristicas setting, else min(30, n - 1))
        :param rng: random.Random-like source (default: the global `random` module, seeded by main.py)
        """
        h = heuristicas
        cv = h.cvrp
        assert h._sym, "PenalizedSearch assumes a symmetric cost matrix"
        self.h, self.cv = h, cv
        self.c, self.d, self.q, self.L, self.n = cv.cl, cv.dl, cv.q, h.L, cv.n
        k = granular or h.granular or min(30, self.n - 1)
        self.nb = cv.neighbors(k).tolist()
        # Initial weights: one unit of excess load costs as much as the longest edge per unit of the
        # largest demand (HGS); one unit of excess length costs one unit of distance.
        max_dist = float(cv.c.max())
        max_demand = float(max(self.d[1:]))
        self.pq = max(0.1, max_dist / max_demand)
        self.pl = 1.0
        self.target = target_feasible
        self.rng = rng
        self._hist_q = []
        self._hist_l = []
        # numpy views for the numba kernels (ls_kernels)
        self._c_np = np.ascontiguousarray(cv.c, dtype=np.int64)
        self._d_np = np.asarray(self.d, dtype=np.int64)
        self._nb_np = np.ascontiguousarray(cv.neighbors(k), dtype=np.int64)

    # ------------------------------------------------------------------ penalties

    def record(self, routes) -> None:
        """Register the feasibility of an educated solution; every 50 records, adapt the weights."""
        c, d, q, L = self.c, self.d, self.q, self.L
        self._hist_q.append(all(sum(d[v] for v in r) <= q for r in routes))
        if L is not None:
            self._hist_l.append(all(sum(c[r[i - 1]][r[i]] for i in range(len(r))) <= L for r in routes))
        if len(self._hist_q) >= 50:
            self.pq = self._adapt(self.pq, self._hist_q)
            self._hist_q = []
            if L is not None:
                self.pl = self._adapt(self.pl, self._hist_l)
                self._hist_l = []

    def _adapt(self, weight: float, history: list) -> float:
        frac = sum(history) / len(history)
        if frac < self.target - 0.05:
            return min(weight * 1.2, 1e9)
        if frac > self.target + 0.05:
            return max(weight * 0.85, 0.1)
        return weight

    def is_feasible(self, routes) -> bool:
        c, d, q, L = self.c, self.d, self.q, self.L
        for r in routes:
            if sum(d[v] for v in r) > q:
                return False
            if L is not None and sum(c[r[i - 1]][r[i]] for i in range(len(r))) > L:
                return False
        return True

    # ------------------------------------------------------------------ local search

    def run(self, routes, scale: float = 1.0):
        """Penalized local search to a local optimum (relocate, swap, 2-opt* on neighbor lists, then
        intra-route 2-opt/3-opt). Returns (routes, feasible); the input is not modified.

        The inter-route passes and the intra-route moves run in numba kernels (ls_kernels) that are
        exact ports of the previous pure-Python loops; the customer order is still shuffled here, with
        the same random source, so the search trajectory is unchanged (ADR 0005)."""
        q, L, n = self.q, self.L, self.n
        pq, pl = self.pq * scale, self.pl * scale
        has_l = L is not None
        lim = L if has_l else 0
        c, d, nb = self._c_np, self._d_np, self._nb_np
        done = self.h._intra_done
        k = ls_kernels

        init = [r for r in routes if len(r) > 1]
        nr0 = len(init) + 1  # plus an empty route, target of "relocate to a new route"
        max_routes = max(nr0, n) + 1
        width = n + 2
        R = np.empty((max_routes, width), dtype=np.int64)
        lens = np.zeros(max_routes, dtype=np.int64)
        for a, r in enumerate(init):
            R[a, :len(r)] = r
            lens[a] = len(r)
        R[nr0 - 1, 0] = 0
        lens[nr0 - 1] = 1
        where_r = np.zeros(n, dtype=np.int64)
        where_i = np.zeros(n, dtype=np.int64)
        load = np.zeros(max_routes, dtype=np.int64)
        pref = np.zeros((max_routes, width), dtype=np.int64)
        plen = np.zeros((max_routes, width + 1), dtype=np.int64)
        rpen = np.zeros(max_routes, dtype=np.float64)
        stamp = np.zeros(max_routes, dtype=np.int64)
        state = np.array([0, nr0], dtype=np.int64)  # [clock, number of routes]
        for a in range(nr0):
            k.refresh(a, R, lens, where_r, where_i, load, pref, plen, rpen, c, d, q, lim, has_l, pq, pl)
        tested = np.full(n, -1, dtype=np.int64)
        order = list(range(1, n))

        while True:
            any_move = True
            while any_move:
                self.rng.shuffle(order)
                any_move = k.penalized_pass(np.array(order, dtype=np.int64), R, lens, where_r, where_i,
                                            load, pref, plen, rpen, stamp, tested, state,
                                            c, d, nb, q, lim, has_l, pq, pl, EPS)

            # intra-route 2-opt / 3-opt on routes not yet at their local optimum
            changed = []
            for a in range(int(state[1])):
                la = int(lens[a])
                if la < 4:
                    continue
                row = R[a, :la]
                key = tuple(row.tolist())
                if key in done:
                    continue
                route_changed = k.intra_opt(row, c)
                done.add(tuple(row.tolist()) if route_changed else key)
                if route_changed:
                    changed.append(a)
            if not changed:
                break
            k.touch(np.array(changed, dtype=np.int64), R, lens, where_r, where_i, load, pref, plen,
                    rpen, stamp, state, c, d, q, lim, has_l, pq, pl)

        routes = [R[a, :lens[a]].tolist() for a in range(int(state[1])) if lens[a] > 1]
        return routes, self.is_feasible(routes)

    def repair(self, routes):
        """Re-run the search with 10x and then 100x penalties. Returns (routes, feasible)."""
        feasible = False
        for scale in (10.0, 100.0):
            routes, feasible = self.run(routes, scale)
            if feasible:
                break
        return routes, feasible

    def educate(self, routes, repair_rate: float = 0.5):
        """Local search + adaptation record + probabilistic repair. Returns feasible routes or None."""
        routes, feasible = self.run(routes)
        self.record(routes)
        if not feasible and self.rng.random() < repair_rate:
            routes, feasible = self.repair(routes)
        return routes if feasible else None

    # ------------------------------------------------------------------ route elimination

    def _insert_penalized(self, routes, customers) -> None:
        """Insert each customer at the position of least (distance + penalty) increase, in place."""
        c, d, q, L = self.c, self.d, self.q, self.L
        load = [sum(d[v] for v in r) for r in routes]
        rlen = [sum(c[r[i - 1]][r[i]] for i in range(len(r))) for r in routes]
        pq, pl = self.pq, self.pl

        def pen(ld, ln):
            return (pq * (ld - q) if ld > q else 0.0) + (pl * (ln - L) if L is not None and ln > L else 0.0)

        for v in sorted(customers, key=lambda x: -d[x]):
            best = None
            for b, rb in enumerate(routes):
                pos, add = self.h._arg_best_insection(rb, v)
                val = add + pen(load[b] + d[v], rlen[b] + add) - pen(load[b], rlen[b])
                if best is None or val < best[0]:
                    best = (val, b, pos, add)
            _, b, pos, add = best
            routes[b].insert(pos, v)
            load[b] += d[v]
            rlen[b] += add

    def eliminate_route(self, sol, cost, rank, attempts: int = 2):
        """Remove one of the `attempts` smallest routes: penalized reinsertion of its customers,
        penalized search, repair. Returns the first feasible result that ranks better, else (cost, sol)."""
        if len(sol) < 2:
            return cost, sol
        h = self.h
        order = sorted(range(len(sol)), key=lambda a: (len(sol[a]), h._rlen(sol[a])))[:attempts]
        for a in order:
            trial = [list(r) for idx, r in enumerate(sol) if idx != a]
            self._insert_penalized(trial, sol[a][1:])
            trial, feasible = self.run(trial)
            if not feasible:
                trial, feasible = self.repair(trial)
            if not feasible:
                continue
            new_cost = self.cv.route_cost(trial)
            if rank(new_cost, trial) < rank(cost, sol):
                return new_cost, trial
        return cost, sol
