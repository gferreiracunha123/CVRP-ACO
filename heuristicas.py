import random as rd
import time
from copy import deepcopy

import numpy as np

import ls_kernels
import tsp
from cvrp import CVRP

# Moves must improve by more than this to be accepted (costs are integers, so any real gain qualifies)
EPS = 1e-3


class Heuristicas:

    def __init__(self, cvrp: CVRP, plot=False):
        self.cvrp = cvrp
        self.plot = plot
        self.tabu_list = None
        # Granular neighborhoods: when set, moves only pair a customer with its `granular` nearest customers
        self.granular = None
        self._nb = None
        # Maximum route length in scaled cost units (None = unconstrained, e.g. A/B sets)
        self.L = cvrp.max_length_scaled
        # Routes already at a 2-opt/3-opt local optimum (both moves are deterministic, so skipping is exact)
        self._intra_done = set()
        # The vectorized 3-opt assumes a symmetric matrix (true for EUC_2D instances)
        self._sym = bool(np.array_equal(cvrp.c, cvrp.c.T))
        self._ls = None  # granular-neighborhood state of the running VND (see _ls_state)
        self._c_np = np.ascontiguousarray(cvrp.c, dtype=np.int64)  # for the numba kernels

    def _rlen(self, r):
        """Closed length of one route (depot return included), in scaled cost units."""
        c = self.cvrp.cl
        return sum(c[r[i - 1]][r[i]] for i in range(len(r)))

    def set_granular(self, k):
        """Enable (k > 0) or disable (None/0) granular neighborhoods and candidate-list construction."""
        self.granular = k if k else None
        self._nb = self.cvrp.neighbors(k).tolist() if self.granular else None

    # ------------------------------------------------------------------ neighborhoods
    # All neighborhoods modify `route` (a list of routes) in place and return (changed, cost).
    # Hot loops read the cost matrix through `cvrp.cl` (nested lists) for speed.

    def intra_route(self, route, cost=0):
        c = self.cvrp.cl
        cmat = self._c_np
        chg = False
        done = self._intra_done
        if len(done) > 200000:
            done.clear()
        st = getattr(self, "_ls", None)
        if st is not None and st["sol"] is not route:
            st = None
        for idx, r in enumerate(route):
            key = tuple(r)
            if key in done:
                continue
            # numba port of the 2-opt/3-opt loop (exact, see ls_kernels and ADR 0005)
            arr = np.array(r, dtype=np.int64)
            route_changed = ls_kernels.intra_opt(arr, cmat)
            if route_changed:
                r[:] = arr.tolist()
                chg = True
            if route_changed:
                self._touch(st, idx)
            done.add(tuple(r))
        if chg:
            cost = self.cvrp.route_cost(route)
        assert self.cvrp.is_feasible(route)
        return chg, cost

    def _arg_best_insection(self, route, v):
        c = self.cvrp.cl
        n = len(route)
        cv = c[v]
        min_arg = n
        min_val = c[route[-1]][v] + cv[route[0]] - c[route[-1]][route[0]]
        prev = route[0]
        for i in range(1, n):
            cur = route[i]
            dlt = c[prev][v] + cv[cur] - c[prev][cur]
            if dlt < min_val:
                min_val = dlt
                min_arg = i
            prev = cur
        return min_arg, min_val

    def replace(self, route, cost=0):
        q = self.cvrp.q
        c = self.cvrp.cl
        d = self.cvrp.dl
        chg = False

        load = [sum(d[v] for v in r) for r in route]
        L = self.L
        rlen = [self._rlen(r) for r in route] if L is not None else None

        while True:
            imp = False
            for a, ra in enumerate(route):
                for i, vi in enumerate(ra[1:], start=1):  # skip the depot
                    prv, nxt = ra[i - 1], ra[(i + 1) % len(ra)]
                    rem_cost = c[prv][nxt] - c[prv][vi] - c[vi][nxt]
                    if rem_cost > -EPS:
                        continue

                    min_val = np.inf
                    min_arg = None
                    for b, rb in enumerate(route):
                        if load[b] + d[vi] <= q and a != b:
                            insert_pos, add_cost = self._arg_best_insection(rb, vi)
                            if L is not None and rlen[b] + add_cost > L:
                                continue  # the cheapest insertion is also the shortest one
                            if add_cost < min_val and add_cost + rem_cost < -EPS:
                                if self.tabu_list is not None:
                                    if self._is_tabu(set(ra) - {vi}, cost + add_cost + rem_cost) or self._is_tabu(
                                            rb + [vi], cost + add_cost + rem_cost):
                                        continue
                                min_val = add_cost
                                min_arg = b, insert_pos
                                if min_val < EPS:
                                    break

                    if min_arg is not None and min_val + rem_cost < -EPS:
                        del ra[i]
                        load[a] -= d[vi]
                        route[min_arg[0]].insert(min_arg[1], vi)
                        load[min_arg[0]] += d[vi]
                        if L is not None:
                            rlen[a] += rem_cost
                            rlen[min_arg[0]] += min_val
                        chg = imp = True
                        cost += min_val + rem_cost
                        break

            if not imp:
                break

        assert self.cvrp.is_feasible(route)
        return chg, cost

    def swap(self, route, cost=0):
        q = self.cvrp.q
        c = self.cvrp.cl
        d = self.cvrp.dl
        chg = False

        load = [sum(d[v] for v in r) for r in route]
        L = self.L
        rlen = [self._rlen(r) for r in route] if L is not None else None

        while True:
            imp = False
            for a in range(1, len(route)):
                ra = route[a]
                la = len(ra)
                for i in range(1, la):
                    vi = ra[i]
                    pa, na = ra[i - 1], ra[(i + 1) % la]
                    # removal gain of vi from route a (constant over the inner loops)
                    out_a = c[pa][vi] + c[vi][na]
                    for b in range(a):
                        rb = route[b]
                        lb = len(rb)
                        for j in range(1, lb):
                            vj = rb[j]
                            pb, nb = rb[j - 1], rb[(j + 1) % lb]
                            delta = (c[pa][vj] + c[vj][na] - out_a +
                                     c[pb][vi] + c[vi][nb] - c[pb][vj] - c[vj][nb])
                            if delta < -EPS and load[a] + d[vj] - d[vi] <= q and load[b] + d[vi] - d[vj] <= q:
                                if L is not None:
                                    da = c[pa][vj] + c[vj][na] - out_a
                                    if rlen[a] + da > L or rlen[b] + delta - da > L:
                                        continue
                                if self.tabu_list is not None:
                                    if self._is_tabu(ra, cost + delta) or self._is_tabu(rb, cost + delta):
                                        continue
                                if L is not None:
                                    rlen[a] += da
                                    rlen[b] += delta - da
                                ra[i], rb[j] = vj, vi
                                load[a] += d[vj] - d[vi]
                                load[b] += d[vi] - d[vj]
                                chg = imp = True
                                cost += delta
                                break
                        if imp:
                            break
                    if imp:
                        break
                if imp:
                    break

            if not imp:
                break

        assert self.cvrp.is_feasible(route)
        return chg, cost

    @staticmethod
    def _prefix_loads(r, d):
        acc = 0
        out = []
        for v in r:
            acc += d[v]
            out.append(acc)
        return out

    def two_opt_star(self, route, cost=0):
        q = self.cvrp.q
        c = self.cvrp.cl
        d = self.cvrp.dl
        chg = False

        while True:
            imp = False

            for a in range(1, len(route)):
                ra = route[a]
                if len(ra) < 3:
                    continue
                pa = self._prefix_loads(ra, d)  # pa[i] = load of ra[0..i]
                total_a = pa[-1]

                for i in range(1, len(ra)):
                    vi = ra[i]
                    vni = ra[(i + 1) % len(ra)]
                    head_a, tail_a = pa[i], total_a - pa[i]
                    c_vi_vni = c[vi][vni]

                    for b in range(a):
                        rb = route[b]
                        if len(rb) < 3:
                            continue
                        pb = self._prefix_loads(rb, d)
                        total_b = pb[-1]

                        for j in range(1, len(rb)):
                            vj = rb[j]
                            vnj = rb[(j + 1) % len(rb)]
                            head_b, tail_b = pb[j], total_b - pb[j]
                            base = c_vi_vni + c[vj][vnj]

                            delta = c[vj][vni] + c[vi][vnj] - base
                            if delta < -EPS and head_a + tail_b <= q and head_b + tail_a <= q:
                                na = ra[0:i + 1] + rb[j + 1:]
                                nb = rb[0:j + 1] + ra[i + 1:]
                                if self.L is not None and (self._rlen(na) > self.L or self._rlen(nb) > self.L):
                                    na = None
                                if na is not None and self.tabu_list is not None:
                                    if self._is_tabu(na, cost + delta) or self._is_tabu(nb, cost + delta):
                                        continue
                                if na is not None:
                                    ra[:] = na
                                    rb[:] = nb
                                    chg = imp = True
                                    cost += delta
                                    if self.plot:
                                        self.cvrp.plot(routes=route + [ra], clear_edges=True, stop=False)
                                    break

                            delta = c[vnj][vni] + c[vi][vj] - base
                            if delta < -EPS and head_a + head_b <= q and tail_b + tail_a <= q:
                                na = ra[:i + 1] + rb[j:0:-1]
                                nb = [0] + ra[:i:-1] + rb[j + 1:]
                                if self.L is not None and (self._rlen(na) > self.L or self._rlen(nb) > self.L):
                                    continue
                                if self.tabu_list is not None:
                                    if self._is_tabu(na, cost + delta) or self._is_tabu(nb, cost + delta):
                                        continue
                                ra[:] = na
                                rb[:] = nb
                                chg = imp = True
                                cost += delta
                                if self.plot:
                                    self.cvrp.plot(routes=route + [ra], clear_edges=True, stop=False)
                                break

                        if imp:
                            break

                    if imp:
                        break

            if not imp:
                break

        assert self.cvrp.is_feasible(route)
        return chg, cost

    # ------------------------------------------------------------------ granular neighborhoods
    # Same moves as swap / replace / two_opt_star, but each customer is only paired with its nearest
    # customers (self._nb). Used for large instances, where the full O(n^2) scans dominate the run time.

    @staticmethod
    def _positions(route, n):
        where_r = [-1] * n
        where_i = [-1] * n
        for a, r in enumerate(route):
            for i in range(1, len(r)):
                where_r[r[i]] = a
                where_i[r[i]] = i
        return where_r, where_i

    @staticmethod
    def _reindex(route, a, where_r, where_i):
        r = route[a]
        for i in range(1, len(r)):
            where_r[r[i]] = a
            where_i[r[i]] = i

    @staticmethod
    def _prefix_lengths(r, c):
        """out[i] = length from the depot to r[i] along the route; out[len(r)] = closed length."""
        acc = 0
        out = [0]
        for i in range(1, len(r)):
            acc += c[r[i - 1]][r[i]]
            out.append(acc)
        out.append(acc + c[r[-1]][r[0]])
        return out

    def _ls_state(self, route, name):
        """Route modification stamps shared by the granular neighborhoods during one VND call.

        A pair (customer, neighbor) is re-evaluated only if one of their two routes changed since the
        customer's last evaluation that found no move (the move delta and feasibility depend only on
        those two routes, so skipping is exact). Returns (stamp, tested) or (None, None) outside VND."""
        st = getattr(self, "_ls", None)
        if st is None or st["sol"] is not route:
            return None, None
        tested = st["tested"].setdefault(name, [-1] * self.cvrp.n)
        return st, tested

    def _touch(self, st, *routes):
        if st is not None:
            st["clock"] += 1
            for r_id in routes:
                st["stamp"][r_id] = st["clock"]

    def swap_granular(self, route, cost=0):
        q, c, d, nb, n = self.cvrp.q, self.cvrp.cl, self.cvrp.dl, self._nb, self.cvrp.n
        chg = False
        load = [sum(d[v] for v in r) for r in route]
        L = self.L
        rlen = [self._rlen(r) for r in route] if L is not None else None
        where_r, where_i = self._positions(route, n)
        st, tested = self._ls_state(route, "swap")
        stamp = st["stamp"] if st is not None else None
        while True:
            imp = False
            for vi in range(1, n):
                a, i = where_r[vi], where_i[vi]
                t = tested[vi] if st is not None else -1
                full = stamp is None or stamp[a] > t
                blocked = False
                ra = route[a]
                la = len(ra)
                pa, na = ra[i - 1], ra[(i + 1) % la]
                out_a = c[pa][vi] + c[vi][na]
                moved = False
                for vj in nb[vi]:
                    b = where_r[vj]
                    if b == a or (not full and stamp[b] <= t):
                        continue
                    rb = route[b]
                    j = where_i[vj]
                    lb = len(rb)
                    pb, nbj = rb[j - 1], rb[(j + 1) % lb]
                    delta = (c[pa][vj] + c[vj][na] - out_a +
                             c[pb][vi] + c[vi][nbj] - c[pb][vj] - c[vj][nbj])
                    if delta < -EPS and load[a] + d[vj] - d[vi] <= q and load[b] + d[vi] - d[vj] <= q:
                        if L is not None:
                            da = c[pa][vj] + c[vj][na] - out_a
                            if rlen[a] + da > L or rlen[b] + delta - da > L:
                                continue
                        if self.tabu_list is not None:
                            if self._is_tabu(ra, cost + delta) or self._is_tabu(rb, cost + delta):
                                blocked = True
                                continue
                        if L is not None:
                            rlen[a] += da
                            rlen[b] += delta - da
                        ra[i], rb[j] = vj, vi
                        where_r[vi], where_r[vj] = b, a
                        where_i[vi], where_i[vj] = j, i
                        load[a] += d[vj] - d[vi]
                        load[b] += d[vi] - d[vj]
                        cost += delta
                        chg = imp = moved = True
                        self._touch(st, a, b)
                        break
                if st is not None and not moved and not blocked:
                    tested[vi] = st["clock"]
            if not imp:
                break
        assert self.cvrp.is_feasible(route)
        return chg, cost

    def replace_granular(self, route, cost=0):
        q, c, d, nb, n = self.cvrp.q, self.cvrp.cl, self.cvrp.dl, self._nb, self.cvrp.n
        chg = False
        load = [sum(d[v] for v in r) for r in route]
        L = self.L
        rlen = [self._rlen(r) for r in route] if L is not None else None
        where_r, where_i = self._positions(route, n)
        st, tested = self._ls_state(route, "replace")
        stamp = st["stamp"] if st is not None else None
        while True:
            imp = False
            for vi in range(1, n):
                a, i = where_r[vi], where_i[vi]
                ra = route[a]
                prv, nxt = ra[i - 1], ra[(i + 1) % len(ra)]
                rem_cost = c[prv][nxt] - c[prv][vi] - c[vi][nxt]
                if rem_cost > -EPS:
                    continue
                t = tested[vi] if st is not None else -1
                full = stamp is None or stamp[a] > t
                best_val, best_arg = np.inf, None
                for vj in nb[vi]:
                    b = where_r[vj]
                    if b == a or load[b] + d[vi] > q or (not full and stamp[b] <= t):
                        continue
                    rb = route[b]
                    j = where_i[vj]
                    room = L - rlen[b] if L is not None else np.inf
                    p = rb[j - 1]
                    add = c[p][vi] + c[vi][vj] - c[p][vj]  # insert before vj
                    if add < best_val and add <= room:
                        best_val, best_arg = add, (b, j)
                    nx = rb[(j + 1) % len(rb)]
                    add = c[vj][vi] + c[vi][nx] - c[vj][nx]  # insert after vj
                    if add < best_val and add <= room:
                        best_val, best_arg = add, (b, j + 1)
                if best_arg is None or best_val + rem_cost >= -EPS:
                    if st is not None:
                        tested[vi] = st["clock"]
                    continue
                b, pos = best_arg
                if self.tabu_list is not None:
                    new_cost = cost + best_val + rem_cost
                    if self._is_tabu(set(ra) - {vi}, new_cost) or self._is_tabu(route[b] + [vi], new_cost):
                        continue
                del ra[i]
                route[b].insert(pos, vi)
                load[a] -= d[vi]
                load[b] += d[vi]
                if L is not None:
                    rlen[a] += rem_cost
                    rlen[b] += best_val
                self._reindex(route, a, where_r, where_i)
                self._reindex(route, b, where_r, where_i)
                self._touch(st, a, b)
                cost += best_val + rem_cost
                chg = imp = True
            if not imp:
                break
        assert self.cvrp.is_feasible(route)
        return chg, cost

    def two_opt_star_granular(self, route, cost=0):
        q, c, d, nb, n = self.cvrp.q, self.cvrp.cl, self.cvrp.dl, self._nb, self.cvrp.n
        L = self.L
        chg = False
        where_r, where_i = self._positions(route, n)
        pref = [self._prefix_loads(r, d) for r in route]
        plen = [self._prefix_lengths(r, c) for r in route] if L is not None else None
        st, tested = self._ls_state(route, "two_opt_star")
        stamp = st["stamp"] if st is not None else None
        while True:
            imp = False
            for vi in range(1, n):
                a, i = where_r[vi], where_i[vi]
                t = tested[vi] if st is not None else -1
                full = stamp is None or stamp[a] > t
                blocked = False
                ra = route[a]
                vni = ra[(i + 1) % len(ra)]
                head_a = pref[a][i]
                tail_a = pref[a][-1] - head_a
                c_vi_vni = c[vi][vni]
                if L is not None:
                    pla = plen[a]
                    len_a, hl_a, tl_a = pla[-1], pla[i], pla[-1] - pla[i + 1]
                for u in nb[vi]:
                    b = where_r[u]
                    if b == a or (not full and stamp[b] <= t):
                        continue
                    rb = route[b]
                    lb = len(rb)
                    p = where_i[u]
                    pb = pref[b]
                    if L is not None:
                        plb = plen[b]
                        len_b = plb[-1]
                    choice = None
                    # Variant 2: new edges (vi, u) and (vni, next(u)); tails reversed
                    j = p
                    vnj = rb[(j + 1) % lb]
                    delta = c[vnj][vni] + c[vi][u] - c_vi_vni - c[u][vnj]
                    if delta < -EPS and head_a + pb[j] <= q and tail_a + (pb[-1] - pb[j]) <= q:
                        ok = True
                        if L is not None:
                            # na = head_a + (vi,u) + reversed head_b; nb = reversed tail_a + (vni,vnj) + tail_b
                            ok = (hl_a + c[vi][u] + plb[j] <= L and
                                  tl_a + c[vni][vnj] + len_b - plb[j + 1] <= L)
                        if ok:
                            cand_a, cand_b = ra[:i + 1] + rb[j:0:-1], [0] + ra[:i:-1] + rb[j + 1:]
                            if self.tabu_list is not None and (self._is_tabu(cand_a, cost + delta) or
                                                               self._is_tabu(cand_b, cost + delta)):
                                blocked = True
                            else:
                                choice = delta, cand_a, cand_b
                    # Variant 1: new edges (vi, u) and (prev(u), vni); tails exchanged
                    j = p - 1
                    if choice is None and j >= 1:
                        vj = rb[j]
                        delta = c[vj][vni] + c[vi][u] - c_vi_vni - c[vj][u]
                        if delta < -EPS and head_a + (pb[-1] - pb[j]) <= q and pb[j] + tail_a <= q:
                            ok = True
                            if L is not None:
                                ok = (hl_a + c[vi][u] + len_b - plb[j + 1] <= L and
                                      plb[j] + c[vj][vni] + tl_a <= L)
                            if ok:
                                cand_a, cand_b = ra[0:i + 1] + rb[j + 1:], rb[0:j + 1] + ra[i + 1:]
                                if self.tabu_list is not None and (self._is_tabu(cand_a, cost + delta) or
                                                                   self._is_tabu(cand_b, cost + delta)):
                                    blocked = True
                                else:
                                    choice = delta, cand_a, cand_b
                    if choice is None:
                        continue
                    delta, ra[:], rb[:] = choice
                    for r_id in (a, b):
                        self._reindex(route, r_id, where_r, where_i)
                        pref[r_id] = self._prefix_loads(route[r_id], d)
                        if L is not None:
                            plen[r_id] = self._prefix_lengths(route[r_id], c)
                    self._touch(st, a, b)
                    cost += delta
                    chg = imp = True
                    break
                else:
                    if st is not None and not blocked:
                        tested[vi] = st["clock"]
            if not imp:
                break
        assert self.cvrp.is_feasible(route)
        return chg, cost

    def VND(self, sol, cost=None):
        """
        Variable Neighborhood Descent
        :param sol: Solução (lista de listas)
        :param cost: Custo atual da solução
        :return: tupla (custo, solução)
        """
        if cost is None:
            cost = self.cvrp.route_cost(sol)

        if self.granular:
            neighborhoods = [self.swap_granular, self.replace_granular, self.two_opt_star_granular,
                             self.intra_route]
        else:
            neighborhoods = [self.swap, self.replace, self.two_opt_star, self.intra_route]

        saved = getattr(self, "_ls", None)
        self._ls = {"sol": sol, "clock": 0, "stamp": [0] * len(sol), "tested": {}} if self.granular else None
        try:
            while True:
                np.random.shuffle(neighborhoods)
                imp = False

                for neighborhood in neighborhoods:
                    imp, cost = neighborhood(sol, cost)
                    if imp:
                        break

                if not imp:
                    break
        finally:
            self._ls = saved

        # drop empty routes
        sol = [route for route in sol if len(route) > 1]

        assert self.cvrp.is_feasible(sol)
        assert cost == self.cvrp.route_cost(sol)
        return cost, sol

    # ------------------------------------------------------------------ tabu search

    def _shake(self, sol, cost, k=1, tenure=0):
        """
        Perturba a solução destruindo rotas e reconstruindo com algoritmo de saving
        As rotas destruídas se tornam tabus e não poderão ser reconstruídas

        :param sol: Solução (lista de listas)
        :param k: número de rotas a serem destruídas (limitado ao número de rotas)
        :param tenure: tamanho máximo da lista tabu, usado quando self.tabu_list não é None
        :return: tupla (custo, solução)
        """
        destruct_list = rd.sample(range(len(sol)), min(k, len(sol)))
        v = []

        for r in sorted(destruct_list, reverse=True):
            v.extend(sol[r][1:])
            if self.tabu_list is not None:
                self.tabu_list.append((set(sol[r]), cost))
                if len(self.tabu_list) > tenure:
                    del self.tabu_list[0]
            del sol[r]

        # trivial routes for the customers left without a route
        sol.extend([[0, i] for i in v])
        cost = self.cvrp.route_cost(sol)
        return cost, sol

    def _is_tabu(self, r, cost: float):
        if not isinstance(r, set):
            r = set(r)
        for s, c in self.tabu_list:
            if s == r and c <= cost:
                return True
        return False

    def tabu_search(self, ite: int, k: int, tenure: int, reset_factor=1.05, cost: int = None,
                    sol=None):

        self.tabu_list = []
        best_cost = cost
        best_sol = sol
        current_sol = deepcopy(best_sol)
        current_cost = best_cost
        for i in range(ite):
            current_cost, current_sol = self._shake(current_sol, current_cost, k, tenure)
            current_cost, current_sol = self.VND(current_sol, current_cost)
            if best_cost > current_cost:
                self.tabu_list.clear()
                best_cost = current_cost
                best_sol = deepcopy(current_sol)
            elif best_cost * reset_factor < current_cost:
                self.tabu_list.clear()
                current_sol = deepcopy(best_sol)
        self.tabu_list = None
        return best_cost, best_sol

    # ------------------------------------------------------------------ route elimination

    def _insert_all(self, routes, customers):
        """Cheapest feasible insertion (capacity and length) of each customer, largest demand first.
        Modifies `routes`; returns False if some customer fits nowhere."""
        c, d, q, L = self.cvrp.cl, self.cvrp.dl, self.cvrp.q, self.L
        load = [sum(d[v] for v in r) for r in routes]
        rlen = [self._rlen(r) for r in routes] if L is not None else None
        for v in sorted(customers, key=lambda x: -d[x]):
            best_add, best_pos = None, None
            for b, rb in enumerate(routes):
                if load[b] + d[v] > q:
                    continue
                pos, add = self._arg_best_insection(rb, v)
                if L is not None and rlen[b] + add > L:
                    continue
                if best_add is None or add < best_add:
                    best_add, best_pos = add, (b, pos)
            if best_pos is None:
                return False
            b, pos = best_pos
            routes[b].insert(pos, v)
            load[b] += d[v]
            if L is not None:
                rlen[b] += best_add
        return True

    def eliminate_route(self, sol, cost, rank=None, attempts=3):
        """Try to remove one of the `attempts` smallest routes: reinsert its customers in the other routes,
        then VND. Returns the first result that ranks better than (cost, sol), else (cost, sol)."""
        if rank is None:
            def rank(cst, _):
                return cst
        if len(sol) < 2:
            return cost, sol
        order = sorted(range(len(sol)), key=lambda a: (len(sol[a]), self._rlen(sol[a])))[:attempts]
        for a in order:
            trial = [list(r) for idx, r in enumerate(sol) if idx != a]
            if not self._insert_all(trial, sol[a][1:]):
                continue
            new_cost, trial = self.VND(trial)
            if rank(new_cost, trial) < rank(cost, sol):
                return new_cost, trial
        return cost, sol

    # ------------------------------------------------------------------ ant colony

    def _ant_run(self, weights: np.ndarray, greedy: bool = False):
        """Build one solution. Routes start at the depot and are extended, by roulette over
        `weights[current, candidate]` (or argmax when greedy), until no remaining customer fits."""
        n = self.cvrp.n
        d = self.cvrp.d
        q = self.cvrp.q

        nb = self.cvrp.neighbors(self.granular) if self.granular else None
        L = self.L
        cmat = self.cvrp.c
        back = cmat[:, 0]
        unvisited = np.ones(n, dtype=bool)
        unvisited[0] = False
        remaining = n - 1
        sol = []
        while remaining > 0:
            path = [0]
            v = 0
            load = 0
            length = 0
            while True:
                fits = unvisited & (d <= q - load)
                if L is not None:
                    # going to i and later returning to the depot must fit in the length limit
                    fits &= (length + cmat[v] + back) <= L
                cand = None
                if nb is not None:
                    # Candidate list: nearest customers of v that are still available
                    near = nb[v]
                    cand = near[fits[near]]
                if cand is None or cand.size == 0:
                    cand = np.flatnonzero(fits)
                if cand.size == 0:
                    break
                w = weights[v, cand]
                if greedy:
                    v = int(cand[np.argmax(w)])
                else:
                    cum = np.cumsum(w)
                    total = cum[-1]
                    if total > 0:
                        pos = int(np.searchsorted(cum, np.random.random() * total, side='right'))
                        v = int(cand[min(pos, cand.size - 1)])
                    else:
                        v = int(cand[np.random.randint(cand.size)])
                if L is not None:
                    length += cmat[path[-1], v]
                path.append(v)
                load += d[v]
                unvisited[v] = False
                remaining -= 1
            if len(path) == 1:
                raise ValueError("Instância inviável: cliente não cabe sozinho em uma rota (capacidade/comprimento)")
            sol.append(path)
        return sol

    @staticmethod
    def _deposit(trail, sol, amount):
        """Add `amount` of pheromone on every edge of `sol` (symmetric, closing edge included)."""
        for route in sol:
            for i in range(len(route)):
                a, b = route[i - 1], route[i]
                trail[a, b] += amount
                trail[b, a] += amount

    @staticmethod
    def _edges(sol):
        edges = set()
        for route in sol:
            for i in range(len(route)):
                a, b = route[i - 1], route[i]
                edges.add((a, b))
                edges.add((b, a))
        return edges

    def _normalize(self, sol):
        """Accept routes like [0, ..., 0] (e.g. from the GA) and return [[0, c1, ...], ...] or None."""
        if not sol:
            return None
        out = []
        for route in sol:
            customers = [int(v) for v in route if int(v) != 0]
            if customers:
                out.append([0] + customers)
        try:
            return out if self.cvrp.is_feasible(out) else None
        except (IndexError, ValueError):
            return None

    def ant_colony(self, sol, ite: int, ants: int, evapor=0.1, k=1, worst=False, elitist=False,
                   alpha=1.0, beta=2.0, patience=None, ls_iters=None, tenure=10, max_vehicles=None,
                   granular=None, time_limit=None, restart=None, eliminate=True,
                   ga=False, ga_pop=20, ga_every=1, ga_children=30, ga_init_children=None,
                   penalty=True, split_rate=0.5, trace=False):
        """MAX-MIN style ant colony with rank-based pheromone update.

        Every ant's solution is improved by VND; the best ant of each iteration is further
        improved by tabu search (`ls_iters` shake+VND rounds). Stops after `ite` iterations or
        `patience` iterations without improving the best solution.

        :param sol: optional initial solution (e.g. from the GA); used if feasible
        :param k: number of ranked iteration solutions that deposit pheromone; also routes destroyed by shake
        :param worst: extra evaporation on edges of the worst iteration solution not in the best
        :param elitist: the best-so-far solution also deposits pheromone every iteration
        :param max_vehicles: if given, solutions are ranked by (routes above the limit, cost), so a
            solution within the fleet size always beats one that exceeds it
        :param granular: candidate-list size for construction and neighborhoods (None = full scans)
        :param time_limit: stop (between ants) once this many seconds have elapsed
        :param restart: iterations without improvement after which the pheromone is reset to tau_max
            (MAX-MIN restart; the best solution is kept). None/0 disables it (it hurt short runs on A/B)
        :param eliminate: try route elimination on the iteration best
        :param ga: run the memetic GA (memetic_ga.MemeticGA): an evolved initial population before the
            colony, and `ga_children` children every `ga_every` iterations from an elite pool fed by the ants
        :param ga_pop: GA population size
        :param ga_init_children: children produced before the colony starts (default 2 * ga_pop)
        :param penalty: route elimination and GA education use the penalized local search
            (penalized_search.PenalizedSearch: capacity/length violations allowed with adaptive penalties)
        :param split_rate: probability of the GA using OX + Split instead of the sector crossover
        :param trace: print a "[trace]" line (elapsed time, iteration, cost) whenever the best improves;
            output only, the search is unchanged
        :return: (best_cost, best_routes, index of the last iteration executed)
        """
        print("Processando...")
        start = time.time()
        self.set_granular(granular)
        n = self.cvrp.n
        c = self.cvrp.c
        k = max(1, k)
        if patience is None:
            patience = max(10, ite // 3)
        if ls_iters is None:
            ls_iters = min(max(2, n // 10), 8)

        def elapsed():
            return time.time() - start

        deadline = time_limit if time_limit else None

        def rank(cost, s):
            excess = max(0, len(s) - max_vehicles) if max_vehicles else 0
            return excess, cost

        eta = 1.0 / np.maximum(c, 1).astype(float)
        np.fill_diagonal(eta, 0.0)
        eta_beta = eta ** beta

        # Initial reference: greedy (nearest-neighbor) construction + VND, or the given solution if better
        best_cost, best_route = self.VND(self._ant_run(eta_beta, greedy=True))
        initial = self._normalize(sol) if sol is not None else None
        if initial is not None:
            init_cost, initial = self.VND(initial)
            if rank(init_cost, initial) < rank(best_cost, best_route):
                best_cost, best_route = init_cost, initial

        ps = None
        if penalty:
            from penalized_search import PenalizedSearch
            ps = PenalizedSearch(self)

        population = None
        if ga:
            # Initial population: randomized constructions (heuristic only) + VND, then evolution
            from memetic_ga import MemeticGA
            population = MemeticGA(self, rank, pop_size=ga_pop, penalized=ps, split_rate=split_rate)
            population.add(best_cost, best_route)
            while len(population.population) < ga_pop and (deadline is None or elapsed() < deadline):
                population.add(*self.VND(self._ant_run(eta_beta)))
            population.evolve(ga_init_children if ga_init_children is not None else 2 * ga_pop,
                              deadline, elapsed)
            if rank(*population.best) < rank(best_cost, best_route):
                best_cost, best_route = population.best[0], deepcopy(population.best[1])
            print(f"AG inicial: melhor custo {best_cost / self.cvrp.cost_scale:.2f}")

        rank_weights = [k - r for r in range(k)]
        total_weight = sum(rank_weights) + (k if elitist else 0)

        def bounds(cost):
            t_max = total_weight / (evapor * cost)
            return t_max, t_max / (2.0 * n)

        tau_max, tau_min = bounds(best_cost)
        trail = np.full((n, n), tau_max)

        def log_best(it):
            if trace:
                print(f"[trace] t={elapsed():.0f}s it={it} cost={best_cost / self.cvrp.cost_scale:.2f} "
                      f"routes={len(best_route)}", flush=True)

        log_best(-1)

        num_iteracao = 0
        stall = 0
        for i in range(ite):
            num_iteracao = i
            weights = (trail if alpha == 1 else trail ** alpha) * eta_beta

            lista = []
            for _ in range(ants):
                ant_sol = self._ant_run(weights)
                lista.append(self.VND(ant_sol))
                if time_limit and time.time() - start > time_limit:
                    break
            lista.sort(key=lambda x: rank(*x))

            # Intensify the iteration best with tabu search (kept only if it ranks better)
            improved = self.tabu_search(ls_iters, k, tenure, 1.01, lista[0][0], deepcopy(lista[0][1]))
            if rank(*improved) < rank(*lista[0]):
                lista[0] = improved
            if eliminate:
                if ps is not None:
                    lista[0] = ps.eliminate_route(lista[0][1], lista[0][0], rank, attempts=2)
                else:
                    lista[0] = self.eliminate_route(lista[0][1], lista[0][0], rank, attempts=2)

            if population is not None:
                population.add(*lista[0])
                if (i + 1) % ga_every == 0:
                    child = population.evolve(ga_children, deadline, elapsed)
                    if child is not None and rank(*child) < rank(*lista[0]):
                        lista[0] = child

            if rank(*lista[0]) < rank(best_cost, best_route):
                best_cost, best_route = lista[0][0], deepcopy(lista[0][1])
                tau_max, tau_min = bounds(best_cost)
                stall = 0
                log_best(i)
            else:
                stall += 1

            # Evaporation
            trail *= (1 - evapor)

            # Rank-based reinforcement: the r-th best ant deposits (k - r) / cost
            for (cost, s), w in zip(lista, rank_weights):
                self._deposit(trail, s, w / cost)
            if elitist:
                self._deposit(trail, best_route, k / best_cost)
            if worst and len(lista) > 1:
                best_edges = self._edges(best_route)
                for a, b in self._edges(lista[-1][1]) - best_edges:
                    trail[a, b] *= (1 - evapor)

            np.clip(trail, tau_min, tau_max, out=trail)

            # MAX-MIN restart: forget the converged trail, keep the best solution
            if restart and stall > 0 and stall % restart == 0:
                trail.fill(tau_max)

            if stall >= patience:
                break
            if time_limit and time.time() - start > time_limit:
                print(f"Limite de tempo atingido na iteração {i}")
                break

        return best_cost, best_route, num_iteracao
