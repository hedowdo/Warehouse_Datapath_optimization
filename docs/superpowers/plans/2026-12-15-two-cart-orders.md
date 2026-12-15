# Two Cart Orders Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show 48 half shelf items and two carts processing staggered orders with a first in, first out queue.

**Architecture:** Extend the item model and layout generator. Add a Python fleet simulation with time aware collision free routes and per-tab FastAPI sessions. Add a separate browser simulation view and update both maps to render shelf halves.

**Tech Stack:** Python, FastAPI, vanilla JavaScript, SVG, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-two-cart-orders-design.md`

## Global Constraints

- Four direction unit grid, 21 × 14 nodes, 24 shelf cells, shared depot at (10, 13).
- Benchmark timing is independent of fleet simulation.
- Two carts, first in first out waiting orders, shared depot, no non depot node collision or edge swap.

## Review Focus

- An order sent while one cart is moving starts on the other idle cart without resetting the first.
- A third order waits while both carts are busy, then starts on the first cart to return.
- Simultaneous routes never share a floor node or swap an edge in one tick outside the depot.
- Changing layout resets active and queued orders to the selected layout.
- Both halves of the same shelf cell remain independently selectable and map to opposite pickup stops.

### Task 1: Shelf halves

**Files:** `app/model.py`, `app/layouts.py`, `app/grid.py`, `app/static/app.js`, `app/static/index.html`, `tests/test_layouts.py`, `tests/test_api.py`.

- [x] Add failing tests for 48 distinct item IDs, two items per shelf cell, opposite adjacent stops, and API payload side fields.
- [x] Run focused tests and observe the expected failure.
- [x] Add the item side and generated item catalog; validate half assignments; update shelf rendering and fixed inventory copy.
- [x] Run focused and existing tests.

### Task 2: Fleet engine and API

**Files:** `app/fleet.py`, `app/server.py`, `tests/test_fleet.py`, `tests/test_api.py`.

- [x] Add failing tests for staggered dispatch, FIFO queue, return to depot, collision avoidance, edge swap avoidance, and API validation/reset.
- [x] Run focused tests and observe the expected failure.
- [x] Implement fleet state, order assignment, time aware routes, session creation, tick and snapshot endpoints.
- [x] Run focused and existing tests.

### Task 3: Simulation view

**Files:** `app/static/index.html`, `app/static/app.js`, `app/static/style.css`, `README.md`.

- [x] Add an independently usable two cart view with item selection, send order, playback, queue, and status displays.
- [x] Render each cart and its route on the map; keep route explorer and benchmark navigation working.
- [x] Document simulation semantics and verify JavaScript syntax and the API behavior.

## Final Checks

- [x] Run the full pytest suite and JavaScript syntax check.
- [x] Inspect the app in a browser and verify a second order submitted during motion and a third queued order.
- [x] Address whole-branch review: isolate tab sessions, guard stale layout responses, and disable idle playback.
- [ ] Review the diff, commit the branch, and publish the update to the existing repository.
