from app.fleet import Fleet
from app.grid import build_grid
from app.layouts import get_layout
from app.orders import plan_order


def fleet():
    return Fleet(build_grid(get_layout("regular"), 0, 0))


def order(snapshot, order_id):
    return next(entry for entry in snapshot["orders"] if entry["id"] == order_id)


def test_second_order_starts_on_idle_cart_while_first_is_moving():
    simulation = fleet()
    first = simulation.submit(["I01", "I23"], "astar")
    ticked = simulation.tick()
    before = simulation.snapshot()["carts"][0]["position"]
    second = simulation.submit(["I25", "I48"], "bfs")
    assert [first["revision"], ticked["revision"], second["revision"]] == [1, 2, 3]
    assert order(second, "O001")["status"] == "active"
    assert order(second, "O002")["status"] == "active"
    assert [cart["order_id"] for cart in second["carts"]] == ["O001", "O002"]
    assert second["carts"][0]["position"] == before
    assert first["tick"] == 0


def test_uncontended_cart_follows_selected_algorithm_route():
    simulation = fleet()
    selected = ["I19"]
    expected = plan_order(simulation.graph, selected, "bibfs", calculate_exact=False)["path"]
    current = simulation.submit(selected, "bibfs")
    assert current["carts"][0]["route"] == [list(node) for node in expected]


def test_third_and_fourth_orders_wait_fifo_until_carts_return():
    simulation = fleet()
    simulation.submit(["I01"], "astar")
    simulation.submit(["I25"], "astar")
    third = simulation.submit(["I11"], "astar")
    fourth = simulation.submit(["I35"], "astar")
    assert third["queue"] == ["O003"]
    assert fourth["queue"] == ["O003", "O004"]
    assert order(fourth, "O003")["status"] == "queued"
    for _ in range(300):
        current = simulation.tick()
        if order(current, "O003")["status"] != "queued":
            break
    assert order(current, "O003")["status"] == "active"
    assert order(current, "O004")["status"] == "queued"
    for _ in range(600):
        current = simulation.tick()
        if all(entry["status"] == "completed" for entry in current["orders"]):
            break
    assert all(entry["status"] == "completed" for entry in current["orders"])
    assert all(set(entry["picked_item_ids"]) == set(entry["item_ids"]) for entry in current["orders"])
    assert all(cart["position"] == [10, 13] for cart in current["carts"])


def test_simultaneous_orders_never_share_floor_node_or_swap_edge():
    simulation = fleet()
    simulation.submit(["I01", "I02"], "astar")
    simulation.submit(["I01", "I02"], "astar")
    previous = simulation.snapshot()["carts"]
    saw_both_moving = False
    for _ in range(180):
        current = simulation.tick()["carts"]
        a, b = current
        old_a, old_b = previous
        if a["order_id"] and b["order_id"]:
            saw_both_moving = True
        assert a["position"] != b["position"] or a["position"] == [10, 13]
        assert not (
            old_a["position"] == b["position"]
            and old_b["position"] == a["position"]
            and old_a["position"] != old_b["position"]
        )
        previous = current
    assert saw_both_moving


def test_staggered_competing_orders_finish_on_every_layout():
    for layout_id in ("regular", "wide_middle", "long_runs", "short_runs"):
        simulation = Fleet(build_grid(get_layout(layout_id), 0, 0))
        simulation.submit(["I01", "I24", "I25", "I48"], "bibfs")
        for _ in range(5):
            simulation.tick()
        simulation.submit(["I01", "I24", "I25", "I48"], "astar")
        previous = simulation.snapshot()["carts"]
        for _ in range(300):
            current = simulation.tick()
            a, b = current["carts"]
            assert a["position"] != b["position"] or a["position"] == [10, 13]
            assert not (
                previous[0]["position"] == b["position"]
                and previous[1]["position"] == a["position"]
                and previous[0]["position"] != previous[1]["position"]
            )
            previous = current["carts"]
            if all(entry["status"] == "completed" for entry in current["orders"]):
                break
        assert all(entry["status"] == "completed" for entry in current["orders"]), layout_id


def test_invalid_or_empty_order_does_not_change_fleet():
    simulation = fleet()
    for item_ids, algorithm in [([], "astar"), (["missing"], "astar"), (["I01"], "guess")]:
        try:
            simulation.submit(item_ids, algorithm)
        except ValueError:
            pass
        else:
            assert False, "Expected an invalid order to be rejected"
    assert simulation.snapshot()["orders"] == []
