"""Pytest suite for the Modular Inventory & Order Management System."""

import json

import pytest

from src.exceptions import (
    DuplicateSKUError,
    InsufficientStockError,
    InvalidOrderError,
    OrderNotFoundError,
    ProductNotFoundError,
    ValidationError,
)
from src.models.order import OrderStatus
from src.services.inventory_service import Inventory
from src.storage.json_store import JsonStore


@pytest.fixture()
def inventory():
    inv = Inventory()
    inv.add_product("KB-001", "Mechanical Keyboard", "Electronics", 4500, 20)
    inv.add_product("MS-002", "Wireless Mouse", "Electronics", 1800, 8)
    inv.add_product("NB-003", "A5 Notebook", "Stationery", 350, 50)
    return inv


# -- product CRUD -----------------------------------------------------------
def test_add_and_get_product(inventory):
    product = inventory.get_product("kb-001")  # SKU lookup is case-insensitive
    assert product.name == "Mechanical Keyboard"
    assert product.stock == 20
    assert product.stock_value == 90000


def test_duplicate_sku_rejected(inventory):
    with pytest.raises(DuplicateSKUError):
        inventory.add_product("KB-001", "Copy", "Electronics", 100, 1)


@pytest.mark.parametrize("kwargs", [
    {"sku": "", "name": "X", "category": "C", "price": 10, "stock": 1},
    {"sku": "X-1", "name": "", "category": "C", "price": 10, "stock": 1},
    {"sku": "X-1", "name": "X", "category": "C", "price": 0, "stock": 1},
    {"sku": "X-1", "name": "X", "category": "C", "price": -5, "stock": 1},
    {"sku": "X-1", "name": "X", "category": "C", "price": 10, "stock": -1},
    {"sku": "X-1", "name": "X", "category": "C", "price": 10, "stock": 1.5},
])
def test_invalid_product_input_rejected(inventory, kwargs):
    with pytest.raises(ValidationError):
        inventory.add_product(**kwargs)


def test_update_product(inventory):
    product = inventory.update_product("MS-002", price=1650, stock=12)
    assert product.price == 1650
    assert product.stock == 12
    assert product.name == "Wireless Mouse"  # untouched fields stay


def test_update_missing_product(inventory):
    with pytest.raises(ProductNotFoundError):
        inventory.update_product("ZZ-999", price=10)


def test_remove_product(inventory):
    inventory.remove_product("NB-003")
    with pytest.raises(ProductNotFoundError):
        inventory.get_product("NB-003")


def test_search_products(inventory):
    assert [p.sku for p in inventory.search_products("mouse")] == ["MS-002"]
    assert len(inventory.search_products("electronics")) == 2
    assert inventory.search_products("nonexistent") == []


def test_adjust_stock(inventory):
    assert inventory.adjust_stock("MS-002", 5).stock == 13
    assert inventory.adjust_stock("MS-002", -3).stock == 10


def test_adjust_stock_below_zero_rejected(inventory):
    with pytest.raises(InsufficientStockError):
        inventory.adjust_stock("MS-002", -99)
    assert inventory.get_product("MS-002").stock == 8  # unchanged


# -- orders -----------------------------------------------------------------
def test_place_order_deducts_stock_and_totals(inventory):
    order = inventory.place_order("Ali", [("KB-001", 2), ("NB-003", 4)])
    assert order.status is OrderStatus.PLACED
    assert order.total == 2 * 4500 + 4 * 350
    assert inventory.get_product("KB-001").stock == 18
    assert inventory.get_product("NB-003").stock == 46


def test_insufficient_stock_order_is_atomic(inventory):
    with pytest.raises(InsufficientStockError):
        inventory.place_order("Ali", [("KB-001", 1), ("MS-002", 99)])
    # No partial deduction: the valid line was not applied either.
    assert inventory.get_product("KB-001").stock == 20
    assert inventory.get_product("MS-002").stock == 8
    assert inventory.list_orders() == []


def test_order_unknown_sku(inventory):
    with pytest.raises(ProductNotFoundError):
        inventory.place_order("Ali", [("ZZ-999", 1)])


@pytest.mark.parametrize("quantity", [0, -2, 1.5, "two"])
def test_order_invalid_quantity(inventory, quantity):
    with pytest.raises(ValidationError):
        inventory.place_order("Ali", [("KB-001", quantity)])


def test_order_empty_items_rejected(inventory):
    with pytest.raises(InvalidOrderError):
        inventory.place_order("Ali", [])


