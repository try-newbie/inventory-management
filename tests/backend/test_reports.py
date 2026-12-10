"""
Tests for reports API endpoints (quarterly and monthly trends).
"""
import pytest


class TestQuarterlyReportsEndpoint:
    """Test suite for /api/reports/quarterly."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        first = data[0]
        for field in [
            "quarter",
            "total_orders",
            "total_revenue",
            "delivered_orders",
            "avg_order_value",
            "fulfillment_rate",
        ]:
            assert field in first

    def test_quarterly_reports_sorted(self, client):
        """Test that quarters are returned in ascending order."""
        data = client.get("/api/reports/quarterly").json()
        quarters = [q["quarter"] for q in data]
        assert quarters == sorted(quarters)

    def test_quarterly_reports_calculations(self, client):
        """Test average order value and fulfillment rate are consistent."""
        data = client.get("/api/reports/quarterly").json()

        for q in data:
            assert q["total_orders"] > 0
            assert abs(q["avg_order_value"] - q["total_revenue"] / q["total_orders"]) < 0.01
            expected_rate = q["delivered_orders"] / q["total_orders"] * 100
            assert abs(q["fulfillment_rate"] - expected_rate) < 0.1
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_quarterly_totals_match_orders(self, client):
        """Test that unfiltered quarterly totals match the raw orders."""
        orders = client.get("/api/orders").json()
        data = client.get("/api/reports/quarterly").json()

        assert sum(q["total_orders"] for q in data) == len(orders)
        assert abs(
            sum(q["total_revenue"] for q in data) - sum(o["total_value"] for o in orders)
        ) < 0.05

    def test_quarterly_revenue_has_no_float_noise(self, client):
        """Test that revenue is rounded to at most two decimals."""
        data = client.get("/api/reports/quarterly").json()
        for q in data:
            assert round(q["total_revenue"], 2) == q["total_revenue"]

    def test_quarterly_filter_by_warehouse(self, client):
        """Test the warehouse filter only counts orders from that warehouse."""
        orders = client.get("/api/orders?warehouse=Tokyo").json()
        data = client.get("/api/reports/quarterly?warehouse=Tokyo").json()

        assert sum(q["total_orders"] for q in data) == len(orders)

    def test_quarterly_filter_by_category_and_status(self, client):
        """Test combined category and status filters."""
        orders = client.get("/api/orders?category=Sensors&status=Delivered").json()
        data = client.get("/api/reports/quarterly?category=Sensors&status=Delivered").json()

        assert sum(q["total_orders"] for q in data) == len(orders)
        # Every counted order is delivered, so fulfillment is 100% for each quarter
        for q in data:
            assert q["fulfillment_rate"] == 100

    def test_quarterly_filter_by_quarter(self, client):
        """Test that a quarter filter returns only that quarter."""
        data = client.get("/api/reports/quarterly?month=Q2-2025").json()

        assert len(data) == 1
        assert data[0]["quarter"] == "Q2-2025"

    def test_quarterly_filter_by_month(self, client):
        """Test that a single month filter only yields that month's quarter."""
        data = client.get("/api/reports/quarterly?month=2025-02").json()

        assert len(data) == 1
        assert data[0]["quarter"] == "Q1-2025"

    def test_quarterly_all_filters_equal_no_filters(self, client):
        """Test that 'all' behaves like no filter."""
        unfiltered = client.get("/api/reports/quarterly").json()
        with_all = client.get(
            "/api/reports/quarterly?warehouse=all&category=all&status=all&month=all"
        ).json()

        assert unfiltered == with_all

    def test_quarterly_no_matching_orders(self, client):
        """Test that a filter matching nothing returns an empty list."""
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []


class TestMonthlyTrendsEndpoint:
    """Test suite for /api/reports/monthly-trends."""

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        first = data[0]
        for field in ["month", "order_count", "revenue", "delivered_count"]:
            assert field in first

    def test_monthly_trends_sorted_and_formatted(self, client):
        """Test months are YYYY-MM strings in ascending order."""
        data = client.get("/api/reports/monthly-trends").json()
        months = [m["month"] for m in data]

        assert months == sorted(months)
        for month in months:
            assert len(month) == 7
            assert month[4] == "-"

    def test_monthly_trends_types(self, client):
        """Test numeric fields are valid and delivered never exceeds total."""
        data = client.get("/api/reports/monthly-trends").json()

        for m in data:
            assert isinstance(m["order_count"], int)
            assert isinstance(m["revenue"], (int, float))
            assert m["order_count"] > 0
            assert m["revenue"] >= 0
            assert 0 <= m["delivered_count"] <= m["order_count"]
            assert round(m["revenue"], 2) == m["revenue"]

    def test_monthly_trends_totals_match_orders(self, client):
        """Test that unfiltered monthly totals match the raw orders."""
        orders = client.get("/api/orders").json()
        data = client.get("/api/reports/monthly-trends").json()

        assert sum(m["order_count"] for m in data) == len(orders)

    def test_monthly_trends_filter_by_month(self, client):
        """Test that a month filter returns only that month."""
        data = client.get("/api/reports/monthly-trends?month=2025-03").json()

        assert len(data) == 1
        assert data[0]["month"] == "2025-03"

    def test_monthly_trends_filter_by_quarter(self, client):
        """Test that a quarter filter returns only that quarter's months."""
        data = client.get("/api/reports/monthly-trends?month=Q3-2025").json()

        assert len(data) > 0
        assert all(m["month"] in ["2025-07", "2025-08", "2025-09"] for m in data)

    def test_monthly_trends_multiple_filters(self, client):
        """Test combined filters match the filtered orders endpoint."""
        query = "warehouse=London&category=Sensors&status=Delivered"
        orders = client.get(f"/api/orders?{query}").json()
        data = client.get(f"/api/reports/monthly-trends?{query}").json()

        assert sum(m["order_count"] for m in data) == len(orders)

    def test_monthly_trends_no_matching_orders(self, client):
        """Test that a filter matching nothing returns an empty list."""
        response = client.get("/api/reports/monthly-trends?category=Nothing")
        assert response.status_code == 200
        assert response.json() == []
