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
