"""Deterministic two cart order simulation, separate from benchmark timings."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from heapq import heappop, heappush
from threading import RLock

from .model import GridGraph, Node
from .orders import plan_order


@dataclass
class _Cart:
    id: str
    depot: Node
    order_id: str | None = None
    route: list[Node] = field(default_factory=list)
    pickup_at: dict[int, list[str]] = field(default_factory=dict)
    start_tick: int = 0
    cursor: int = 0

    @property
    def position(self) -> Node:
        return self.route[self.cursor] if self.route else self.depot

    def position_at(self, tick: int) -> Node:
        if not self.order_id or tick < self.start_tick:
            return self.depot
        return self.route[min(tick - self.start_tick, len(self.route) - 1)]


class Fleet:
    def __init__(self, graph: GridGraph):
        self.graph = graph
        self.tick_count = 0
        self.revision = 0
        self.carts = [_Cart("C1", graph.warehouse.depot), _Cart("C2", graph.warehouse.depot)]
        self.orders: list[dict] = []
        self.queue: deque[dict] = deque()
        self.lock = RLock()

    def submit(self, item_ids: list[str], algorithm: str = "astar") -> dict:
        with self.lock:
            if not isinstance(item_ids, list) or not item_ids or not all(isinstance(value, str) for value in item_ids):
                raise ValueError("Select at least one item for the order")
            unique_ids = list(dict.fromkeys(item_ids))
            plan = plan_order(self.graph, unique_ids, algorithm, calculate_exact=False)
            order = {
                "id": f"O{len(self.orders) + 1:03d}",
                "item_ids": unique_ids,
                "algorithm": algorithm,
                "plan": plan,
                "status": "queued",
                "cart_id": None,
                "picked_item_ids": [],
                "submitted_tick": self.tick_count,
            }
            self.orders.append(order)
            self.queue.append(order)
            self._dispatch()
            self.revision += 1
            return self.snapshot()

    def tick(self) -> dict:
        with self.lock:
            self.tick_count += 1
            for cart in self.carts:
                if not cart.order_id:
                    continue
                cart.cursor += 1
                order = self._order(cart.order_id)
                order["picked_item_ids"].extend(cart.pickup_at.get(cart.cursor, []))
                if cart.cursor == len(cart.route) - 1:
                    order["status"] = "completed"
                    order["completed_tick"] = self.tick_count
                    cart.order_id = None
                    cart.route = [cart.depot]
                    cart.pickup_at = {}
                    cart.cursor = 0
            self._dispatch()
            self.revision += 1
            return self.snapshot()

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "layout_id": self.graph.warehouse.id,
                "tick": self.tick_count,
                "revision": self.revision,
                "depot": list(self.graph.warehouse.depot),
                "carts": [{
                    "id": cart.id,
                    "status": "busy" if cart.order_id else "available",
                    "order_id": cart.order_id,
                    "position": list(cart.position),
                    "route": [list(node) for node in cart.route],
                    "route_index": cart.cursor,
                } for cart in self.carts],
                "queue": [order["id"] for order in self.queue],
                "orders": [{
                    "id": order["id"],
                    "item_ids": list(order["item_ids"]),
                    "algorithm": order["algorithm"],
                    "status": order["status"],
                    "cart_id": order["cart_id"],
                    "picked_item_ids": list(order["picked_item_ids"]),
                    "submitted_tick": order["submitted_tick"],
                    "started_tick": order.get("started_tick"),
                    "completed_tick": order.get("completed_tick"),
                } for order in self.orders],
            }

    def _order(self, order_id: str) -> dict:
        return next(order for order in self.orders if order["id"] == order_id)

    def _dispatch(self) -> None:
        for cart in self.carts:
            if not self.queue or cart.order_id:
                continue
            order = self.queue[0]
            other = next(candidate for candidate in self.carts if candidate is not cart)
            route, pickup_at = self._schedule(order["plan"], other)
            self.queue.popleft()
            cart.order_id = order["id"]
            cart.route = route
            cart.pickup_at = pickup_at
            cart.start_tick = self.tick_count
            cart.cursor = 0
            order["status"] = "active"
            order["cart_id"] = cart.id
            order["started_tick"] = self.tick_count

    def _schedule(self, plan: dict, other: _Cart) -> tuple[list[Node], dict[int, list[str]]]:
        depot = self.graph.warehouse.depot
        route = [depot]
        pickup_at: dict[int, list[str]] = {}
        here = depot
        for leg in plan["legs"]:
            destination = tuple(leg["to"])
            nominal = [tuple(node) for node in leg["path"]]
            start_tick = self.tick_count + len(route) - 1
            segment = nominal if self._path_clear(nominal, start_tick, other) else self._timed_leg(here, destination, start_tick, other)
            route.extend(segment[1:])
            if leg["item_ids"]:
                pickup_at[len(route) - 1] = list(leg["item_ids"])
            here = destination
        return route, pickup_at

    def _path_clear(self, route: list[Node], start_tick: int, other: _Cart) -> bool:
        depot = self.graph.warehouse.depot
        for index, (source, target) in enumerate(zip(route, route[1:])):
            other_now = other.position_at(start_tick + index)
            other_next = other.position_at(start_tick + index + 1)
            if target != depot and target == other_next:
                return False
            if source == other_next and target == other_now and source != target:
                return False
        return True

    def _timed_leg(self, start: Node, goal: Node, start_tick: int, other: _Cart) -> list[Node]:
        if start == goal:
            return [start]
        depot = self.graph.warehouse.depot
        max_tick = start_tick + len(other.route) + 2 * len(self.graph.safe_nodes)
        initial = (start, start_tick)
        heap: list[tuple[int, int, int, Node]] = []
        serial = 0
        heappush(heap, (abs(start[0] - goal[0]) + abs(start[1] - goal[1]), start_tick, serial, start))
        previous: dict[tuple[Node, int], tuple[Node, int] | None] = {initial: None}
        while heap:
            _, now, _, node = heappop(heap)
            if node == goal:
                result = []
                state: tuple[Node, int] | None = (node, now)
                while state is not None:
                    result.append(state[0])
                    state = previous[state]
                return list(reversed(result))
            if now >= max_tick:
                continue
            other_now, other_next = other.position_at(now), other.position_at(now + 1)
            for target in (*self.graph.neighbors[node], node):
                if target != depot and target == other_next:
                    continue
                if node == other_next and target == other_now and node != target:
                    continue
                state = (target, now + 1)
                if state in previous:
                    continue
                previous[state] = (node, now)
                serial += 1
                distance = abs(target[0] - goal[0]) + abs(target[1] - goal[1])
                heappush(heap, (now + 1 + distance, now + 1, serial, target))
        raise ValueError("No collision-free route is available for this order")
