from dataclasses import replace

from app.grid import build_grid, validate_items
from app.layouts import get_layout


LAYOUT_IDS = ("regular", "wide_middle", "long_runs", "short_runs")


def test_presets_keep_the_same_warehouse_capacity_and_inventory():
    layouts = [get_layout(layout_id) for layout_id in LAYOUT_IDS]
    inventory = {item.id for item in layouts[0].items}
    assert len(inventory) == 48

    for layout in layouts:
        assert (layout.width, layout.height, layout.depot) == (21, 14, (10, 13))
        assert len(layout.shelf_cells) == 24
        assert layout.depot not in layout.shelf_cells
        assert {item.id for item in layout.items} == inventory
        assert any(len(shelf.cells) > 1 for shelf in layout.shelves)


def test_each_shelf_cell_has_two_item_halves_with_opposite_pickup_stops():
    for layout_id in LAYOUT_IDS:
        layout = get_layout(layout_id)
        assert layout.items[0].shelf_cell == layout.items[1].shelf_cell
        assert {layout.items[0].side, layout.items[1].side} == {"left", "right"}
        for x, y in layout.shelf_cells:
            halves = [item for item in layout.items if item.shelf_cell == (x, y)]
            assert len(halves) == 2
            assert {item.side for item in halves} == {"left", "right"}
            assert {item.stop_node for item in halves} == {(x - 1, y), (x + 1, y)}
            assert len({item.name for item in halves}) == 2


def test_items_have_a_designated_floor_stop_at_their_shelf():
    for layout_id in LAYOUT_IDS:
        layout = get_layout(layout_id)
        shelves = {shelf.id: shelf for shelf in layout.shelves}
        graph = build_grid(layout, radius_cells=0.35, margin_cells=0.10)
        assert len(graph.safe_nodes) == 270
        assert validate_items(graph) == []
        for item in layout.items:
            assert item.shelf_cell in shelves[item.shelf_id].cells
            assert item.stop_node not in layout.shelf_cells
            assert sum(abs(a - b) for a, b in zip(item.shelf_cell, item.stop_node)) == 1


def test_stop_inside_shelf_is_rejected():
    layout = get_layout("regular")
    invalid_item = replace(layout.items[0], stop_node=layout.items[0].shelf_cell)
    invalid_layout = replace(layout, items=(invalid_item, *layout.items[1:]))
    errors = validate_items(build_grid(invalid_layout, 0.35, 0.10))
    assert any(invalid_item.id in message and "stop" in message.lower() for message in errors)


def test_large_cart_that_cannot_reach_pickup_is_rejected():
    layout = get_layout("regular")
    graph = build_grid(layout, radius_cells=1.2, margin_cells=0.10)
    assert validate_items(graph)


def test_cart_footprint_must_stay_inside_warehouse_boundary():
    layout = get_layout("regular")
    graph = build_grid(layout, radius_cells=0.60, margin_cells=0.0)
    assert layout.depot not in graph.safe_nodes
