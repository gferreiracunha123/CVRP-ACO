"""Memetic genetic algorithm that shares the ACO solution model (cvrp.CVRP / heuristicas.Heuristicas).

Solutions are lists of routes [0, c1, c2, ...] (0-based, depot first, implicit return), with integer
scaled costs, so every child respects exactly the same constraints as the ACO (capacity and, when the
instance has one, maximum route length).

Operators:
- crossover: sector route exchange. A random route of parent B plus its angular neighbours (around
  the depot) are copied whole into parent A, after removing their customers from A's routes. This is
  the "biggest overlap" idea of the legacy GA (cvrp_ag_advancedga.py) adapted to keep feasibility.
- crossover (alternative, `split_rate`): order crossover (OX) on the parents' giant tours (routes
  sorted by angle around the depot, customers concatenated) followed by Split, the optimal division
  of the tour into routes (soft limits: excess load/length charged with the current penalties).
- mutation: relocate a random customer to a random feasible position in another route.
- education: penalized local search (penalized_search.PenalizedSearch) with repair when a
  PenalizedSearch is given, else the feasible-only VND used by the ants; then route elimination.
- replacement: steady state; a child enters if it is not a duplicate and beats the worst member.
"""
import math
import random as rd
from copy import deepcopy


class MemeticGA:

    def __init__(self, heuristicas, rank, pop_size=20, mutation_rate=0.3, elimination_rate=0.3,
                 penalized=None, split_rate=0.5):
        """
        :param heuristicas: Heuristicas bound to the instance (provides VND, feasibility, costs)
        :param rank: function (cost, routes) -> sortable key; lower is better (fleet-aware ranking)
        :param penalized: PenalizedSearch used for education/elimination (None = feasible-only VND)
        :param split_rate: probability of OX + Split instead of the sector crossover (needs `penalized`)
        """
        self.h = heuristicas
        self.cvrp = heuristicas.cvrp
        self.rank = rank
        self.pop_size = pop_size
        self.mutation_rate = mutation_rate
        self.elimination_rate = elimination_rate
        self.ps = penalized
        self.split_rate = split_rate if penalized is not None else 0.0
        self.population = []  # list of (cost, routes), kept sorted by rank
        depot = self.cvrp.coord[0]
        self._angle = [math.atan2(y - depot[1], x - depot[0]) for x, y in self.cvrp.coord]

    # ------------------------------------------------------------------ population

    @staticmethod
    def _signature(routes):
        return frozenset(tuple(r[1:]) for r in routes)

    def add(self, cost, routes):
        """Insert a solution if it is new and better than the worst member. Returns True if inserted."""
        sig = self._signature(routes)
        for c, r in self.population:
            if c == cost and self._signature(r) == sig:
                return False
        if len(self.population) >= self.pop_size:
            if self.rank(cost, routes) >= self.rank(*self.population[-1]):
                return False
            self.population.pop()
        self.population.append((cost, deepcopy(routes)))
        self.population.sort(key=lambda x: self.rank(*x))
        return True

    @property
    def best(self):
        return self.population[0]

    def _tournament(self):
        a, b = rd.sample(range(len(self.population)), 2) if len(self.population) > 1 else (0, 0)
        return self.population[min(a, b)][1]  # population is sorted: lower index ranks better

    # ------------------------------------------------------------------ operators

    def _route_angle(self, route):
        sx = sum(math.cos(self._angle[v]) for v in route[1:])
        sy = sum(math.sin(self._angle[v]) for v in route[1:])
        return math.atan2(sy, sx)

    def crossover(self, parent_a, parent_b, require_feasible=True):
        """Sector route exchange; returns the child (None if infeasible and `require_feasible`)."""
        routes_b = [r for r in parent_b if len(r) > 1]
        if not routes_b:
            return None
        angles = [self._route_angle(r) for r in routes_b]
        pivot = rd.randrange(len(routes_b))
        count = rd.randint(1, max(1, len(routes_b) // 3))

        def angular_distance(i):
            diff = abs(angles[i] - angles[pivot]) % (2 * math.pi)
            return min(diff, 2 * math.pi - diff)

        chosen = sorted(range(len(routes_b)), key=angular_distance)[:count]
        moved = set()
        for i in chosen:
            moved.update(routes_b[i][1:])

        child = []
        for r in parent_a:
            kept = [v for v in r[1:] if v not in moved]
            if kept:
                child.append([0] + kept)
        child.extend(list(routes_b[i]) for i in chosen)
        if not require_feasible:
            return child
        try:
            return child if self.cvrp.is_feasible(child) else None
        except (IndexError, ValueError):
            return None

    def giant_tour(self, routes):
        """Customers of all routes concatenated, routes ordered by angle around the depot."""
        tour = []
        for r in sorted((r for r in routes if len(r) > 1), key=self._route_angle):
            tour.extend(r[1:])
        return tour

    @staticmethod
    def order_crossover(tour_a, tour_b):
        """OX: copy a random segment of tour_a, fill the rest in tour_b's order (from after the segment)."""
        m = len(tour_a)
        i, j = sorted(rd.sample(range(m), 2))
        child = [None] * m
        child[i:j + 1] = tour_a[i:j + 1]
        taken = set(tour_a[i:j + 1])
        pos = (j + 1) % m
        for k in range(m):
            v = tour_b[(j + 1 + k) % m]
            if v in taken:
                continue
            child[pos] = v
            pos = (pos + 1) % m
        return child

    def split(self, tour):
        """Optimal division of a giant tour into routes (Bellman on the tour order). Loads up to 1.5 Q
        and lengths up to 1.5 L are allowed and charged with the current penalty weights."""
        c, d, q, L = self.cvrp.cl, self.cvrp.dl, self.cvrp.q, self.h.L
        pq, pl = self.ps.pq, self.ps.pl
        m = len(tour)
        inf = float("inf")
        cap = 1.5 * q
        lcap = 1.5 * L if L is not None else inf
        pot = [inf] * (m + 1)
        pot[0] = 0.0
        pred = [0] * (m + 1)
        for i in range(m):
            base = pot[i]
            if base == inf:
                continue
            ld = 0
            dist = 0
            prev = 0
            for j in range(i, m):
                v = tour[j]
                ld += d[v]
                dist += c[prev][v]
                prev = v
                if j > i and (ld > cap or dist > lcap):
                    break
                ln = dist + c[v][0]
                val = base + ln
                if ld > q:
                    val += pq * (ld - q)
                if L is not None and ln > L:
                    val += pl * (ln - L)
                if val < pot[j + 1]:
                    pot[j + 1] = val
                    pred[j + 1] = i
        routes = []
        j = m
        while j > 0:
            i = pred[j]
            routes.append([0] + tour[i:j])
            j = i
        return routes

    def mutate(self, routes):
        """Move one random customer to a random feasible position of another route (in place)."""
        if len(routes) < 2:
            return
        d, q, L = self.cvrp.dl, self.cvrp.q, self.h.L
        c = self.cvrp.cl
        a = rd.randrange(len(routes))
        if len(routes[a]) < 2:
            return
        i = rd.randrange(1, len(routes[a]))
        v = routes[a][i]
        targets = [b for b in range(len(routes)) if b != a and sum(d[x] for x in routes[b]) + d[v] <= q]
        rd.shuffle(targets)
        for b in targets:
            rb = routes[b]
            pos = rd.randrange(1, len(rb) + 1)
            prev, nxt = rb[pos - 1], rb[pos % len(rb)]
            if L is not None and self.h._rlen(rb) + c[prev][v] + c[v][nxt] - c[prev][nxt] > L:
                continue
            del routes[a][i]
            rb.insert(pos, v)
            if len(routes[a]) == 1:
                del routes[a]
            return

    def make_child(self):
        """Select, recombine, mutate and educate one child. Returns (cost, routes) or None."""
        parent_a = self._tournament()
        parent_b = self._tournament()
        if self.ps is None:
            child = self.crossover(parent_a, parent_b)
            if child is None:
                return None
            if rd.random() < self.mutation_rate:
                self.mutate(child)
            cost, child = self.h.VND(child)
            if rd.random() < self.elimination_rate:
                cost, child = self.h.eliminate_route(child, cost, self.rank)
            return cost, child

        if rd.random() < self.split_rate:
            child = self.split(self.order_crossover(self.giant_tour(parent_a), self.giant_tour(parent_b)))
        else:
            child = self.crossover(parent_a, parent_b, require_feasible=False)
            if child is None:
                return None
            if rd.random() < self.mutation_rate:
                self.mutate(child)
        child = self.ps.educate(child)
        if child is None:
            return None
        cost = self.cvrp.route_cost(child)
        if rd.random() < self.elimination_rate:
            cost, child = self.ps.eliminate_route(child, cost, self.rank)
        return cost, child

    def evolve(self, children, deadline=None, clock=None):
        """Produce up to `children` children. Returns the best (cost, routes) produced, or None."""
        best = None
        for _ in range(children):
            if deadline is not None and clock() > deadline:
                break
            result = self.make_child()
            if result is None:
                continue
            self.add(*result)
            if best is None or self.rank(*result) < self.rank(*best):
                best = result
        return best
