import multiprocessing


def worker_process(
    worker_id,
    task_queue,
    result_queue,
    stop_event,
    running_event,
    hospital,
    constraints
) -> None:
    ...


class ParallelManager:

    def __init__(self, worker_count: int):
        ...

    def start(self, tasks, hospital, constraints) -> None:
        ...

    def pause(self) -> None:
        ...

    def resume(self) -> None:
        ...

    def stop(self) -> None:
        ...

    def restart(self) -> None:
        ...

    def get_worker_status(self) -> dict:
        ...

    def collect_results(self) -> list:
        ...

    def join(self) -> None:
        ...
