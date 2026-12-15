from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from threading import RLock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .benchmark import compare_order, run_benchmark
from .grid import build_grid, validate_items
from .fleet import Fleet
from .layouts import get_layout, list_layouts
from .orders import plan_order

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Warehouse Pathfinding Lab")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_fleet_lock = RLock()
_fleet = Fleet(build_grid(get_layout("regular"), 0, 0))


def _warehouse_payload(layout_id: str) -> dict:
    warehouse = get_layout(layout_id)
    graph = build_grid(warehouse, 0, 0)
    return {
        "id": warehouse.id,
        "name": warehouse.name,
        "width": warehouse.width,
        "height": warehouse.height,
        "depot": warehouse.depot,
        "shelf_cells": sorted(warehouse.shelf_cells),
        "shelves": [
            {"id": shelf.id, "cells": sorted(shelf.cells)}
            for shelf in warehouse.shelves
        ],
        "items": [asdict(item) for item in warehouse.items],
        "traversable_node_count": len(graph.safe_nodes),
    }


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/layouts")
def layouts():
    return list_layouts()


@app.get("/api/layouts/{layout_id}")
def layout(layout_id: str):
    try:
        return _warehouse_payload(layout_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/plan")
def plan(payload: dict):
    try:
        warehouse = get_layout(payload.get("layout_id", "regular"))
        graph = build_grid(warehouse, 0, 0)
        errors = validate_items(graph)
        if errors:
            raise ValueError("; ".join(errors))
        return plan_order(
            graph,
            list(payload.get("item_ids", [])),
            payload.get("algorithm", "astar"),
            record_trace=bool(payload.get("record_trace", True)),
        )
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/benchmark")
def benchmark(payload: dict):
    try:
        config = payload.get("config", {})
        return run_benchmark(
            list(payload.get("layout_ids", [entry["id"] for entry in list_layouts()])),
            [int(value) for value in payload.get("order_sizes", [3, 6])],
            seed=int(payload.get("seed", 42)),
            repeats=int(payload.get("repeats", 3)),
            config={"orders_per_size": int(config.get("orders_per_size", 5))},
        )
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/compare-order")
def compare_selected_order(payload: dict):
    try:
        warehouse = get_layout(payload.get("layout_id", "regular"))
        graph = build_grid(warehouse, 0, 0)
        errors = validate_items(graph)
        if errors:
            raise ValueError("; ".join(errors))
        return compare_order(
            graph,
            list(payload.get("item_ids", [])),
            repeats=int(payload.get("repeats", 7)),
        )
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/fleet/reset")
def reset_fleet(payload: dict):
    global _fleet
    try:
        graph = build_grid(get_layout(payload.get("layout_id", "regular")), 0, 0)
        with _fleet_lock:
            _fleet = Fleet(graph)
            return _fleet.snapshot()
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/fleet")
def fleet_status():
    with _fleet_lock:
        return _fleet.snapshot()


@app.post("/api/fleet/orders")
def submit_fleet_order(payload: dict):
    try:
        with _fleet_lock:
            return _fleet.submit(payload.get("item_ids", []), payload.get("algorithm", "astar"))
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/fleet/tick")
def tick_fleet():
    with _fleet_lock:
        return _fleet.tick()
