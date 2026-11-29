from app.benchmark import ALGORITHMS, compare_order
from app.grid import build_grid
from app.layouts import get_layout


def test_same_selected_order_is_compared_across_all_algorithms():
    graph = build_grid(get_layout("regular"), 0, 0)
    result = compare_order(graph, ["I01", "I08", "I23"], repeats=3)
    assert len(result["runs"]) == 12
    assert {row["algorithm"] for row in result["summary"]} == set(ALGORITHMS)
    assert len({tuple(row["ordered_item_ids"]) for row in result["runs"]}) == 1
    assert len({row["total_steps"] for row in result["runs"]}) == 1
    assert all(row["planning_ms"] >= 0 for row in result["runs"])


def test_compare_order_rejects_zero_repeats():
    graph = build_grid(get_layout("regular"), 0, 0)
    try:
        compare_order(graph, ["I01"], repeats=0)
    except ValueError as exc:
        assert "repeats" in str(exc)
    else:
        assert False, "Expected invalid repeat count to fail"
