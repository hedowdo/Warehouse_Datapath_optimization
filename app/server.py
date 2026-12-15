from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from threading import RLock
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .benchmark import compare_order, run_benchmark
from .grid import build_grid, validate_items
from .fleet import Fleet
from .layouts import get_layout, list_layouts
from .orders import plan_order

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Warehouse Pathfinding Lab")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_session_lock = RLock()
_sessions: dict[str, tuple[Fleet, float]] = {}
_SESSION_IDLE_SECONDS = 3600


def _fleet_session(session_id: str) -> Fleet:
    with _session_lock:
        entry = _sessions.get(session_id)
        if entry is None or monotonic() - entry[1] > _SESSION_IDLE_SECONDS:
            _sessions.pop(session_id, None)
            raise HTTPException(status_code=404, detail="Simulation session not found; reload the page")
        fleet, _ = entry
        _sessions[session_id] = (fleet, monotonic())
        return fleet


def _session_snapshot(session_id: str, snapshot: dict) -> dict:
    return {"session_id": session_id, **snapshot}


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


@app.post("/api/fleet/sessions")
def create_fleet_session(payload: dict):
    try:
        graph = build_grid(get_layout(payload.get("layout_id", "regular")), 0, 0)
        session_id = uuid4().hex
        fleet = Fleet(graph)
        now = monotonic()
        with _session_lock:
            for old_id, (_, last_used) in list(_sessions.items()):
                if now - last_used > _SESSION_IDLE_SECONDS:
                    del _sessions[old_id]
            _sessions[session_id] = (fleet, now)
        return _session_snapshot(session_id, fleet.snapshot())
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/fleet/sessions/{session_id}")
def fleet_status(session_id: str):
    return _session_snapshot(session_id, _fleet_session(session_id).snapshot())


@app.delete("/api/fleet/sessions/{session_id}", status_code=204)
def close_fleet_session(session_id: str):
    with _session_lock:
        if _sessions.pop(session_id, None) is None:
            raise HTTPException(status_code=404, detail="Simulation session not found")
    return Response(status_code=204)


@app.post("/api/fleet/sessions/{session_id}/orders")
def submit_fleet_order(session_id: str, payload: dict):
    try:
        fleet = _fleet_session(session_id)
        return _session_snapshot(session_id, fleet.submit(payload.get("item_ids", []), payload.get("algorithm", "astar")))
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/fleet/sessions/{session_id}/tick")
def tick_fleet(session_id: str):
    return _session_snapshot(session_id, _fleet_session(session_id).tick())
