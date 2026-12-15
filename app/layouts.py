from __future__ import annotations

from .model import Item, Node, Shelf, Warehouse

WIDTH = 21
HEIGHT = 14
DEPOT: Node = (10, 13)

NAMES = (
    "Milk", "Bread", "Rice", "Eggs", "Pasta", "Cereal",
    "Water", "Juice", "Tea", "Coffee", "Sugar", "Flour",
    "Apples", "Bananas", "Potatoes", "Onions", "Soap", "Shampoo",
    "Tissues", "Detergent", "Beans", "Oil", "Salt", "Biscuits",
)
NAMES_RIGHT = (
    "Cheese", "Yogurt", "Lentils", "Butter", "Noodles", "Oats",
    "Sparkling Water", "Soda", "Herbal Tea", "Cocoa", "Honey", "Baking Powder",
    "Oranges", "Grapes", "Carrots", "Tomatoes", "Toothpaste", "Conditioner",
    "Paper Towels", "Dish Soap", "Chickpeas", "Vinegar", "Pepper", "Crackers",
)

_PRESETS = {
    "regular": {
        "name": "Regular aisles",
        "xs": (3, 7, 11, 15),
        "ys": (2, 3, 4, 9, 10, 11),
    },
    "wide_middle": {
        "name": "Wider middle aisle",
        "xs": (3, 7, 13, 17),
        "ys": (2, 3, 4, 9, 10, 11),
    },
    "long_runs": {
        "name": "Long shelf runs",
        "xs": (3, 7, 11, 15),
        "ys": (4, 5, 6, 7, 8, 9),
    },
    "short_runs": {
        "name": "Short shelf runs",
        "xs": (3, 7, 11, 15),
        "ys": (2, 3, 6, 7, 10, 11),
    },
}


def _runs(values: tuple[int, ...]) -> list[tuple[int, ...]]:
    result: list[list[int]] = []
    for value in values:
        if not result or value != result[-1][-1] + 1:
            result.append([value])
        else:
            result[-1].append(value)
    return [tuple(run) for run in result]


def get_layout(layout_id: str) -> Warehouse:
    if layout_id not in _PRESETS:
        raise ValueError(f"Unknown layout: {layout_id}")
    preset = _PRESETS[layout_id]
    xs = preset["xs"]
    ys = preset["ys"]
    shelf_cells = frozenset((x, y) for x in xs for y in ys)
    shelves: list[Shelf] = []
    shelf_for_cell: dict[Node, str] = {}
    for col, x in enumerate(xs, start=1):
        for segment, run in enumerate(_runs(ys), start=1):
            shelf_id = f"R{col}-{segment}"
            cells = frozenset((x, y) for y in run)
            shelves.append(Shelf(shelf_id, cells))
            for cell in cells:
                shelf_for_cell[cell] = shelf_id

    positions = [(x, y) for x in xs for y in ys]
    items = tuple(
        Item(
            id=f"I{index + (24 if side == 'right' else 0):02d}",
            name=(NAMES_RIGHT if side == "right" else NAMES)[index - 1],
            shelf_id=shelf_for_cell[(x, y)],
            shelf_cell=(x, y),
            stop_node=(x + 1 if side == "right" else x - 1, y),
            side=side,
        )
        for index, (x, y) in enumerate(positions, start=1)
        for side in ("left", "right")
    )
    return Warehouse(
        id=layout_id,
        name=preset["name"],
        width=WIDTH,
        height=HEIGHT,
        shelf_cells=shelf_cells,
        shelves=tuple(shelves),
        items=items,
        depot=DEPOT,
    )


def list_layouts() -> list[dict]:
    return [
        {"id": layout_id, "name": preset["name"]}
        for layout_id, preset in _PRESETS.items()
    ]
