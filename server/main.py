from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import math
from datetime import datetime, timedelta
from threading import Lock
from typing import List, Optional
from pydantic import BaseModel, Field
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders, restocking_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# Supplier lead times in days for restocking orders, keyed by SKU prefix.
# Demand forecast items carry no category or supplier field, so the prefix
# (the part of the SKU before the dash) is the only stable grouping available.
LEAD_TIME_DAYS_BY_SKU_PREFIX = {
    'WDG': 10,
    'BRG': 14,
    'GSK': 7,
    'MTR': 28,
    'FLT': 5,
    'VLV': 21,
    'PSU': 12,
    'SNR': 18,
    'CTL': 25
}
DEFAULT_LEAD_TIME_DAYS = 14

# FastAPI runs sync handlers in a thread pool, so two POSTs can overlap.
# Numbering an order and appending it must happen as one step, otherwise both
# requests read the same list length and get the same id and order number.
restocking_orders_lock = Lock()

def get_lead_time_days(sku: str) -> int:
    """Return the delivery lead time in days for a SKU"""
    prefix = sku.split('-')[0].upper()
    return LEAD_TIME_DAYS_BY_SKU_PREFIX.get(prefix, DEFAULT_LEAD_TIME_DAYS)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    unit_cost: Optional[float] = None

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

class RestockingOrderItemRequest(BaseModel):
    sku: str
    quantity: int = Field(gt=0)

class CreateRestockingOrderRequest(BaseModel):
    budget: float = Field(gt=0)
    items: List[RestockingOrderItemRequest] = Field(min_length=1)

class RestockingOrderItem(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int

class RestockingOrder(BaseModel):
    id: str
    order_number: str
    items: List[RestockingOrderItem]
    total_cost: float
    budget: float
    status: str
    order_date: str
    lead_time_days: int
    expected_delivery: str

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/restocking/orders", response_model=List[RestockingOrder])
def get_restocking_orders():
    """Get submitted restocking orders, newest first"""
    return list(reversed(restocking_orders))

@app.post("/api/restocking/orders", response_model=RestockingOrder, status_code=201)
def create_restocking_order(request: CreateRestockingOrderRequest):
    """Submit a restocking order for demand forecast items"""
    # Infinity passes the gt=0 check but cannot be serialised to JSON, so a
    # stored order with an infinite budget would make every later read of the
    # order list fail. It is rejected here and not with a Pydantic constraint
    # because FastAPI's 422 response echoes the offending input, which itself
    # fails to serialise and turns the rejection into a 500.
    if not math.isfinite(request.budget):
        raise HTTPException(status_code=400, detail="Budget must be a finite number")

    forecasts_by_sku = {forecast["item_sku"]: forecast for forecast in demand_forecasts}

    # A SKU listed twice would be priced as two lines and make the per-item
    # lead time ambiguous, so reject it instead of silently merging.
    requested_skus = [item.sku for item in request.items]
    if len(set(requested_skus)) != len(requested_skus):
        raise HTTPException(status_code=400, detail="Each SKU may only appear once in an order")

    order_items = []
    for item in request.items:
        forecast = forecasts_by_sku.get(item.sku)
        if not forecast:
            raise HTTPException(status_code=404, detail=f"Item {item.sku} not found in demand forecasts")
        if forecast.get("unit_cost") is None:
            raise HTTPException(status_code=400, detail=f"Item {item.sku} has no unit cost and cannot be ordered")

        # The request carries only SKU and quantity. Name and price are taken
        # from server data so a client cannot submit its own prices. Quantity
        # is limited by the budget only, not by the forecast shortfall.
        # The price is rounded to cents before multiplying because the client
        # does the same; otherwise a cost with more than two decimals could
        # give a server total above a budget the client filled exactly.
        unit_cost = round(forecast["unit_cost"], 2)
        order_items.append({
            "sku": item.sku,
            "name": forecast["item_name"],
            "quantity": item.quantity,
            "unit_cost": unit_cost,
            "line_total": round(item.quantity * unit_cost, 2),
            "lead_time_days": get_lead_time_days(item.sku)
        })

    total_cost = round(sum(item["line_total"] for item in order_items), 2)
    # Half-cent tolerance so float rounding cannot reject an order that
    # exactly uses the budget.
    if total_cost > request.budget + 0.005:
        raise HTTPException(
            status_code=400,
            detail=f"Order total {total_cost:.2f} exceeds budget {request.budget:.2f}"
        )

    # Items ship separately, so the order is complete when the slowest
    # item arrives: the order lead time is the longest item lead time.
    lead_time_days = max(item["lead_time_days"] for item in order_items)
    order_date = datetime.now().replace(microsecond=0)

    with restocking_orders_lock:
        sequence = len(restocking_orders) + 1
        order = {
            "id": f"rst-{sequence}",
            "order_number": f"RST-{sequence:04d}",
            "items": order_items,
            "total_cost": total_cost,
            "budget": request.budget,
            "status": "Submitted",
            "order_date": order_date.isoformat(),
            "lead_time_days": lead_time_days,
            "expected_delivery": (order_date + timedelta(days=lead_time_days)).isoformat()
        }
        restocking_orders.append(order)
    return order

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

# Reverse lookup (YYYY-MM -> quarter label) derived from QUARTER_MAP so the
# reports and the global period filter always agree on what a quarter is.
MONTH_TO_QUARTER = {m: q for q, months in QUARTER_MAP.items() for m in months}

class QuarterlyReport(BaseModel):
    quarter: str
    total_orders: int
    total_revenue: float
    delivered_orders: int
    avg_order_value: float
    fulfillment_rate: float

class MonthlyTrend(BaseModel):
    month: str
    order_count: int
    revenue: float
    delivered_count: int

def filter_report_orders(warehouse: Optional[str], category: Optional[str],
                         status: Optional[str], month: Optional[str]) -> list:
    """Apply the global filter bar (same semantics as /api/orders) to the orders used by reports"""
    filtered = apply_filters(orders, warehouse, category, status)
    return filter_by_month(filtered, month)

@app.get("/api/reports/quarterly", response_model=List[QuarterlyReport])
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports, honouring the global filters"""
    quarters = {}

    for order in filter_report_orders(warehouse, category, status, month):
        # Orders dated outside the configured quarters are skipped
        quarter = MONTH_TO_QUARTER.get((order.get('order_date') or '')[:7])
        if not quarter:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    result = []
    for data in quarters.values():
        # total_orders is always >= 1 here because a bucket is only created by an order
        data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
        data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        # Round after summing to strip floating point noise (e.g. 1993655.7400000002)
        data['total_revenue'] = round(data['total_revenue'], 2)
        result.append(data)

    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends", response_model=List[MonthlyTrend])
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends, honouring the global filters"""
    months = {}

    for order in filter_report_orders(warehouse, category, status, month):
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD -> YYYY-MM)
        month_key = order_date[:7]

        if month_key not in months:
            months[month_key] = {
                'month': month_key,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month_key]['order_count'] += 1
        months[month_key]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month_key]['delivered_count'] += 1

    result = list(months.values())
    for entry in result:
        # Strip floating point noise after summation
        entry['revenue'] = round(entry['revenue'], 2)
    result.sort(key=lambda x: x['month'])
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