def test_duplicate_sku_lines_combined(inventory):
    order = inventory.place_order("Ali", [("MS-002", 3), ("MS-002", 2)])
    assert len(order.items) == 1
    assert order.items[0].quantity == 5
    assert inventory.get_product("MS-002").stock == 3


def test_cancel_order_restores_stock(inventory):
    order = inventory.place_order("Ali", [("KB-001", 5)])
    assert inventory.get_product("KB-001").stock == 15
    inventory.cancel_order(order.order_id)
    assert inventory.get_product("KB-001").stock == 20
    assert inventory.get_order(order.order_id).status is OrderStatus.CANCELLED


def test_complete_order_flow(inventory):
    order = inventory.place_order("Ali", [("KB-001", 1)])
    inventory.complete_order(order.order_id)
    assert inventory.get_order(order.order_id).status is OrderStatus.COMPLETED


def test_illegal_status_transitions(inventory):
    order = inventory.place_order("Ali", [("KB-001", 1)])
    inventory.complete_order(order.order_id)
    with pytest.raises(InvalidOrderError):
        inventory.cancel_order(order.order_id)      # completed -> cancel
    with pytest.raises(InvalidOrderError):
        inventory.complete_order(order.order_id)    # completed -> complete

    order2 = inventory.place_order("Sara", [("KB-001", 1)])
    inventory.cancel_order(order2.order_id)
    with pytest.raises(InvalidOrderError):
        inventory.complete_order(order2.order_id)   # cancelled -> complete


def test_unknown_order_id(inventory):
    with pytest.raises(OrderNotFoundError):
        inventory.complete_order(999)


def test_order_price_snapshot(inventory):
    order = inventory.place_order("Ali", [("KB-001", 1)])
    inventory.update_product("KB-001", price=9999)
    assert order.total == 4500  # past order keeps its original price


# -- reporting --------------------------------------------------------------
def test_low_stock_report(inventory):
    inventory.adjust_stock("MS-002", -5)  # 8 -> 3
    assert [p.sku for p in inventory.low_stock_report(5)] == ["MS-002"]
    assert inventory.low_stock_report(2) == []


def test_sales_summary(inventory):
    done = inventory.place_order("Ali", [("KB-001", 2), ("MS-002", 1)])
    inventory.complete_order(done.order_id)
    inventory.place_order("Sara", [("NB-003", 10)])          # stays PLACED
    cancelled = inventory.place_order("Omar", [("KB-001", 1)])
    inventory.cancel_order(cancelled.order_id)

    summary = inventory.sales_summary()
    assert summary["total_orders"] == 3
    assert summary["completed_orders"] == 1
    assert summary["placed_orders"] == 1
    assert summary["cancelled_orders"] == 1
    assert summary["total_revenue"] == 2 * 4500 + 1800
    assert summary["pending_revenue"] == 10 * 350
    assert summary["units_sold"] == 3
    assert summary["best_seller"] == {"sku": "KB-001", "units_sold": 2}


# -- persistence ------------------------------------------------------------
def test_persistence_round_trip(tmp_path):
    path = tmp_path / "inventory.json"
    inv = Inventory(store=JsonStore(path))
    inv.add_product("KB-001", "Keyboard", "Electronics", 4500, 20)
    order = inv.place_order("Ali", [("KB-001", 3)])
    inv.complete_order(order.order_id)

    reloaded = Inventory(store=JsonStore(path))
    assert reloaded.get_product("KB-001").stock == 17
    saved_order = reloaded.get_order(order.order_id)
    assert saved_order.status is OrderStatus.COMPLETED
    assert saved_order.total == 3 * 4500
    # Order IDs keep increasing after reload (no reuse).
    assert reloaded.place_order("Sara", [("KB-001", 1)]).order_id == 2


def test_missing_data_file_starts_empty(tmp_path):
    inv = Inventory(store=JsonStore(tmp_path / "does-not-exist.json"))
    assert inv.list_products() == []
    assert inv.list_orders() == []


def test_corrupt_data_file_recovers_gracefully(tmp_path):
    path = tmp_path / "inventory.json"
    path.write_text("{ this is not json", encoding="utf-8")
    store = JsonStore(path)
    inv = Inventory(store=store)
    assert store.recovered_from_corruption is True
    assert inv.list_products() == []
    # The corrupt file is preserved for inspection, not silently deleted.
    assert (tmp_path / "inventory.json.corrupt").exists()
    # And the system keeps working afterwards.
    inv.add_product("KB-001", "Keyboard", "Electronics", 4500, 5)
    assert json.loads(path.read_text(encoding="utf-8"))["products"]
