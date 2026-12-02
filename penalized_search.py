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

import tsp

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
        intra-route 2-opt/3-opt). Returns (routes, feasible); the input is not modified."""
        c, d, q, L, nb, n = self.c, self.d, self.q, self.L, self.nb, self.n
        pq, pl = self.pq * scale, self.pl * scale
        cmat = self.cv.c
        sym = self.h._sym
        done = self.h._intra_done

        def pen(ld, ln):
            p = 0.0
            if ld > q:
                p += pq * (ld - q)
            if L is not None and ln > L:
                p += pl * (ln - L)
            return p

        routes = [list(r) for r in routes if len(r) > 1]
        routes.append([0])  # an empty route, target of "relocate to a new route"
        where_r = [0] * n
        where_i = [0] * n
        load, pref, plen, rpen, stamp = [], [], [], [], []

        def refresh(a):
            r = routes[a]
            acc_l, acc_d = 0, 0
            pl_, pd_ = [0], [0]
            for idx in range(1, len(r)):
                v = r[idx]
                acc_l += c[r[idx - 1]][v]
                acc_d += d[v]
                pl_.append(acc_l)
                pd_.append(acc_d)
                where_r[v] = a
                where_i[v] = idx
            pl_.append(acc_l + c[r[-1]][0])
            plen[a], pref[a], load[a] = pl_, pd_, acc_d
            rpen[a] = pen(acc_d, pl_[-1])

        for a in range(len(routes)):
            load.append(0)
            pref.append(None)
            plen.append(None)
            rpen.append(0.0)
            stamp.append(0)
            refresh(a)

        clock = 0
        tested = [-1] * n
        order = list(range(1, n))

        def touch(*ids):
            nonlocal clock
            clock += 1
            for a in ids:
                refresh(a)
                stamp[a] = clock

        def empty_route():
            for a, r in enumerate(routes):
                if len(r) == 1:
                    return a
            routes.append([0])
            load.append(0)
            pref.append([0])
            plen.append([0, 0])
            rpen.append(0.0)
            stamp.append(clock)
            return len(routes) - 1

        while True:
            any_move = True
            while any_move:
                any_move = False
                self.rng.shuffle(order)
                for u in order:
                    a, i = where_r[u], where_i[u]
                    ra = routes[a]
                    la = len(ra)
                    pu, xu = ra[i - 1], ra[(i + 1) % la]
                    du = d[u]
                    pla, pa = plen[a], pref[a]
                    len_a, ld_a, pen_a = pla[-1], load[a], rpen[a]
                    rem = c[pu][xu] - c[pu][u] - c[u][xu]
                    pen_a_rem = pen(ld_a - du, len_a + rem)
                    t = tested[u]
                    full = stamp[a] > t
                    move = None
                    if full and la > 2:
                        # relocate u to an empty route
                        e = empty_route()
                        ln = c[0][u] + c[u][0]
                        delta = ln + rem + pen_a_rem + pen(du, ln) - pen_a
                        if delta < -EPS:
                            move = ("rel", e, 1)
                    if move is None:
                        cu = c[u]
                        for v in nb[u]:
                            b = where_r[v]
                            if b == a or (not full and stamp[b] <= t):
                                continue
                            rb = routes[b]
                            j = where_i[v]
                            lb = len(rb)
                            pv, xv = rb[j - 1], rb[(j + 1) % lb]
                            plb, pb = plen[b], pref[b]
                            len_b, ld_b = plb[-1], load[b]
                            base = pen_a + rpen[b]
                            cv_ = c[v]
                            # relocate u after v
                            add = cv_[u] + cu[xv] - cv_[xv]
                            if rem + add + pen_a_rem + pen(ld_b + du, len_b + add) - base < -EPS:
                                move = ("rel", b, j + 1)
                                break
                            # relocate u before v
                            add = c[pv][u] + cu[v] - c[pv][v]
                            if rem + add + pen_a_rem + pen(ld_b + du, len_b + add) - base < -EPS:
                                move = ("rel", b, j)
                                break
                            # swap u and v
                            dv = d[v]
                            da = c[pu][v] + cv_[xu] - c[pu][u] - cu[xu]
                            db = c[pv][u] + cu[xv] - c[pv][v] - cv_[xv]
                            if (da + db + pen(ld_a - du + dv, len_a + da) +
                                    pen(ld_b - dv + du, len_b + db) - base < -EPS):
                                move = ("swap", b, j)
                                break
                            # 2-opt* variant 2: edges (u, v) and (next(u), next(v)), tails reversed
                            ln_a = pla[i] + cu[v] + plb[j]
                            ln_b = (len_a - pla[i + 1]) + c[xu][xv] + (len_b - plb[j + 1])
                            ld_na = pa[i] + pb[j]
                            if (ln_a + ln_b - len_a - len_b + pen(ld_na, ln_a) +
                                    pen(ld_a + ld_b - ld_na, ln_b) - base < -EPS):
                                move = ("2opt2", b, j)
                                break
                            # 2-opt* variant 1: edges (u, v) and (prev(v), next(u)), tails exchanged
                            j1 = j - 1
                            ln_a = pla[i] + cu[v] + (len_b - plb[j1 + 1])
                            ln_b = plb[j1] + c[pv][xu] + (len_a - pla[i + 1])
                            ld_na = pa[i] + (ld_b - pb[j1])
                            if (ln_a + ln_b - len_a - len_b + pen(ld_na, ln_a) +
                                    pen(ld_a + ld_b - ld_na, ln_b) - base < -EPS):
                                move = ("2opt1", b, j)
                                break
                    if move is None:
                        tested[u] = clock
                        continue
                    kind, b, j = move
                    rb = routes[b]
                    if kind == "rel":
                        del ra[i]
                        rb.insert(j, u)
                    elif kind == "swap":
                        v = rb[j]
                        ra[i], rb[j] = v, u
                    elif kind == "2opt2":
                        na = ra[:i + 1] + rb[j:0:-1]
                        nb_ = [0] + ra[:i:-1] + rb[j + 1:]
                        ra[:], rb[:] = na, nb_
                    else:
                        j1 = j - 1
                        na = ra[:i + 1] + rb[j1 + 1:]
                        nb_ = rb[:j1 + 1] + ra[i + 1:]
                        ra[:], rb[:] = na, nb_
                    touch(a, b)
                    any_move = True

            # intra-route 2-opt / 3-opt on routes not yet at their local optimum
            changed = []
            for a, r in enumerate(routes):
                if len(r) < 4:
                    continue
                key = tuple(r)
                if key in done:
                    continue
                route_changed = False
                imp = True
                while imp:
                    imp = tsp.two_opt(r, c)
                    if not imp:
                        imp = tsp.three_opt_np(r, cmat) if sym else None
                        if imp is None:
                            imp = tsp.three_opt(r, c)
                    route_changed = route_changed or imp
                done.add(tuple(r))
                if route_changed:
                    changed.append(a)
            if not changed:
                break
            touch(*changed)

        routes = [r for r in routes if len(r) > 1]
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
