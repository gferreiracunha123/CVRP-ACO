import random as rd
from copy import deepcopy

import numpy as np

import tsp
from cvrp import CVRP

# Moves must improve by more than this to be accepted (costs are integers, so any real gain qualifies)
EPS = 1e-3


class Heuristicas:

    def __init__(self, cvrp: CVRP, plot=False):
        self.cvrp = cvrp
        self.plot = plot
        self.tabu_list = None

    # ------------------------------------------------------------------ neighborhoods
    # All neighborhoods modify `route` (a list of routes) in place and return (changed, cost).
    # Hot loops read the cost matrix through `cvrp.cl` (nested lists) for speed.

    def intra_route(self, route, cost=0):
        c = self.cvrp.cl
        chg = False
        for r in route:
            imp = True
            while imp:
                imp = tsp.two_opt(r, c)
                if not imp:
                    imp = tsp.three_opt(r, c)
                if imp:
                    chg = True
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
                                if self.tabu_list is not None:
                                    if self._is_tabu(ra, cost + delta) or self._is_tabu(rb, cost + delta):
                                        continue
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

                            delta = c[vnj][vni] + c[vi][vj] - base
                            if delta < -EPS and head_a + head_b <= q and tail_b + tail_a <= q:
                                na = ra[:i + 1] + rb[j:0:-1]
                                nb = [0] + ra[:i:-1] + rb[j + 1:]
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

    def VND(self, sol, cost=None):
        """
        Variable Neighborhood Descent
        :param sol: Solução (lista de listas)
        :param cost: Custo atual da solução
        :return: tupla (custo, solução)
        """
        if cost is None:
            cost = self.cvrp.route_cost(sol)

        neighborhoods = [self.swap, self.replace, self.two_opt_star, self.intra_route]

        while True:
            np.random.shuffle(neighborhoods)
            imp = False

            for neighborhood in neighborhoods:
                imp, cost = neighborhood(sol, cost)
                if imp:
                    break

            if not imp:
                break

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

    # ------------------------------------------------------------------ ant colony

    def _ant_run(self, weights: np.ndarray, greedy: bool = False):
        """Build one solution. Routes start at the depot and are extended, by roulette over
        `weights[current, candidate]` (or argmax when greedy), until no remaining customer fits."""
        n = self.cvrp.n
        d = self.cvrp.d
        q = self.cvrp.q

        unvisited = np.ones(n, dtype=bool)
        unvisited[0] = False
        remaining = n - 1
        sol = []
        while remaining > 0:
            path = [0]
            v = 0
            load = 0
            while True:
                cand = np.flatnonzero(unvisited & (d <= q - load))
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
                path.append(v)
                load += d[v]
                unvisited[v] = False
                remaining -= 1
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
                   alpha=1.0, beta=2.0, patience=None, ls_iters=None, tenure=10, max_vehicles=None):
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
        :return: (best_cost, best_routes, index of the last iteration executed)
        """
        print("Processando...")
        n = self.cvrp.n
        c = self.cvrp.c
        k = max(1, k)
        if patience is None:
            patience = max(10, ite // 3)
        if ls_iters is None:
            ls_iters = max(2, n // 10)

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

        rank_weights = [k - r for r in range(k)]
        total_weight = sum(rank_weights) + (k if elitist else 0)

        def bounds(cost):
            t_max = total_weight / (evapor * cost)
            return t_max, t_max / (2.0 * n)

        tau_max, tau_min = bounds(best_cost)
        trail = np.full((n, n), tau_max)

        num_iteracao = 0
        stall = 0
        for i in range(ite):
            num_iteracao = i
            weights = (trail if alpha == 1 else trail ** alpha) * eta_beta

            lista = []
            for _ in range(ants):
                ant_sol = self._ant_run(weights)
                lista.append(self.VND(ant_sol))
            lista.sort(key=lambda x: rank(*x))

            # Intensify the iteration best with tabu search (kept only if it ranks better)
            improved = self.tabu_search(ls_iters, k, tenure, 1.01, lista[0][0], deepcopy(lista[0][1]))
            if rank(*improved) < rank(*lista[0]):
                lista[0] = improved

            if rank(*lista[0]) < rank(best_cost, best_route):
                best_cost, best_route = lista[0][0], deepcopy(lista[0][1])
                tau_max, tau_min = bounds(best_cost)
                stall = 0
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

            if stall >= patience:
                break

        return best_cost, best_route, num_iteracao
