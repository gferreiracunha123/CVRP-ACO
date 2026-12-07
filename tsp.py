"""Intra-route improvement moves (2-opt and 3-opt), applied in place.

`mat` is a nested-list cost matrix (CVRP.cl): scalar access on lists is several times faster
than on numpy arrays/matrices in these pure-Python loops.
"""


def two_opt(route, mat):
    imp = True
    changed = False
    n = len(route)
    while imp:
        imp = False
        for i in range(n - 2):
            ri, rni = route[i], route[i + 1]
            row_i = mat[ri]
            row_ni = mat[rni]
            base = row_i[rni]
            for j in range(i + 2, n - 1):
                rj, rnj = route[j], route[j + 1]
                if row_i[rj] + row_ni[rnj] - base - mat[rj][rnj] < 0:
                    route[i + 1:j + 1] = route[j:i:-1]
                    changed = imp = True
                    ri, rni = route[i], route[i + 1]
                    row_ni = mat[rni]
                    base = row_i[rni]
        last, first = route[-1], route[0]
        for i in range(1, n - 2):
            ri, rni = route[i], route[i + 1]
            if mat[ri][last] + mat[rni][first] - mat[ri][rni] - mat[last][first] < 0:
                # Rotate left, reverse the tail segment, rotate back (same move as before, list-only)
                route[:] = route[1:] + route[:1]
                route[i: -1] = route[n - 2:i - 1:-1]
                route[:] = route[-1:] + route[:-1]
                changed = imp = True
                last, first = route[-1], route[0]
    return changed


def three_opt(route, mat):
    imp = True
    changed = False
    n = len(route)
    while imp:
        imp = False
        for i in range(n - 2):
            ri = route[i]
            rni = route[i + 1]
            for j in range(i + 2, n - 1):
                rj = route[j]
                rnj = route[j + 1]
                for k in range(j + 2, n - 1):
                    rk = route[k]
                    rnk = route[k + 1]
                    rem = mat[ri][rni] + mat[rj][rnj] + mat[rk][rnk]
                    if mat[ri][rnj] + mat[rk][rni] + mat[rj][rnk] < rem:
                        route[:] = route[0:i + 1] + route[j + 1:k + 1] + route[i + 1:j + 1] + route[k + 1:]
                        changed = imp = True
                        break
                    if mat[ri][rnj] + mat[rk][rj] + mat[rni][rnk] < rem:
                        route[:] = route[0:i + 1] + route[j + 1:k + 1] + route[j:i:-1] + route[k + 1:]
                        changed = imp = True
                        break
                    if mat[ri][rk] + mat[rnj][rni] + mat[rj][rnk] < rem:
                        route[:] = route[0:i + 1] + route[k:j:-1] + route[i + 1:j + 1] + route[k + 1:]
                        changed = imp = True
                        break
                    if mat[ri][rj] + mat[rni][rk] + mat[rnj][rnk] < rem:
                        route[:] = route[0:i + 1] + route[j:i:-1] + route[k:j:-1] + route[k + 1:]
                        changed = imp = True
                        break
                if imp:
                    break
    return changed


# ---------------------------------------------------------------------- vectorized 3-opt
# Same move sequence as three_opt (exact), but each i scans all (j, k) pairs with numpy.
# Worth it for long routes (Li: ~100 customers per route); short routes keep the pure-Python version.

NP_THREE_OPT_MIN_LEN = 30
_pair_cache = {}


def _pairs(n):
    """(j, k) pairs of three_opt in loop order (j ascending, then k), plus the first index of each j."""
    if n not in _pair_cache:
        import numpy as np
        js, ks = [], []
        start = [0] * (n + 1)
        for j in range(n):
            start[j] = len(js)
            for k in range(j + 2, n - 1):
                js.append(j)
                ks.append(k)
        start[n] = len(js)
        _pair_cache[n] = (np.array(js, dtype=np.int64), np.array(ks, dtype=np.int64), start)
    return _pair_cache[n]


def three_opt_np(route, cmat):
    """Vectorized three_opt. `cmat` is the symmetric int64 cost matrix (CVRP.c)."""
    import numpy as np
    n = len(route)
    if n < NP_THREE_OPT_MIN_LEN:
        return None  # caller falls back to three_opt
    js_all, ks_all, start = _pairs(n)
    changed = False
    imp = True
    while imp:
        imp = False
        r = np.array(route, dtype=np.int64)
        edge = cmat[r[:-1], r[1:]]  # edge[p] = cost(route[p], route[p+1])
        for i in range(n - 2):
            lo = start[i + 2] if i + 2 < n else start[n]
            # after the first improvement of a pass, three_opt only tries j = i + 2 for later i
            hi = start[i + 3] if imp and i + 3 <= n else start[n]
            if hi <= lo:
                continue
            js, ks = js_all[lo:hi], ks_all[lo:hi]
            ri, rni = r[i], r[i + 1]
            rj, rnj, rk, rnk = r[js], r[js + 1], r[ks], r[ks + 1]
            row_i, row_ni = cmat[ri], cmat[rni]
            rem = edge[i] + edge[js] + edge[ks]
            c_rj_rnk = cmat[rj, rnk]
            c1 = row_i[rnj] + row_ni[rk] + c_rj_rnk < rem
            c2 = row_i[rnj] + cmat[rk, rj] + row_ni[rnk] < rem
            c3 = row_i[rk] + row_ni[rnj] + c_rj_rnk < rem
            c4 = row_i[rj] + row_ni[rk] + cmat[rnj, rnk] < rem
            hit = c1 | c2 | c3 | c4
            if not hit.any():
                continue
            p = int(hit.argmax())
            j, k = int(js[p]), int(ks[p])
            if c1[p]:
                route[:] = route[0:i + 1] + route[j + 1:k + 1] + route[i + 1:j + 1] + route[k + 1:]
            elif c2[p]:
                route[:] = route[0:i + 1] + route[j + 1:k + 1] + route[j:i:-1] + route[k + 1:]
            elif c3[p]:
                route[:] = route[0:i + 1] + route[k:j:-1] + route[i + 1:j + 1] + route[k + 1:]
            else:
                route[:] = route[0:i + 1] + route[j:i:-1] + route[k:j:-1] + route[k + 1:]
            changed = imp = True
            r = np.array(route, dtype=np.int64)
            edge = cmat[r[:-1], r[1:]]
    return changed
