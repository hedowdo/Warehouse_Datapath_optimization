import pytest

from app.grid import build_grid
from app.model import Warehouse
from app.search import NoRouteError, search


ALGORITHMS = ("bfs", "bibfs", "astar", "dijkstra")


def tiny_graph(width, height, shelves=()):
    warehouse = Warehouse(
        id="tiny",
        name="Tiny fixture",
        width=width,
        height=height,
        shelf_cells=frozenset(shelves),
        shelves=(),
        items=(),
        depot=(0, 0),
    )
    return build_grid(warehouse, radius_cells=0, margin_cells=0)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_search_finds_six_step_route_around_shelf_wall(algorithm):
    graph = tiny_graph(5, 3, shelves={(2, 0), (2, 1)})
    result = search(graph, (0, 1), (4, 1), algorithm)
    assert result.path[0] == (0, 1)
    assert result.path[-1] == (4, 1)
    assert len(result.path) - 1 == 6
    assert all(b in graph.neighbors[a] for a, b in zip(result.path, result.path[1:]))
    assert result.expanded > 0
    assert result.trace == []


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_search_reports_no_route_through_complete_wall(algorithm):
    graph = tiny_graph(3, 3, shelves={(1, 0), (1, 1), (1, 2)})
    with pytest.raises(NoRouteError):
        search(graph, (0, 1), (2, 1), algorithm)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_start_equal_goal_needs_no_travel(algorithm):
    graph = tiny_graph(3, 3)
    assert search(graph, (1, 1), (1, 1), algorithm).path == [(1, 1)]


def test_bfs_uses_stable_north_east_south_west_tie_order():
    graph = tiny_graph(3, 3)
    assert search(graph, (0, 0), (1, 1), "bfs").path == [(0, 0), (1, 0), (1, 1)]


def test_bidirectional_trace_counts_both_frontiers():
    graph = tiny_graph(7, 3)
    result = search(graph, (0, 1), (6, 1), "bibfs", record_trace=True)
    assert result.path[0] == (0, 1)
    assert result.path[-1] == (6, 1)
    assert len(result.path) - 1 == 6
    assert result.expanded == len(result.trace)
    assert (0, 1) in result.trace
    assert (6, 1) in result.trace
