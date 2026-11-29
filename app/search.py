from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from time import perf_counter_ns

from .model import GridGraph, Node


class NoRouteError(ValueError):
    """No safe grid route connects the requested nodes."""


@dataclass(frozen=True)
class SearchResult:
    path: list[Node]
    expanded: int
    elapsed_ns: int
    trace: list[Node]


def _path(parents: dict[Node, Node | None], goal: Node) -> list[Node]:
    result = [goal]
    while parents[result[-1]] is not None:
        result.append(parents[result[-1]])
    result.reverse()
    return result


def _bfs(graph: GridGraph, start: Node, goal: Node, record_trace: bool) -> SearchResult:
    began = perf_counter_ns()
    queue = deque([start])
    parents: dict[Node, Node | None] = {start: None}
    trace: list[Node] = []
    expanded = 0
    while queue:
        node = queue.popleft()
        expanded += 1
        if record_trace:
            trace.append(node)
        if node == goal:
            return SearchResult(_path(parents, goal), expanded, perf_counter_ns() - began, trace)
        for neighbor in graph.neighbors[node]:
            if neighbor not in parents:
                parents[neighbor] = node
                queue.append(neighbor)
    raise NoRouteError(f"No route from {start} to {goal}")


def _bidirectional(graph: GridGraph, start: Node, goal: Node, record_trace: bool) -> SearchResult:
    began = perf_counter_ns()
    from_start: dict[Node, Node | None] = {start: None}
    from_goal: dict[Node, Node | None] = {goal: None}
    start_frontier = [start]
    goal_frontier = [goal]
    trace: list[Node] = []
    expanded = 0

    def expand(
        frontier: list[Node], own: dict[Node, Node | None], other: dict[Node, Node | None]
    ) -> tuple[list[Node], Node | None]:
        nonlocal expanded
        next_frontier: list[Node] = []
        for node in frontier:
            expanded += 1
            if record_trace:
                trace.append(node)
            for neighbor in graph.neighbors[node]:
                if neighbor in own:
                    continue
                own[neighbor] = node
                if neighbor in other:
                    return next_frontier, neighbor
                next_frontier.append(neighbor)
        return next_frontier, None

    while start_frontier and goal_frontier:
        start_frontier, meeting = expand(start_frontier, from_start, from_goal)
        if meeting is not None:
            break
        goal_frontier, meeting = expand(goal_frontier, from_goal, from_start)
        if meeting is not None:
            break
    else:
        raise NoRouteError(f"No route from {start} to {goal}")

    left = _path(from_start, meeting)
    right: list[Node] = []
    node = from_goal[meeting]
    while node is not None:
        right.append(node)
        node = from_goal[node]
    return SearchResult(left + right, expanded, perf_counter_ns() - began, trace)


def _priority_search(
    graph: GridGraph, start: Node, goal: Node, algorithm: str, record_trace: bool
) -> SearchResult:
    began = perf_counter_ns()
    heuristic = (
        (lambda node: abs(node[0] - goal[0]) + abs(node[1] - goal[1]))
        if algorithm == "astar"
        else (lambda node: 0)
    )
    sequence = count()
    heap: list[tuple[int, int, int, Node]] = [(heuristic(start), 0, next(sequence), start)]
    parents: dict[Node, Node | None] = {start: None}
    best_cost = {start: 0}
    closed: set[Node] = set()
    trace: list[Node] = []
    expanded = 0
    while heap:
        _, distance, _, node = heappop(heap)
        if node in closed or distance != best_cost[node]:
            continue
        closed.add(node)
        expanded += 1
        if record_trace:
            trace.append(node)
        if node == goal:
            return SearchResult(_path(parents, goal), expanded, perf_counter_ns() - began, trace)
        for neighbor in graph.neighbors[node]:
            next_distance = distance + 1
            if next_distance < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = next_distance
                parents[neighbor] = node
                heappush(
                    heap,
                    (next_distance + heuristic(neighbor), next_distance, next(sequence), neighbor),
                )
    raise NoRouteError(f"No route from {start} to {goal}")


def search(
    graph: GridGraph, start: Node, goal: Node, algorithm: str, record_trace: bool = False
) -> SearchResult:
    if algorithm not in {"bfs", "bibfs", "astar", "dijkstra"}:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    if start not in graph.safe_nodes or goal not in graph.safe_nodes:
        raise NoRouteError("Start or goal is unsafe for this cart size")
    if start == goal:
        return SearchResult([start], 0, 0, [])
    if algorithm == "bfs":
        return _bfs(graph, start, goal, record_trace)
    if algorithm == "bibfs":
        return _bidirectional(graph, start, goal, record_trace)
    return _priority_search(graph, start, goal, algorithm, record_trace)
