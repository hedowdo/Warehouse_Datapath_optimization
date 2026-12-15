from __future__ import annotations

from dataclasses import dataclass

Node = tuple[int, int]


@dataclass(frozen=True)
class Shelf:
    id: str
    cells: frozenset[Node]


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    shelf_id: str
    shelf_cell: Node
    stop_node: Node
    side: str = "unspecified"


@dataclass(frozen=True)
class Warehouse:
    id: str
    name: str
    width: int
    height: int
    shelf_cells: frozenset[Node]
    shelves: tuple[Shelf, ...]
    items: tuple[Item, ...]
    depot: Node


@dataclass(frozen=True)
class GridGraph:
    warehouse: Warehouse
    radius_cells: float
    margin_cells: float
    safe_nodes: frozenset[Node]
    neighbors: dict[Node, tuple[Node, ...]]
