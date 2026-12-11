import csv
import os
import random
import re

import networkx as nx
import numpy as np
from matplotlib import pyplot as plt
from scipy.spatial.distance import squareform, pdist
import tsplib95


class CVRP:
    _graph = None

    @property
    def graph(self):
        if self._graph is None:
            self._graph = nx.DiGraph()
            self._graph.add_nodes_from(range(self.n))
        return self._graph

    _c = None
    _cl = None

    @property
    def c(self) -> np.ndarray:
        """Integer cost matrix: rint(Euclidean distance * cost_scale).

        cost_scale = 1 is the TSPLIB EUC_2D convention (A, B sets); a larger scale keeps real-valued
        distances as fixed point (e.g. 1000 -> 0.001 precision), so all search arithmetic stays exact."""
        if self._c is None:
            if self._explicit is not None:
                self._c = self._explicit
            else:
                self._c = np.rint(squareform(pdist(self.coord)) * self.cost_scale).astype(np.int64)
        return self._c

    _neighbors = {}

    def neighbors(self, k: int) -> np.ndarray:
        """Array [n, k]: for each node, its k nearest customers (depot and the node itself excluded)."""
        if k not in self._neighbors:
            order = np.argsort(self.c, axis=1, kind='stable')
            k = min(k, self.n - 2)
            nb = np.empty((self.n, k), dtype=np.int64)
            for v in range(self.n):
                row = order[v]
                nb[v] = row[(row != v) & (row != 0)][:k]
            self._neighbors = {**self._neighbors, k: nb}
        return self._neighbors[min(k, self.n - 2)]

    @property
    def cl(self) -> list:
        """Cost matrix as nested Python lists; much faster than numpy for scalar access in hot loops."""
        if self._cl is None:
            self._cl = self.c.tolist()
        return self._cl

    def __str__(self):
        return self.info['NAME']

    def __init__(self, path: str, cost_scale: int = None, max_route_length: float = None):

        assert os.path.exists(path), path + ' - arquivo não existe.'
        problem = tsplib95.load(path)
        self.q = problem.capacity
        self.n = problem.dimension
        self.coord = np.array(list(problem.node_coords.values()))
        self.d = np.array(list(problem.demands.values()))
        self.dl = self.d.tolist()
        # EXPLICIT instances (e.g. Loggi, ORTEC: road distances) carry the cost matrix in the file;
        # coordinates are only used for plotting and the weights are already integers (scale 1)
        self._explicit = self.read_explicit_matrix(problem)
        if self._explicit is not None:
            cost_scale = 1
        # Integer coordinates -> TSPLIB rounding (scale 1); real coordinates -> fixed point with 3 decimals
        if cost_scale is None:
            cost_scale = 1 if np.all(self.coord == np.round(self.coord)) else 1000
        self.cost_scale = int(cost_scale)
        self.optimal_value = self.read_optimal_value(path)
        if self.optimal_value is None:
            # Some sets (e.g. Li_30) only state the best known cost as a bare number in COMMENT
            try:
                self.optimal_value = float(str(problem.comment).strip())
            except (TypeError, ValueError):
                pass
        # Maximum length (distance) per route: explicit argument > DISTANCE in the .vrp >
        # route_length_limits.csv next to the instance (Li set: the files omit it). None = unconstrained.
        if max_route_length is None:
            max_route_length = getattr(problem, 'distance', None) or self.read_route_length_limit(path, problem.name)
        self.max_length = float(max_route_length) if max_route_length else None
        self.max_length_scaled = int(round(self.max_length * self.cost_scale)) if self.max_length else None
        # Fleet size of CVRPLIB benchmarks ("-k<N>" in the name); the known optimum assumes at most N routes
        match = re.search(r'-k(\d+)', os.path.basename(path))
        self.max_vehicles = int(match.group(1)) if match else None

    @staticmethod
    def read_explicit_matrix(problem) -> "np.ndarray | None":
        """Integer cost matrix from EDGE_WEIGHT_SECTION, or None if the instance is not EXPLICIT."""
        if str(getattr(problem, 'edge_weight_type', '')).upper() != 'EXPLICIT':
            return None
        n = problem.dimension
        fmt = str(problem.edge_weight_format).upper()
        nodes = list(problem.get_nodes())
        m = np.zeros((n, n), dtype=np.int64)
        if fmt == 'LOWER_ROW':
            # Row k holds the weights from node k+1 to nodes 0..k (no diagonal)
            for i, row in enumerate(problem.edge_weights, start=1):
                m[i, :i] = row
            m = m + m.T
        else:
            for a, i in enumerate(nodes):
                for b, j in enumerate(nodes):
                    m[a, b] = problem.get_weight(i, j)
        return m

    @staticmethod
    def read_route_length_limit(path: str, name: str):
        """Look up `name` in route_length_limits.csv (columns: name, ..., max_route_length) beside the instance."""
        table = os.path.join(os.path.dirname(path), 'route_length_limits.csv')
        if not os.path.exists(table):
            return None
        with open(table, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                if row.get('name') == name and row.get('max_route_length'):
                    return float(row['max_route_length'])
        return None

    @staticmethod
    def read_optimal_value(path: str):
        """Return the 'Cost' of the known solution (.sol next to the .vrp), or None if unavailable.

        Handles files named with an order prefix, e.g. '1-Li_21.vrp' -> 'Li_21.sol'.
        """
        folder, name = os.path.split(path)
        stem = os.path.splitext(name)[0]
        for candidate in (stem, re.sub(r'^\d+-', '', stem)):
            sol_path = os.path.join(folder, candidate + '.sol')
            if not os.path.exists(sol_path):
                continue
            with open(sol_path, encoding='utf-8', errors='ignore') as f:
                for line in f:
                    match = re.match(r'\s*cost\s+([0-9.]+)', line, re.IGNORECASE)
                    if match:
                        return float(match.group(1))
        return None

    def generate_random_colors(self, num_colors):
        colors = []
        for _ in range(num_colors):
            r = random.randint(0, 255)
            g = random.randint(0, 255)
            b = random.randint(0, 255)
            colors.append('#{:02x}{:02x}{:02x}'.format(r, g, b))
        return colors

    def plot(self, routes=None, edges=None, clear_edges=True, stop=True, sleep_time=0.01, nome=None, language="pt",
             ext="svg"):
        colors = []
        if clear_edges:
            self.graph.clear_edges()
        if routes is not None:
            num_routes = len(routes)
            colors = self.generate_random_colors(num_routes)  # Adicione mais cores conforme necessário
            for idx, r in enumerate(routes):
                if len(r) > 1:
                    for i in range(len(r) - 1):
                        self.graph.add_edge(r[i], r[i + 1], color=colors[idx])  # Usar cor diferente para cada rota
                    self.graph.add_edge(r[-1], r[0], color=colors[idx])  # Conectar o último ao primeiro nó
        if edges is not None:
            for i, j in edges:
                self.graph.add_edge(i, j)
        plt.clf()
        edge_colors = nx.get_edge_attributes(self.graph, 'color').values()  # Obtém as cores das arestas
        nx.draw_networkx(self.graph, self.coord, with_labels=False, node_size=1, font_size=5, edge_color=edge_colors,
                         arrowsize=1)  # Ajuste o valor de node_size conforme necessário

        # Adicionando título ao gráfico
        plt.title(str(nome).split(".")[0])

        # Adicionar legenda para cada rota
        for idx, color in enumerate(colors):
            labelRota = "Rota" if "pt" in language else "Route"
            plt.plot([], [], color=color, label=f'{labelRota} {idx + 1}')

        # Posicionando a legenda fora do gráfico
        plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

        # Criar diretórios se não existirem
        if not os.path.exists('images'):
            os.makedirs('images')

        if not os.path.exists('images/pt') and "pt" in language:
            os.makedirs('images/pt')

        if not os.path.exists('images/in') and "in" in language:
            os.makedirs('images/in')

        if stop:
            plt.show()
        else:
            plt.draw()
            save = "pt/" if "pt" in language else "in/"
            stem = os.path.basename(str(nome))
            if stem.endswith(".vrp"):
                stem = stem[:-4]
            plt.savefig('images/' + save + stem + "." + ext, bbox_inches='tight')
            if sleep_time:
                plt.pause(sleep_time)

    def route_cost(self, routes):
        c = self.cl
        total_cost = 0
        for route in routes:
            # Sum of consecutive edges; index -1 closes the cycle back to the depot
            for i in range(len(route)):
                total_cost += c[route[i - 1]][route[i]]
        return int(total_cost)

    def real_cost(self, routes) -> float:
        """Cost in the original distance unit (route_cost / cost_scale)."""
        return self.route_cost(routes) / self.cost_scale

    def route_one_cost(self, routesAux):
        return self.route_cost([routesAux])

    def is_feasible(self, routes):
        # Verifica a capacidade
        if max(self.d[r].sum() for r in routes) > self.q:
            print("Capacidade violada")
            return False
        # Verifica se o cliente é visitado mais de uma vez ou não visitado
        count = np.zeros(self.n, dtype=int)
        for r in routes:
            for i in r:
                count[i] += 1
        if max(count[1:]) > 1:
            print("Cliente visitado mais de uma vez")
            return False
        if min(count[1:]) < 1:
            print("Cliente não visitado")
            return False
        if self.max_length_scaled is not None:
            if max(self.route_cost([r]) for r in routes) > self.max_length_scaled:
                print("Comprimento máximo de rota violado")
                return False

        return True
