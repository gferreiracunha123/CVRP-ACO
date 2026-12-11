"""Numba kernels for the hottest local-search loops (exact ports, see ADR 0005).

Every kernel reproduces, move by move, the pure-Python code it replaces:

- `intra_opt`: the intra-route loop of `Heuristicas.intra_route` / `PenalizedSearch.run`
  (2-opt until no improvement, then 3-opt, repeated; ports of the former pure-Python tsp.py, removed in ADR 0007), on an int64 route array.
- `penalized_pass`: one pass of the inter-route phase of `PenalizedSearch.run` over a given
  customer order (relocate, relocate to an empty route, swap, two 2-opt* variants), with the
  routes stored in fixed-size arrays.
- `split_dp`: the Bellman recursion of `MemeticGA.split`.

The arithmetic keeps the same operand order and types as the Python code (int64 distances and
loads, float64 penalties), so every comparison has the same outcome and the search follows the
same trajectory for the same seed. Random draws stay in Python (callers shuffle the order).
"""
import numpy as np
from numba import njit


# ---------------------------------------------------------------------- intra-route (2-opt / 3-opt)

@njit(cache=True)
def _two_opt(r, c):
    """2-opt (port of the former tsp.two_opt) on an int64 array (in place). Returns True if the route changed."""
    n = r.shape[0]
    imp = True
    changed = False
    tmp = np.empty(n, dtype=np.int64)
    while imp:
        imp = False
        for i in range(n - 2):
            ri = r[i]
            rni = r[i + 1]
            base = c[ri, rni]
            for j in range(i + 2, n - 1):
                rj = r[j]
                rnj = r[j + 1]
                if c[ri, rj] + c[rni, rnj] - base - c[rj, rnj] < 0:
                    # route[i + 1:j + 1] = route[j:i:-1]
                    lo = i + 1
                    hi = j
                    while lo < hi:
                        t = r[lo]
                        r[lo] = r[hi]
                        r[hi] = t
                        lo += 1
                        hi -= 1
                    changed = True
                    imp = True
                    rni = r[i + 1]
                    base = c[ri, rni]
        last = r[n - 1]
        first = r[0]
        for i in range(1, n - 2):
            ri = r[i]
            rni = r[i + 1]
            if c[ri, last] + c[rni, first] - c[ri, rni] - c[last, first] < 0:
                # rotate left by one
                for p in range(n - 1):
                    tmp[p] = r[p + 1]
                tmp[n - 1] = r[0]
                # tmp[i:-1] = tmp[n-2:i-1:-1]  (reverse positions i..n-2)
                lo = i
                hi = n - 2
                while lo < hi:
                    t = tmp[lo]
                    tmp[lo] = tmp[hi]
                    tmp[hi] = t
                    lo += 1
                    hi -= 1
                # rotate right by one
                r[0] = tmp[n - 1]
                for p in range(1, n):
                    r[p] = tmp[p - 1]
                changed = True
                imp = True
                last = r[n - 1]
                first = r[0]
    return changed


