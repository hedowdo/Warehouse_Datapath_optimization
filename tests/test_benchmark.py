from app.benchmark import run_benchmark


def test_benchmark_uses_same_orders_and_steps_across_algorithms():
    config = {"orders_per_size": 2}
    result = run_benchmark(["regular", "short_runs"], [3], seed=17, repeats=1, config=config)
    rows = result["runs"]
    assert len(rows) == 2 * 2 * 4
    for layout_id in ("regular", "short_runs"):
        for order_index in (0, 1):
            matching = [
                row for row in rows
                if row["layout_id"] == layout_id and row["order_index"] == order_index
            ]
            assert {row["algorithm"] for row in matching} == {"bfs", "bibfs", "astar", "dijkstra"}
            assert len({tuple(row["requested_item_ids"]) for row in matching}) == 1
            assert len({tuple(row["ordered_item_ids"]) for row in matching}) == 1
            assert len({row["total_steps"] for row in matching}) == 1
            assert all("estimated_total_seconds" not in row for row in matching)
    for order_index in (0, 1):
        matching = [row for row in rows if row["order_index"] == order_index]
        assert len({tuple(row["requested_item_ids"]) for row in matching}) == 1


def test_benchmark_seed_reproduces_order_sets():
    config = {"orders_per_size": 2}
    first = run_benchmark(["regular"], [2], seed=7, repeats=1, config=config)
    second = run_benchmark(["regular"], [2], seed=7, repeats=1, config=config)
    assert [row["requested_item_ids"] for row in first["runs"]] == [
        row["requested_item_ids"] for row in second["runs"]
    ]
