from app.grid import build_grid
from app.layouts import get_layout
from app.model import Item, Shelf, Warehouse
from app.orders import plan_order


def fixture_graph(depot, shelves, items, width=7, height=5):
    warehouse = Warehouse(
        id="fixture",
        name="Order fixture",
        width=width,
        height=height,
        shelf_cells=frozenset(cell for shelf in shelves for cell in shelf.cells),
        shelves=tuple(shelves),
        items=tuple(items),
        depot=depot,
    )
    return build_grid(warehouse, 0, 0)


def test_nearest_next_uses_route_distance_around_shelves():
    shelves = [
        Shelf("wall", frozenset({(3, 0), (3, 1), (3, 2), (3, 3)})),
        Shelf("A", frozenset({(5, 1)})),
        Shelf("B", frozenset({(0, 3)})),
    ]
    items = [
        Item("I01", "Across wall", "A", (5, 1), (4, 1)),
        Item("I02", "Around nearby", "B", (0, 3), (0, 4)),
    ]
    graph = fixture_graph((2, 1), shelves, items)
    result = plan_order(graph, ["I01", "I02"], "bfs")
    assert result["ordered_item_ids"][0] == "I02"
    assert result["legs"][-1]["to"] == (2, 1)


def test_shared_stop_and_duplicate_item_require_one_visit():
    shelves = [
        Shelf("A", frozenset({(1, 2)})),
        Shelf("B", frozenset({(2, 1)})),
    ]
    items = [
        Item("I01", "One", "A", (1, 2), (2, 2)),
        Item("I02", "Two", "B", (2, 1), (2, 2)),
    ]
    graph = fixture_graph((2, 4), shelves, items, width=5)
    result = plan_order(graph, ["I01", "I01", "I02"], "astar")
    assert len(result["ordered_stops"]) == 1
    assert result["ordered_item_ids"] == ["I01", "I01", "I02"]
    assert len(result["legs"]) == 2
    assert result["metrics"]["total_steps"] == 4
    assert len(result["ordered_item_ids"]) == 3


def test_equal_distance_stops_use_item_id_tie_break():
    shelves = [Shelf("L", frozenset({(0, 1)})), Shelf("R", frozenset({(4, 1)}))]
    items = [
        Item("I02", "Left", "L", (0, 1), (0, 2)),
        Item("I01", "Right", "R", (4, 1), (4, 2)),
    ]
    graph = fixture_graph((2, 2), shelves, items, width=5)
    result = plan_order(graph, ["I02", "I01"], "bfs")
    assert result["ordered_item_ids"][0] == "I01"


def test_empty_order_stays_at_depot():
    graph = build_grid(get_layout("regular"), 0.35, 0.10)
    result = plan_order(graph, [], "bibfs")
    assert result["legs"] == []
    assert result["metrics"]["total_steps"] == 0
    assert result["exact_reference"]["total_steps"] == 0


def test_exact_reference_cannot_be_worse_than_nearest_next():
    graph = build_grid(get_layout("regular"), 0.35, 0.10)
    result = plan_order(graph, ["I02", "I08", "I13", "I23"], "astar")
    assert result["exact_reference"]["total_steps"] <= result["metrics"]["total_steps"]
    assert result["legs"][-1]["to"] == graph.warehouse.depot


def test_exact_reference_is_skipped_for_more_than_eight_distinct_stops():
    graph = build_grid(get_layout("regular"), 0.35, 0.10)
    result = plan_order(graph, [f"I{index:02d}" for index in range(1, 10)], "bfs")
    assert result["exact_reference"] is None
    assert len(result["ordered_stops"]) == 9
