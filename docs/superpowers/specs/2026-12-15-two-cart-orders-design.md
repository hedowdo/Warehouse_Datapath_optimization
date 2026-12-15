# Two Cart Orders Design

## Intent

Extend the thesis prototype so each shelf cell has two distinct item halves and two carts can accept orders at different times. The speed benchmark remains a separate experiment.

## Behavior

- Keep the warehouse at 21 × 14 grid nodes and 24 shelf cells in every layout. Each cell has a left and right item with a pickup stop on the corresponding adjacent floor node, giving 48 items per layout.
- Add a separate two cart simulation view. A user selects items and sends an order at any time. An idle cart starts immediately; when both are busy, orders wait in first in, first out order. A cart returns to the shared depot before becoming available.
- Movement advances one grid step per simulation tick. The carts may both occupy the depot. Elsewhere, routes must avoid occupying the same node at the same tick or swapping positions across one edge.
- Show both carts, their orders, pickup progress, and the queue. Allow pause, play, step, and reset. Each browser tab has its own local simulation session, which starts fresh on page load or layout change.
- Preserve the existing route explorer and algorithm benchmark. Their timing excludes simulation, cart waits, and animation.

## Approach

Use the existing FastAPI app to own fleet sessions and plan routes. A browser driven tick endpoint advances a deterministic simulation. On assignment, use existing nearest stop ordering, then a time aware route search that respects the other cart's scheduled future positions. The frontend submits orders and renders snapshots. This keeps cart availability and collision rules testable in Python.

The alternative was browser only state. It would reduce endpoints but make scheduling and behavioral tests harder to share with the existing path planner. A physical motion model remains outside the thesis prototype's pathfinding speed scope.
