import asyncio
import time
from collections.abc import Awaitable
from time import perf_counter
from typing import TypeVar

T = TypeVar("T")
TASK_COUNT = 20
FETCH_DELAY = 0.3
CONCURRENCY_LIMIT = 5


async def fake_fetch(
    task_id: int,
    *,
    delay: float = FETCH_DELAY,
    semaphore: asyncio.Semaphore | None = None,
    tracker: dict[str, int] | None = None,
    fail_task_3: bool = False,
    blocking_task: bool = False,
) -> str:
    async def fetch() -> str:
        if tracker is not None:
            tracker["active"] += 1
            tracker["peak"] = max(tracker["peak"], tracker["active"])
        try:
            if blocking_task and task_id == 0:
                time.sleep(delay)
            else:
                await asyncio.sleep(delay)
            if fail_task_3 and task_id == 3:
                raise RuntimeError("fake fetch 3 failed")
            return f"result-{task_id}"
        finally:
            if tracker is not None:
                tracker["active"] -= 1

    if semaphore is None:
        return await fetch()
    async with semaphore:
        return await fetch()


async def timed_gather(
    awaitables: list[Awaitable[T]],
    *,
    return_exceptions: bool = False,
) -> tuple[list[T | BaseException], float]:
    started = perf_counter()
    results = await asyncio.gather(
        *awaitables, return_exceptions=return_exceptions
    )
    return results, perf_counter() - started


async def show_timeout() -> None:
    tasks = [
        asyncio.create_task(fake_fetch(task_id, delay=2))
        for task_id in range(TASK_COUNT)
    ]
    try:
        await asyncio.wait_for(asyncio.gather(*tasks), timeout=0.1)
    except TimeoutError:
        print("Timeout: fetch batch exceeded 0.1 seconds; pending fetches cancelled.")
        await asyncio.gather(*tasks, return_exceptions=True)


async def show_cancellation() -> None:
    task = asyncio.create_task(fake_fetch(0, delay=2))
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("Cancellation: fetch task was cancelled and awaited cleanly.")


async def main() -> None:
    _, uncapped_seconds = await timed_gather(
        [fake_fetch(task_id) for task_id in range(TASK_COUNT)]
    )
    print(f"Uncapped: {uncapped_seconds:.2f}s (expected about 0.3s)")

    tracker = {"active": 0, "peak": 0}
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    _, capped_seconds = await timed_gather(
        [
            fake_fetch(task_id, semaphore=semaphore, tracker=tracker)
            for task_id in range(TASK_COUNT)
        ]
    )
    print(
        f"Capped at {CONCURRENCY_LIMIT}: {capped_seconds:.2f}s "
        f"(expected about 1.2s), peak={tracker['peak']}"
    )

    outcomes, _ = await timed_gather(
        [
            fake_fetch(task_id, fail_task_3=True)
            for task_id in range(TASK_COUNT)
        ],
        return_exceptions=True,
    )
    errors = [result for result in outcomes if isinstance(result, BaseException)]
    print(f"Failure handling: captured {len(errors)} error(s): {errors[0]}")

    blocking_tracker = {"active": 0, "peak": 0}
    _, blocking_seconds = await timed_gather(
        [
            fake_fetch(
                task_id,
                tracker=blocking_tracker,
                blocking_task=True,
            )
            for task_id in range(TASK_COUNT)
        ]
    )
    print(
        f"One blocking time.sleep: {blocking_seconds:.2f}s "
        "(compare with uncapped asyncio.sleep)"
    )

    await show_timeout()
    await show_cancellation()


if __name__ == "__main__":
    asyncio.run(main())
