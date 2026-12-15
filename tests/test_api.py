from fastapi.testclient import TestClient

from app.server import app

client = TestClient(app)


def test_layout_payload_shows_item_shelf_and_pickup_node():
    response = client.get("/api/layouts/regular")
    assert response.status_code == 200
    body = response.json()
    assert body["depot"] == [10, 13]
    assert len(body["shelf_cells"]) == 24
    assert len(body["items"]) == 48
    assert {item["side"] for item in body["items"]} == {"left", "right"}
    assert body["items"][0]["stop_node"] != body["items"][0]["shelf_cell"]
    assert "description" not in body


def test_valid_plan_returns_to_depot():
    response = client.post("/api/plan", json={
        "layout_id": "regular", "item_ids": ["I01", "I11", "I24"], "algorithm": "astar"
    })
    assert response.status_code == 200
    body = response.json()
    assert body["legs"][-1]["to"] == [10, 13]
    assert len(body["ordered_item_ids"]) == 3
    assert body["metrics"]["total_steps"] > 0


def test_empty_order_is_accepted():
    response = client.post("/api/plan", json={"layout_id": "regular", "item_ids": []})
    assert response.status_code == 200
    assert response.json()["metrics"]["total_steps"] == 0


def test_bad_layout_algorithm_and_item_get_clear_errors():
    cases = [
        {"layout_id": "missing", "item_ids": []},
        {"layout_id": "regular", "item_ids": ["I01"], "algorithm": "guess"},
        {"layout_id": "regular", "item_ids": ["missing"]},
    ]
    for payload in cases:
        response = client.post("/api/plan", json=payload)
        assert response.status_code == 400
        assert response.json()["detail"]


def test_benchmark_returns_reproducible_order_sets():
    payload = {"layout_ids": ["regular"], "order_sizes": [2], "seed": 11,
               "repeats": 1, "config": {"orders_per_size": 1}}
    first = client.post("/api/benchmark", json=payload)
    second = client.post("/api/benchmark", json=payload)
    assert first.status_code == second.status_code == 200
    assert len(first.json()["runs"]) == 4
    assert [row["requested_item_ids"] for row in first.json()["runs"]] == [
        row["requested_item_ids"] for row in second.json()["runs"]
    ]


def test_selected_order_comparison_has_four_algorithms():
    response = client.post("/api/compare-order", json={
        "layout_id": "regular", "item_ids": ["I01", "I08"], "repeats": 2,
    })
    assert response.status_code == 200
    body = response.json()
    assert len(body["runs"]) == 8
    assert len({row["total_steps"] for row in body["runs"]}) == 1
    assert "estimated_total_seconds" not in body["runs"][0]


def test_fleet_api_dispatches_queues_and_resets_on_layout_change():
    created = client.post("/api/fleet/sessions", json={"layout_id": "regular"})
    assert created.status_code == 200
    session_id = created.json()["session_id"]
    assert len(created.json()["carts"]) == 2
    for item in ("I01", "I25", "I11"):
        response = client.post(f"/api/fleet/sessions/{session_id}/orders", json={"item_ids": [item], "algorithm": "astar"})
        assert response.status_code == 200
    assert response.json()["queue"] == ["O003"]
    assert client.post(f"/api/fleet/sessions/{session_id}/tick").json()["tick"] == 1
    reset = client.post("/api/fleet/sessions", json={"layout_id": "short_runs"})
    assert reset.json()["layout_id"] == "short_runs"
    assert reset.json()["orders"] == []
    assert client.post(f"/api/fleet/sessions/{reset.json()['session_id']}/orders", json={"item_ids": []}).status_code == 400


def test_fleet_sessions_are_isolated_and_old_session_can_be_closed():
    first = client.post("/api/fleet/sessions", json={"layout_id": "regular"}).json()["session_id"]
    client.post(f"/api/fleet/sessions/{first}/orders", json={"item_ids": ["I01"]})
    second = client.post("/api/fleet/sessions", json={"layout_id": "wide_middle"}).json()["session_id"]
    assert first != second
    assert client.get(f"/api/fleet/sessions/{first}").json()["orders"][0]["id"] == "O001"
    assert client.get(f"/api/fleet/sessions/{second}").json()["orders"] == []
    client.post(f"/api/fleet/sessions/{second}/tick")
    assert client.get(f"/api/fleet/sessions/{first}").json()["tick"] == 0
    assert client.delete(f"/api/fleet/sessions/{first}").status_code == 204
    assert client.get(f"/api/fleet/sessions/{first}").status_code == 404