@njit(cache=True)
def _three_opt(r, c):
    """3-opt (port of the former tsp.three_opt) on an int64 array (in place). Returns True if the route changed."""
    n = r.shape[0]
    imp = True
    changed = False
    new = np.empty(n, dtype=np.int64)
    while imp:
        imp = False
        for i in range(n - 2):
            ri = r[i]
            rni = r[i + 1]
            for j in range(i + 2, n - 1):
                rj = r[j]
                rnj = r[j + 1]
                for k in range(j + 2, n - 1):
                    rk = r[k]
                    rnk = r[k + 1]
                    rem = c[ri, rni] + c[rj, rnj] + c[rk, rnk]
                    case = 0
                    if c[ri, rnj] + c[rk, rni] + c[rj, rnk] < rem:
                        case = 1
                    elif c[ri, rnj] + c[rk, rj] + c[rni, rnk] < rem:
                        case = 2
                    elif c[ri, rk] + c[rnj, rni] + c[rj, rnk] < rem:
                        case = 3
                    elif c[ri, rj] + c[rni, rk] + c[rnj, rnk] < rem:
                        case = 4
                    if case == 0:
                        continue
                    p = 0
                    for x in range(0, i + 1):
                        new[p] = r[x]
                        p += 1
                    if case == 1:      # r[j+1:k+1] + r[i+1:j+1]
                        for x in range(j + 1, k + 1):
                            new[p] = r[x]
                            p += 1
                        for x in range(i + 1, j + 1):
                            new[p] = r[x]
                            p += 1
                    elif case == 2:    # r[j+1:k+1] + r[j:i:-1]
                        for x in range(j + 1, k + 1):
                            new[p] = r[x]
                            p += 1
                        for x in range(j, i, -1):
                            new[p] = r[x]
                            p += 1
                    elif case == 3:    # r[k:j:-1] + r[i+1:j+1]
                        for x in range(k, j, -1):
                            new[p] = r[x]
                            p += 1
                        for x in range(i + 1, j + 1):
                            new[p] = r[x]
                            p += 1
                    else:              # r[j:i:-1] + r[k:j:-1]
                        for x in range(j, i, -1):
                            new[p] = r[x]
                            p += 1
                        for x in range(k, j, -1):
                            new[p] = r[x]
                            p += 1
                    for x in range(k + 1, n):
                        new[p] = r[x]
                        p += 1
                    for x in range(n):
                        r[x] = new[x]
                    changed = True
                    imp = True
                    break
                if imp:
                    break
    return changed


@njit(cache=True)
def intra_opt(r, c):
    """2-opt until no improvement, then 3-opt; repeat while 3-opt improves (in place).
    Same loop as Heuristicas.intra_route. Returns True if the route changed."""
    route_changed = False
    imp = True
    while imp:
        imp = _two_opt(r, c)
        if not imp:
            imp = _three_opt(r, c)
        if imp:
            route_changed = True
    return route_changed


# ---------------------------------------------------------------------- penalized search

@njit(cache=True, inline='always')
def _pen(ld, ln, q, L, has_l, pq, pl):
    p = 0.0
    if ld > q:
        p += pq * (ld - q)
    if has_l and ln > L:
        p += pl * (ln - L)
    return p


@njit(cache=True)
def refresh(a, R, lens, where_r, where_i, load, pref, plen, rpen, c, d, q, L, has_l, pq, pl):
    """Port of PenalizedSearch.run.refresh: prefix lengths/loads, positions and penalty of route a."""
    la = lens[a]
    acc_l = 0
    acc_d = 0
    plen[a, 0] = 0
    pref[a, 0] = 0
    for idx in range(1, la):
        v = R[a, idx]
        acc_l += c[R[a, idx - 1], v]
        acc_d += d[v]
        plen[a, idx] = acc_l
        pref[a, idx] = acc_d
        where_r[v] = a
        where_i[v] = idx
    plen[a, la] = acc_l + c[R[a, la - 1], 0]
    load[a] = acc_d
    rpen[a] = _pen(acc_d, plen[a, la], q, L, has_l, pq, pl)


@njit(cache=True)
def _empty_route(R, lens, load, pref, plen, rpen, stamp, state):
    """Port of empty_route: index of the first empty route, appending one if there is none."""
    nr = state[1]
    for a in range(nr):
        if lens[a] == 1:
            return a
    a = nr
    R[a, 0] = 0
    lens[a] = 1
    load[a] = 0
    pref[a, 0] = 0
    plen[a, 0] = 0
    plen[a, 1] = 0
    rpen[a] = 0.0
    stamp[a] = state[0]
    state[1] = nr + 1
    return a


