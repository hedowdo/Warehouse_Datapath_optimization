# Warehouse Pathfinding Lab

A local browser app for comparing how quickly four shortest-path algorithms search multi-item warehouse routes, plus a separate two cart order simulation. The benchmark measures Python search time and node expansions on controlled grid layouts.

## Run

Install [Python 3.11](https://www.python.org/downloads/), then in PowerShell from this folder:

```powershell
py -3.11 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/`. Stop the server with Ctrl+C. To run the checks, install `requirements-dev.txt` and run `& .\.venv\Scripts\python.exe -m pytest tests -q`.

## What to try

1. Select one of four warehouse layouts. Each has a **21 × 14 grid**, **24 shelf cells**, **48 items** (two per cell), and the depot at **(10, 13)**. The shelf arrangement changes while the warehouse size and storage capacity stay fixed. Shelf runs span multiple cells.
2. Hover or select an item. Its left or right shelf half and adjacent pickup stop are highlighted on the map. The cart travels to the corresponding floor node, not into the shelf.
3. Add several items and select **Plan & compare**. The next pickup is chosen by actual BFS route distance from the current stop. Equal-distance stops use item ID as a stable tie breaker. The route returns to the depot. All four algorithms then search that same pickup sequence seven times, and the table shows median search time, nodes explored, and route steps.
4. Choose an algorithm or click its result row to replay its route or explored nodes. For up to eight distinct stops, the app also shows the exact best stop-order distance as a reference. Download the selected-order comparison as CSV or the full plan and measurements as JSON.
5. Run the larger seeded benchmark across layouts and order sizes. The same item-ID orders are reused across layouts, and every algorithm receives the same pickup sequence within a layout. Download per-run CSV or the full JSON result.
6. Open **Two carts**, choose items, select **Review order**, then **Save draft**. Repeat to prepare several orders before moving a cart. Use **Send next draft** to send them in order, or **Send this order** on an individual draft. A sent order starts on an available cart; if both carts are busy, it enters the first in, first out cart queue. Staged drafts remain separate from that queue and are kept until sent or removed. Play, pause, step, or reset the simulation. Both carts may be at the depot; elsewhere they avoid sharing a node or swapping positions across one edge in the same tick.

## Model and interpretation

- The graph has four adjacent moves per open node, each with equal cost. Shelf cells are blocked. Diagonal moves, heading, turning time, and physical cart dimensions are outside this algorithm-speed experiment. Each shelf cell has two item halves, with a designated stop node on the matching side.
- Every method finds a shortest path between the same ordered stops. On this equal-cost grid, they should agree on step count for a given layout and order. The comparison measures the computation needed to find each route; it does not estimate real-world cart travel time.
- Search timing is measured with `perf_counter_ns` inside Python, without browser drawing or animation. Short computations vary with machine load. Use repeated runs and medians, and do not interpret millisecond differences as robot hardware measurements.
- Stop ordering uses the same route-distance rule for every algorithm. Its measured time is reported separately in the plan JSON and excluded from algorithm search-time comparisons.
- The four layouts are controlled experiments, not claims about the most common commercial warehouse architecture. Item IDs remain consistent across layouts while their shelf coordinates change.
- The two cart view is a discrete movement simulation driven by browser ticks. Nearest next pickup ordering uses BFS distance, as in the route explorer. The selected algorithm plans a nominal route, then the simulation schedules waits or detours around the other cart. Its travel ticks and wait time are not part of the algorithm speed measurements. Each browser tab has its own simulation session. That session starts fresh when the page is reloaded or the layout changes.

The Python implementation is in `app/`, browser files are in `app/static/`, and checks are in `tests/`. All data is generated locally. No internet access or account is required after installing dependencies.
