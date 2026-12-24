def test_find_solutions_from_initial_schedule(self):
    """Solver pokračuje v hledání z již obsazené směny."""
    from models import Assignment, Schedule

    initial_assignment = Assignment(
        self.shifts[0],
        [self.doctors[0]]
    )

    initial_schedule = Schedule([initial_assignment])

    solver = Solver(self.hospital)

    solutions = list(
        solver.find_solutions(initial_schedule=initial_schedule)
    )

    self.assertEqual(len(solutions), 2)

    for solution in solutions:
        self.assertIs(
            solution.assignments[0].doctors[0],
            self.doctors[0]
        )