@njit(cache=True)
def touch(ids, R, lens, where_r, where_i, load, pref, plen, rpen, stamp, state,
          c, d, q, L, has_l, pq, pl):
    """Port of touch(*ids): one clock tick, refresh and stamp every route in ids (in order)."""
    state[0] += 1
    for t in range(ids.shape[0]):
        a = ids[t]
        refresh(a, R, lens, where_r, where_i, load, pref, plen, rpen, c, d, q, L, has_l, pq, pl)
        stamp[a] = state[0]


@njit(cache=True)
def penalized_pass(order, R, lens, where_r, where_i, load, pref, plen, rpen, stamp, tested, state,
                   c, d, nb, q, L, has_l, pq, pl, eps):
    """One pass of the inter-route phase of PenalizedSearch.run over `order` (already shuffled).
    state = [clock, number of routes]. Returns True if any move was applied."""
    any_move = False
    tmp = np.empty(2 * R.shape[1] + 2, dtype=np.int64)
    ids2 = np.empty(2, dtype=np.int64)
    for oi in range(order.shape[0]):
        u = order[oi]
        a = where_r[u]
        i = where_i[u]
        la = lens[a]
        pu = R[a, i - 1]
        xu = R[a, (i + 1) % la]
        du = d[u]
        len_a = plen[a, la]
        ld_a = load[a]
        pen_a = rpen[a]
        rem = c[pu, xu] - c[pu, u] - c[u, xu]
        pen_a_rem = _pen(ld_a - du, len_a + rem, q, L, has_l, pq, pl)
        t = tested[u]
        full = stamp[a] > t
        kind = 0          # 0 none, 1 relocate, 2 swap, 3 2-opt* v2, 4 2-opt* v1
        b = -1
        j = -1
        if full and la > 2:
            e = _empty_route(R, lens, load, pref, plen, rpen, stamp, state)
            ln = c[0, u] + c[u, 0]
            delta = ln + rem + pen_a_rem + _pen(du, ln, q, L, has_l, pq, pl) - pen_a
            if delta < -eps:
                kind = 1
                b = e
                j = 1
        if kind == 0:
            for vi in range(nb.shape[1]):
                v = nb[u, vi]
                bb = where_r[v]
                if bb == a or ((not full) and stamp[bb] <= t):
                    continue
                jj = where_i[v]
                lb = lens[bb]
                pv = R[bb, jj - 1]
                xv = R[bb, (jj + 1) % lb]
                len_b = plen[bb, lb]
                ld_b = load[bb]
                base = pen_a + rpen[bb]
                # relocate u after v
                add = c[v, u] + c[u, xv] - c[v, xv]
                if rem + add + pen_a_rem + _pen(ld_b + du, len_b + add, q, L, has_l, pq, pl) - base < -eps:
                    kind = 1
                    b = bb
                    j = jj + 1
                    break
                # relocate u before v
                add = c[pv, u] + c[u, v] - c[pv, v]
                if rem + add + pen_a_rem + _pen(ld_b + du, len_b + add, q, L, has_l, pq, pl) - base < -eps:
                    kind = 1
                    b = bb
                    j = jj
                    break
                # swap u and v
                dv = d[v]
                da = c[pu, v] + c[v, xu] - c[pu, u] - c[u, xu]
                db = c[pv, u] + c[u, xv] - c[pv, v] - c[v, xv]
                if (da + db + _pen(ld_a - du + dv, len_a + da, q, L, has_l, pq, pl) +
                        _pen(ld_b - dv + du, len_b + db, q, L, has_l, pq, pl) - base < -eps):
                    kind = 2
                    b = bb
                    j = jj
                    break
                # 2-opt* variant 2
                ln_a = plen[a, i] + c[u, v] + plen[bb, jj]
                ln_b = (len_a - plen[a, i + 1]) + c[xu, xv] + (len_b - plen[bb, jj + 1])
                ld_na = pref[a, i] + pref[bb, jj]
                if (ln_a + ln_b - len_a - len_b + _pen(ld_na, ln_a, q, L, has_l, pq, pl) +
                        _pen(ld_a + ld_b - ld_na, ln_b, q, L, has_l, pq, pl) - base < -eps):
                    kind = 3
                    b = bb
                    j = jj
                    break
                # 2-opt* variant 1
                j1 = jj - 1
                ln_a = plen[a, i] + c[u, v] + (len_b - plen[bb, j1 + 1])
                ln_b = plen[bb, j1] + c[pv, xu] + (len_a - plen[a, i + 1])
                ld_na = pref[a, i] + (ld_b - pref[bb, j1])
                if (ln_a + ln_b - len_a - len_b + _pen(ld_na, ln_a, q, L, has_l, pq, pl) +
                        _pen(ld_a + ld_b - ld_na, ln_b, q, L, has_l, pq, pl) - base < -eps):
                    kind = 4
                    b = bb
                    j = jj
                    break
        if kind == 0:
            tested[u] = state[0]
            continue
        lb = lens[b]
        if kind == 1:
            # del ra[i]; rb.insert(j, u)
            for p in range(i, la - 1):
                R[a, p] = R[a, p + 1]
            lens[a] = la - 1
            for p in range(lb, j, -1):
                R[b, p] = R[b, p - 1]
            R[b, j] = u
            lens[b] = lb + 1
        elif kind == 2:
            v = R[b, j]
            R[a, i] = v
            R[b, j] = u
        elif kind == 3:
            # na = ra[:i+1] + rb[j:0:-1];  nb = [0] + ra[:i:-1] + rb[j+1:]
            p = 0
            for x in range(0, i + 1):
                tmp[p] = R[a, x]
                p += 1
            for x in range(j, 0, -1):
                tmp[p] = R[b, x]
                p += 1
            na_len = p
            off = na_len
            tmp[off] = 0
            q2 = 1
            for x in range(la - 1, i, -1):
                tmp[off + q2] = R[a, x]
                q2 += 1
            for x in range(j + 1, lb):
                tmp[off + q2] = R[b, x]
                q2 += 1
            for x in range(na_len):
                R[a, x] = tmp[x]
            lens[a] = na_len
            for x in range(q2):
                R[b, x] = tmp[off + x]
            lens[b] = q2
        else:
            # na = ra[:i+1] + rb[j:];  nb = rb[:j] + ra[i+1:]
            p = 0
            for x in range(0, i + 1):
                tmp[p] = R[a, x]
                p += 1
            for x in range(j, lb):
                tmp[p] = R[b, x]
                p += 1
            na_len = p
            off = na_len
            q2 = 0
            for x in range(0, j):
                tmp[off + q2] = R[b, x]
                q2 += 1
            for x in range(i + 1, la):
                tmp[off + q2] = R[a, x]
                q2 += 1
            for x in range(na_len):
                R[a, x] = tmp[x]
            lens[a] = na_len
            for x in range(q2):
                R[b, x] = tmp[off + x]
            lens[b] = q2
        ids2[0] = a
        ids2[1] = b
        touch(ids2, R, lens, where_r, where_i, load, pref, plen, rpen, stamp, state,
              c, d, q, L, has_l, pq, pl)
        any_move = True
    return any_move


# ---------------------------------------------------------------------- split

@njit(cache=True)
def split_dp(tour, c, d, q, L, has_l, pq, pl):
    """Port of the Bellman loop of MemeticGA.split. Returns the predecessor array."""
    m = tour.shape[0]
    inf = np.inf
    cap = 1.5 * q
    lcap = 1.5 * L if has_l else inf
    pot = np.full(m + 1, inf)
    pot[0] = 0.0
    pred = np.zeros(m + 1, dtype=np.int64)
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
            dist += c[prev, v]
            prev = v
            if j > i and (ld > cap or dist > lcap):
                break
            ln = dist + c[v, 0]
            val = base + ln
            if ld > q:
                val += pq * (ld - q)
            if has_l and ln > L:
                val += pl * (ln - L)
            if val < pot[j + 1]:
                pot[j + 1] = val
                pred[j + 1] = i
    return pred
