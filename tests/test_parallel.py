def test_parallel_solver_inherits_solver_properties(self):
    """Paralelní solver používá vlastnosti základního solveru."""
    from solver import Solver

    solver = ParallelSolver(self.hospital)

    self.assertIsInstance(solver, Solver)
    self.assertIs(solver.hospital, self.hospital)

    solver.solutions_found = 3

    self.assertEqual(solver.solutions_found, 3)


def test_parallel_solver_rejects_invalid_worker_count(self):
    """Paralelní solver odmítne neplatný počet procesů."""
    solver = ParallelSolver(self.hospital)

    with self.assertRaises(ValueError):
        solver.worker_count = 0

    with self.assertRaises(TypeError):
        solver.worker_count = 1.5
