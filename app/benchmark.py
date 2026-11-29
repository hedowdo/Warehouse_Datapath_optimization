from __future__ import annotations

from collections import defaultdict
from random import Random
from statistics import median

from .grid import build_grid, validate_items
from .layouts import get_layout
from .orders import plan_order

ALGORITHMS = ("bfs", "bibfs", "astar", "dijkstra")
DEFAULT_CONFIG = {
    "orders_per_size": 5,
}


def run_benchmark(
    layout_ids: list[str], order_sizes: list[int], seed: int = 42,
    repeats: int = 3, config: dict | None = None,
) -> dict:
    settings = DEFAULT_CONFIG | (config or {})
    if repeats < 1 or settings["orders_per_size"] < 1:
        raise ValueError("repeats and orders_per_size must be positive")
    if not layout_ids or not order_sizes:
        raise ValueError("Select at least one layout and order size")
    rng = Random(seed)
    canonical_ids = [item.id for item in get_layout(layout_ids[0]).items]
    orders_by_size: dict[int, list[list[str]]] = {}
    for order_size in order_sizes:
        if not 1 <= order_size <= len(canonical_ids):
            raise ValueError(f"Order size must be between 1 and {len(canonical_ids)}")
        orders_by_size[order_size] = [
            rng.sample(canonical_ids, order_size)
            for _ in range(settings["orders_per_size"])
        ]
    runs = []
    for layout_id in layout_ids:
        graph = build_grid(get_layout(layout_id), 0, 0)
        errors = validate_items(graph)
        if errors:
            raise ValueError("; ".join(errors))
        if {item.id for item in graph.warehouse.items} != set(canonical_ids):
            raise ValueError("Layouts must have identical item IDs for a fair comparison")
        for order_size in order_sizes:
            for order_index, selected in enumerate(orders_by_size[order_size]):
                for repeat in range(repeats):
                    rotated = ALGORITHMS[repeat % len(ALGORITHMS):] + ALGORITHMS[:repeat % len(ALGORITHMS)]
                    for algorithm in rotated:
                        plan = plan_order(
                            graph, selected, algorithm, calculate_exact=False,
                        )
                        metrics = plan["metrics"]
                        runs.append({
                            "layout_id": layout_id,
                            "order_size": order_size,
                            "order_index": order_index,
                            "repeat": repeat,
                            "algorithm": algorithm,
                            "requested_item_ids": selected,
                            "ordered_item_ids": plan["ordered_item_ids"],
                            "total_steps": metrics["total_steps"],
                            "expanded_nodes": metrics["expanded_nodes"],
                            "ordering_ms": metrics["ordering_ns"] / 1e6,
                            "planning_ms": metrics["planning_ns"] / 1e6,
                        })

    groups: dict[tuple[str, int, str], list[dict]] = defaultdict(list)
    for row in runs:
        groups[row["layout_id"], row["order_size"], row["algorithm"]].append(row)
    summary = []
    for (layout_id, order_size, algorithm), rows in sorted(groups.items()):
        summary.append({
            "layout_id": layout_id,
            "order_size": order_size,
            "algorithm": algorithm,
            "samples": len(rows),
            "median_steps": median(row["total_steps"] for row in rows),
            "median_expanded_nodes": median(row["expanded_nodes"] for row in rows),
            "median_ordering_ms": median(row["ordering_ms"] for row in rows),
            "median_planning_ms": median(row["planning_ms"] for row in rows),
            "min_planning_ms": min(row["planning_ms"] for row in rows),
            "max_planning_ms": max(row["planning_ms"] for row in rows),
        })
    return {"seed": seed, "repeats": repeats, "config": settings, "runs": runs, "summary": summary}


def compare_order(graph, item_ids: list[str], repeats: int = 7) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be positive")
    runs = []
    for repeat in range(repeats):
        rotated = ALGORITHMS[repeat % len(ALGORITHMS):] + ALGORITHMS[:repeat % len(ALGORITHMS)]
        for algorithm in rotated:
            plan = plan_order(graph, item_ids, algorithm, calculate_exact=False)
            metrics = plan["metrics"]
            runs.append({
                "repeat": repeat,
                "algorithm": algorithm,
                "requested_item_ids": list(item_ids),
                "ordered_item_ids": plan["ordered_item_ids"],
                "total_steps": metrics["total_steps"],
                "expanded_nodes": metrics["expanded_nodes"],
                "planning_ms": metrics["planning_ns"] / 1e6,
            })
    summary = []
    for algorithm in ALGORITHMS:
        rows = [row for row in runs if row["algorithm"] == algorithm]
        summary.append({
            "algorithm": algorithm,
            "samples": len(rows),
            "total_steps": rows[0]["total_steps"],
            "median_expanded_nodes": median(row["expanded_nodes"] for row in rows),
            "median_planning_ms": median(row["planning_ms"] for row in rows),
            "min_planning_ms": min(row["planning_ms"] for row in rows),
            "max_planning_ms": max(row["planning_ms"] for row in rows),
        })
    return {"repeats": repeats, "runs": runs, "summary": summary}
