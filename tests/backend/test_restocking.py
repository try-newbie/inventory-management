"""
Tests for restocking API endpoints.
"""
from datetime import datetime, timedelta

import pytest

import mock_data


@pytest.fixture(autouse=True)
def clear_restocking_orders():
    """Reset the in-memory restocking orders around every test.

    The POST endpoint appends to a module-level list that outlives a single
    request, so without this an order created in one test would leak into the
    next. The list is cleared in place because main.py holds a reference to
    the same object.
    """
    mock_data.restocking_orders.clear()
    yield
    mock_data.restocking_orders.clear()


def get_forecasts_by_sku(client):
    """Return demand forecasts keyed by SKU."""
    response = client.get("/api/demand")
    assert response.status_code == 200
    return {forecast["item_sku"]: forecast for forecast in response.json()}


class TestRestockingEndpoints:
    """Test suite for restocking-related endpoints."""

    def test_get_all_restocking_orders_empty(self, client):
        """Test that no restocking orders exist before any are submitted."""
        response = client.get("/api/restocking/orders")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0

    def test_demand_forecast_unit_cost_types(self, client):
        """Test that every demand forecast has a positive unit cost."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        for forecast in response.json():
            assert "unit_cost" in forecast, f"{forecast['item_sku']} has no unit_cost"
            assert isinstance(forecast["unit_cost"], (int, float))
            assert forecast["unit_cost"] > 0, f"{forecast['item_sku']} unit_cost must be positive"

    def test_create_restocking_order(self, client):
        """Test submitting a restocking order."""
        payload = {
            "budget": 5000,
            "items": [{"sku": "WDG-001", "quantity": 10}]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert isinstance(order, dict)
        for field in ["id", "order_number", "items", "total_cost", "budget",
                      "status", "order_date", "lead_time_days", "expected_delivery"]:
            assert field in order, f"Missing field {field}"

        assert order["status"].lower() == "submitted"
        assert order["order_number"].startswith("RST-")
        assert order["budget"] == 5000
        assert len(order["items"]) == 1

    def test_restocking_order_items_structure(self, client):
        """Test that restocking order items have proper structure and types."""
        payload = {
            "budget": 5000,
            "items": [{"sku": "GSK-203", "quantity": 20}, {"sku": "FLT-405", "quantity": 5}]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        for item in response.json()["items"]:
            assert isinstance(item["sku"], str)
            assert isinstance(item["name"], str)
            assert isinstance(item["quantity"], int)
            assert isinstance(item["unit_cost"], (int, float))
            assert isinstance(item["line_total"], (int, float))
            assert isinstance(item["lead_time_days"], int)
            assert item["quantity"] > 0
            assert item["lead_time_days"] > 0

    def test_restocking_order_total_cost_calculation(self, client):
        """Test that totals are calculated from server-side unit costs."""
        forecasts = get_forecasts_by_sku(client)
        requested = {"WDG-001": 10, "GSK-203": 25}
        payload = {
            "budget": 10000,
            "items": [{"sku": sku, "quantity": quantity} for sku, quantity in requested.items()]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        expected_total = 0
        for item in order["items"]:
            forecast = forecasts[item["sku"]]
            assert item["name"] == forecast["item_name"]
            assert abs(item["unit_cost"] - forecast["unit_cost"]) < 0.01
            expected_line = requested[item["sku"]] * forecast["unit_cost"]
            assert abs(item["line_total"] - expected_line) < 0.01
            expected_total += expected_line

        assert abs(order["total_cost"] - expected_total) < 0.01

    def test_restocking_order_ignores_client_prices(self, client):
        """Test that a price supplied by the client does not change the total."""
        forecasts = get_forecasts_by_sku(client)
        payload = {
            "budget": 5000,
            "items": [{"sku": "WDG-001", "quantity": 10, "unit_cost": 0.01}]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        expected_total = 10 * forecasts["WDG-001"]["unit_cost"]
        assert abs(order["total_cost"] - expected_total) < 0.01

    def test_restocking_order_lead_time_calculation(self, client):
        """Test that the order lead time is the longest item lead time."""
        payload = {
            "budget": 20000,
            "items": [
                {"sku": "FLT-405", "quantity": 5},
                {"sku": "CTL-330", "quantity": 1},
                {"sku": "GSK-203", "quantity": 5}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        item_lead_times = [item["lead_time_days"] for item in order["items"]]
        assert len(set(item_lead_times)) > 1, "Test needs items with different lead times"
        assert order["lead_time_days"] == max(item_lead_times)

    def test_restocking_order_dates_format(self, client):
        """Test that expected delivery is the order date plus the lead time."""
        payload = {"budget": 5000, "items": [{"sku": "WDG-001", "quantity": 10}]}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert "T" in order["order_date"]
        assert "T" in order["expected_delivery"]

        order_date = datetime.fromisoformat(order["order_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])
        assert expected_delivery - order_date == timedelta(days=order["lead_time_days"])

    def test_create_restocking_order_exact_budget(self, client):
        """Test that an order costing exactly the budget is accepted."""
        forecasts = get_forecasts_by_sku(client)
        exact_budget = 3 * forecasts["PSU-501"]["unit_cost"]
        payload = {"budget": exact_budget, "items": [{"sku": "PSU-501", "quantity": 3}]}

        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

    def test_create_restocking_order_over_budget(self, client):
        """Test that an order costing more than the budget is rejected."""
        payload = {"budget": 100, "items": [{"sku": "WDG-001", "quantity": 100}]}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "budget" in data["detail"].lower()

        # A rejected order must not be stored
        assert client.get("/api/restocking/orders").json() == []

    def test_create_restocking_order_just_over_budget(self, client):
        """Test that an order one cent over the budget is rejected."""
        forecasts = get_forecasts_by_sku(client)
        budget = 3 * forecasts["PSU-501"]["unit_cost"] - 0.01
        payload = {"budget": budget, "items": [{"sku": "PSU-501", "quantity": 3}]}

        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 400

    def test_create_restocking_order_infinite_budget(self, client):
        """Test that a non-finite budget is rejected and is not stored."""
        # Sent as raw text: Infinity is not valid JSON, so the json= argument
        # would refuse to encode it, but the server's parser accepts it.
        response = client.post(
            "/api/restocking/orders",
            content='{"budget": Infinity, "items": [{"sku": "WDG-001", "quantity": 1}]}',
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 400
        assert "detail" in response.json()

        # The order list must still be readable afterwards
        list_response = client.get("/api/restocking/orders")
        assert list_response.status_code == 200
        assert list_response.json() == []

    def test_create_restocking_order_missing_fields(self, client):
        """Test that a request without budget or items fails validation."""
        response = client.post("/api/restocking/orders", json={"budget": 5000})
        assert response.status_code == 422

        response = client.post(
            "/api/restocking/orders",
            json={"items": [{"sku": "WDG-001", "quantity": 1}]}
        )
        assert response.status_code == 422

    def test_restocking_order_ids_unique(self, client):
        """Test that each submitted order gets its own id and order number."""
        payload = {"budget": 5000, "items": [{"sku": "WDG-001", "quantity": 1}]}
        created = [client.post("/api/restocking/orders", json=payload).json() for _ in range(5)]

        assert len({order["id"] for order in created}) == 5
        assert len({order["order_number"] for order in created}) == 5

    def test_create_restocking_order_nonexistent_sku(self, client):
        """Test ordering a SKU that is not in the demand forecast."""
        payload = {"budget": 5000, "items": [{"sku": "NOPE-999", "quantity": 1}]}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "not found" in data["detail"].lower()

    def test_create_restocking_order_duplicate_sku(self, client):
        """Test that the same SKU cannot appear twice in one order."""
        payload = {
            "budget": 5000,
            "items": [{"sku": "WDG-001", "quantity": 1}, {"sku": "WDG-001", "quantity": 2}]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 400
        assert "detail" in response.json()

    def test_create_restocking_order_zero_quantity(self, client):
        """Test that a zero quantity fails validation."""
        payload = {"budget": 5000, "items": [{"sku": "WDG-001", "quantity": 0}]}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 422

    def test_create_restocking_order_empty_items(self, client):
        """Test that an order with no items fails validation."""
        response = client.post("/api/restocking/orders", json={"budget": 5000, "items": []})
        assert response.status_code == 422

    def test_create_restocking_order_zero_budget(self, client):
        """Test that a zero budget fails validation."""
        payload = {"budget": 0, "items": [{"sku": "WDG-001", "quantity": 1}]}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 422

    def test_get_all_restocking_orders_newest_first(self, client):
        """Test that submitted orders are listed newest first."""
        first = client.post(
            "/api/restocking/orders",
            json={"budget": 5000, "items": [{"sku": "WDG-001", "quantity": 1}]}
        ).json()
        second = client.post(
            "/api/restocking/orders",
            json={"budget": 5000, "items": [{"sku": "GSK-203", "quantity": 1}]}
        ).json()
        assert first["order_number"] != second["order_number"]

        response = client.get("/api/restocking/orders")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert [order["order_number"] for order in data] == [
            second["order_number"], first["order_number"]
        ]
