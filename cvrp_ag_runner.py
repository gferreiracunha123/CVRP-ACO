import time


class CVRPRunnerAg(object):

    def __init__(self, algorithm, iterations):
        self.algorithm = algorithm
        self.print_cycle = 10
        self.num_iter = iterations
        self.iter = 0
        self.best = None

    def run(self):
        """Run `num_iter` GA generations; return the best solution found (None if none was produced)."""
        self.start_time = time.time()
        while self.iter < self.num_iter:
            try:
                self.best = self.algorithm.step()
            except (ValueError, IndexError) as e:
                # GA operators can fail on degenerate routes; keep the best solution found so far
                print(f"AG interrompido na geração {self.iter}: {e!r}")
                break
            self.iter += 1
        if self.best is None:
            self.best = self.algorithm.best_solution
        if self.best is not None:
            print(f"AG custo: {self.best.cost:.1f} em {self.iter} gerações")
        return self.best
