from __future__ import annotations

from collections import deque
from math import hypot, isfinite

from .model import GridGraph, Node, Warehouse

_DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))


def _point_clear(warehouse: Warehouse, node: Node, radius: float) -> bool:
    x, y = node
    if not (radius - 0.5 <= x <= warehouse.width - 0.5 - radius):
        return False
    if not (radius - 0.5 <= y <= warehouse.height - 0.5 - radius):
        return False
    for sx, sy in warehouse.shelf_cells:
        dx = max(abs(x - sx) - 0.5, 0.0)
        dy = max(abs(y - sy) - 0.5, 0.0)
        if hypot(dx, dy) <= radius:
            return False
    return True


def _edge_clear(warehouse: Warehouse, source: Node, target: Node, radius: float) -> bool:
    x0, y0 = source
    x1, y1 = target
    for sx, sy in warehouse.shelf_cells:
        left, right = sx - 0.5, sx + 0.5
        top, bottom = sy - 0.5, sy + 0.5
        if y0 == y1:
            lo, hi = sorted((x0, x1))
            dx = max(left - hi, lo - right, 0.0)
            dy = max(top - y0, y0 - bottom, 0.0)
        else:
            lo, hi = sorted((y0, y1))
            dx = max(left - x0, x0 - right, 0.0)
            dy = max(top - hi, lo - bottom, 0.0)
        if hypot(dx, dy) <= radius:
            return False
    return True


def build_grid(warehouse: Warehouse, radius_cells: float, margin_cells: float) -> GridGraph:
    if not all(isfinite(value) and value >= 0 for value in (radius_cells, margin_cells)):
        raise ValueError("Cart radius and safety margin must be finite and nonnegative")
    radius = radius_cells + margin_cells
    safe_nodes = frozenset(
        (x, y)
        for y in range(warehouse.height)
        for x in range(warehouse.width)
        if _point_clear(warehouse, (x, y), radius)
    )
    neighbors: dict[Node, tuple[Node, ...]] = {}
    for node in safe_nodes:
        x, y = node
        neighbors[node] = tuple(
            destination
            for dx, dy in _DIRECTIONS
            if (destination := (x + dx, y + dy)) in safe_nodes
            and _edge_clear(warehouse, node, destination, radius)
        )
    return GridGraph(warehouse, radius_cells, margin_cells, safe_nodes, neighbors)


def validate_items(graph: GridGraph) -> list[str]:
    warehouse = graph.warehouse
    errors: list[str] = []
    shelf_by_id = {shelf.id: shelf for shelf in warehouse.shelves}
    if warehouse.depot not in graph.safe_nodes:
        errors.append("Depot is not safe for this cart size")
    reached: set[Node] = set()
    if warehouse.depot in graph.safe_nodes:
        reached.add(warehouse.depot)
        queue = deque([warehouse.depot])
        while queue:
            for neighbor in graph.neighbors[queue.popleft()]:
                if neighbor not in reached:
                    reached.add(neighbor)
                    queue.append(neighbor)
    seen_ids: set[str] = set()
    for item in warehouse.items:
        if item.id in seen_ids:
            errors.append(f"Duplicate item ID: {item.id}")
        seen_ids.add(item.id)
        shelf = shelf_by_id.get(item.shelf_id)
        if shelf is None or item.shelf_cell not in shelf.cells:
            errors.append(f"Item {item.id} is not on its assigned shelf")
        if item.stop_node in warehouse.shelf_cells:
            errors.append(f"Item {item.id} stop node is inside a shelf")
        if not (0 <= item.stop_node[0] < warehouse.width and 0 <= item.stop_node[1] < warehouse.height):
            errors.append(f"Item {item.id} stop node is outside the warehouse")
        if sum(abs(a - b) for a, b in zip(item.shelf_cell, item.stop_node)) != 1:
            errors.append(f"Item {item.id} stop node is not adjacent to its shelf position")
        if item.side in {"left", "right"}:
            expected_x = item.shelf_cell[0] + (-1 if item.side == "left" else 1)
            if item.stop_node != (expected_x, item.shelf_cell[1]):
                errors.append(f"Item {item.id} stop node does not match its shelf half")
        if item.stop_node not in graph.safe_nodes:
            errors.append(f"Item {item.id} stop node is unsafe for this cart size")
        elif item.stop_node not in reached:
            errors.append(f"Item {item.id} stop node is unreachable from the depot")
    return errors
