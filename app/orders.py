from __future__ import annotations

from functools import lru_cache
from time import perf_counter_ns

from .model import GridGraph, Node
from .search import search


def _optimal_reference(depot: Node, stops: list[Node], distances: dict[tuple[Node, Node], int]) -> dict | None:
    if len(stops) > 8:
        return None
    if not stops:
        return {"total_steps": 0, "ordered_stops": []}

    @lru_cache(None)
    def solve(here: Node, remaining: tuple[Node, ...]) -> tuple[int, tuple[Node, ...]]:
        if not remaining:
            return distances[here, depot], ()
        choices = []
        for stop in remaining:
            tail_cost, tail_order = solve(stop, tuple(node for node in remaining if node != stop))
            choices.append((distances[here, stop] + tail_cost, (stop,) + tail_order))
        return min(choices)

    cost, order = solve(depot, tuple(sorted(stops)))
    return {"total_steps": cost, "ordered_stops": list(order)}


def plan_order(
    graph: GridGraph,
    item_ids: list[str],
    algorithm: str,
    record_trace: bool = False,
    calculate_exact: bool = True,
) -> dict:
    if algorithm not in {"bfs", "bibfs", "astar", "dijkstra"}:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    items_by_id = {item.id: item for item in graph.warehouse.items}
    unknown = [item_id for item_id in item_ids if item_id not in items_by_id]
    if unknown:
        raise ValueError(f"Unknown items: {', '.join(unknown)}")

    depot = graph.warehouse.depot
    grouped: dict[Node, list[str]] = {}
    for item_id in item_ids:
        grouped.setdefault(items_by_id[item_id].stop_node, []).append(item_id)
    stops = list(grouped)

    ordering_began = perf_counter_ns()
    distances: dict[tuple[Node, Node], int] = {}

    def distance(a: Node, b: Node) -> int:
        if (a, b) not in distances:
            result = len(search(graph, a, b, "bfs").path) - 1
            distances[a, b] = result
            distances[b, a] = result
        return distances[a, b]

    ordered_stops: list[Node] = []
    remaining = set(stops)
    here = depot
    while remaining:
        chosen = min(remaining, key=lambda stop: (distance(here, stop), min(grouped[stop])))
        ordered_stops.append(chosen)
        remaining.remove(chosen)
        here = chosen
    ordering_ns = perf_counter_ns() - ordering_began

    ordered_item_ids = [item_id for stop in ordered_stops for item_id in sorted(grouped[stop])]
    legs: list[dict] = []
    path: list[Node] = [depot]
    expanded = 0
    planning_ns = 0
    current = depot
    for destination in ordered_stops + ([depot] if ordered_stops else []):
        result = search(graph, current, destination, algorithm, record_trace)
        steps = len(result.path) - 1
        legs.append({
            "from": current,
            "to": destination,
            "path": result.path,
            "steps": steps,
            "expanded": result.expanded,
            "planning_ns": result.elapsed_ns,
            "trace": result.trace if record_trace else [],
            "item_ids": sorted(grouped.get(destination, [])) if destination != depot else [],
        })
        path.extend(result.path[1:])
        expanded += result.expanded
        planning_ns += result.elapsed_ns
        current = destination

    total_steps = len(path) - 1

    exact_reference = None
    if calculate_exact and len(stops) <= 8:
        for a in [depot] + stops:
            for b in [depot] + stops:
                if a != b:
                    distance(a, b)
                else:
                    distances[a, b] = 0
        exact_reference = _optimal_reference(depot, stops, distances)

    return {
        "layout_id": graph.warehouse.id,
        "algorithm": algorithm,
        "requested_item_ids": list(item_ids),
        "ordered_item_ids": ordered_item_ids,
        "ordered_stops": ordered_stops,
        "legs": legs,
        "path": path,
        "exact_reference": exact_reference,
        "metrics": {
            "total_steps": total_steps,
            "expanded_nodes": expanded,
            "ordering_ns": ordering_ns,
            "planning_ns": planning_ns,
        },
    }
