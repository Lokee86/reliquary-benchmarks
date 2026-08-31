import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK_PATH = HERE / "travel_task_1.json"
DEFAULT_ARENA = HERE.parents[3] / "benchmarks" / "MemoryArena"
ARENA = Path(os.environ.get("MEMORYARENA_ROOT", DEFAULT_ARENA)).resolve()
FLIGHTS = ARENA / "env" / "env_systems" / "travel_planner_env" / "database" / "flights" / "clean_Flights_2022.csv"


def main() -> None:
    if not TASK_PATH.is_file():
        raise SystemExit(f"missing fixture: {TASK_PATH}")
    if not FLIGHTS.is_file() or FLIGHTS.stat().st_size < 300_000_000:
        raise SystemExit(f"full flight database missing or truncated: {FLIGHTS}")

    sys.path.insert(0, str(ARENA))
    from env.env_systems.travel_planner_env.tool_executor import ToolExecutor

    task = json.loads(TASK_PATH.read_text(encoding="utf-8"))
    executor = ToolExecutor()
    flight = executor.execute(
        "FlightSearch",
        {"origin": "St. Petersburg", "destination": "Rockford", "date": "2022-03-16"},
    )
    restaurants = executor.execute("RestaurantSearch", {"city": "Rockford"})
    accommodations = executor.execute("AccommodationSearch", {"city": "Rockford"})

    assert "F3573659" in flight, "seeded base-person flight not found"
    assert "Coco Bambu" in restaurants, "expected Rockford restaurant not found"
    assert "Pure luxury one bdrm + sofa bed on Central Park" in accommodations, "expected seeded accommodation not found"

    print(f"task_id={task['id']}")
    print(f"base_person={task['base_person']['name']}")
    print(f"rounds={len(task['questions'])}")
    print(f"flight_db_bytes={FLIGHTS.stat().st_size}")
    print("travel_tool_smoke=PASS")


if __name__ == "__main__":
    main()
