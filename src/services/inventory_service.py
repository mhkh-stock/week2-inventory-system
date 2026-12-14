"""Inventory service: product catalogue + order management.

The Inventory class owns all business rules (unique SKU, stock
validation, order status flow, reporting) and persists every change
through the JSON store when one is attached.
"""

from collections import Counter

from src.exceptions import (
    DuplicateSKUError,
    InsufficientStockError,
    InvalidOrderError,
    OrderNotFoundError,
    ProductNotFoundError,
    ValidationError,
)
from src.models.order import Order, OrderItem, OrderStatus
from src.models.product import Product


class Inventory:
    """Modular inventory & order manager with optional JSON persistence."""

    def __init__(self, store=None):
        self._store = store
        self._products = {}   # sku -> Product
        self._orders = {}     # order_id -> Order
        self._next_order_id = 1
        if store is not None:
            self._load()

    # -- persistence --------------------------------------------------------
    def _load(self):
        state = self._store.load()
        self._products = {
            item["sku"]: Product.from_dict(item) for item in state["products"]
        }
        self._orders = {
            item["order_id"]: Order.from_dict(item) for item in state["orders"]
        }
        self._next_order_id = state["next_order_id"]

    def _persist(self):
        if self._store is None:
            return
        self._store.save({
            "products": [p.to_dict() for p in self._products.values()],
            "orders": [o.to_dict() for o in self._orders.values()],
            "next_order_id": self._next_order_id,
        })

    # -- product management ---------------------------------------------------
    def add_product(self, sku, name, category, price, stock):
        product = Product(sku, name, category, price, stock)  # validates input
        if product.sku in self._products:
            raise DuplicateSKUError(
                f"A product with SKU {product.sku} already exists."
            )
        self._products[product.sku] = product
        self._persist()
        return product

    def get_product(self, sku):
        key = str(sku).strip().upper()
        if key not in self._products:
            raise ProductNotFoundError(f"No product found with SKU {key}.")
        return self._products[key]

    def update_product(self, sku, name=None, category=None, price=None,
                       stock=None):
        product = self.get_product(sku)
        if name is not None:
            product.name = name
        if category is not None:
            product.category = category
        if price is not None:
            product.price = price
        if stock is not None:
            product.stock = stock
        self._persist()
        return product

    def remove_product(self, sku):
        product = self.get_product(sku)
        del self._products[product.sku]
        self._persist()
        return product

    def list_products(self):
        return [self._products[sku] for sku in sorted(self._products)]

    def search_products(self, query):
        """Case-insensitive search across SKU, name, and category."""
        needle = str(query).strip().lower()
        if not needle:
            raise ValidationError("Search text must not be empty.")
        return [
            product for product in self.list_products()
            if needle in product.sku.lower()
            or needle in product.name.lower()
            or needle in product.category.lower()
        ]

    def adjust_stock(self, sku, delta):
        product = self.get_product(sku)
        product.adjust_stock(delta)  # raises InsufficientStockError if < 0
        self._persist()
        return product

    def low_stock_report(self, threshold=5):
        if isinstance(threshold, bool) or not isinstance(threshold, int) \
                or threshold < 0:
            raise ValidationError("Low-stock threshold must be 0 or more.")
        return [p for p in self.list_products() if p.is_low_stock(threshold)]

    # -- order management -----------------------------------------------------
    def place_order(self, customer_name, items):
        """Place an order from [(sku, quantity), ...] lines.

        Every line is validated BEFORE any stock is deducted, so a
        rejected order never leaves the inventory half-updated.
        Duplicate SKUs in one order are combined first.
        """
        if not items:
            raise InvalidOrderError("An order must contain at least one item.")

        combined = Counter()
        for sku, quantity in items:
            if isinstance(quantity, bool) or not isinstance(quantity, int):
                raise ValidationError("Order quantity must be a whole number.")
            if quantity <= 0:
                raise ValidationError(
                    "Order quantity must be greater than zero."
                )
            combined[str(sku).strip().upper()] += quantity

        # Phase 1: validate everything, change nothing.
        validated = []
        for sku, quantity in combined.items():
            product = self.get_product(sku)  # ProductNotFoundError
            if quantity > product.stock:
                raise InsufficientStockError(
                    f"Only {product.stock} unit(s) of {sku} "
                    f"({product.name}) in stock; {quantity} requested."
                )
            validated.append((product, quantity))

        # Phase 2: deduct stock and record the order.
        order_items = []
        for product, quantity in validated:
            product.adjust_stock(-quantity)
            order_items.append(OrderItem(
                sku=product.sku,
                product_name=product.name,
                unit_price=product.price,
                quantity=quantity,
            ))
        order = Order(self._next_order_id, customer_name, order_items)
        self._orders[order.order_id] = order
        self._next_order_id += 1
        self._persist()
        return order

    def get_order(self, order_id):
        if order_id not in self._orders:
            raise OrderNotFoundError(f"No order found with ID {order_id}.")
        return self._orders[order_id]

    def complete_order(self, order_id):
        order = self.get_order(order_id)
        order.complete()  # InvalidOrderError on illegal transition
        self._persist()
        return order

    def cancel_order(self, order_id):
        """Cancel a placed order and return its units to stock."""
        order = self.get_order(order_id)
        order.cancel()  # raises before any stock is touched
        for item in order.items:
            product = self._products.get(item.sku)
            if product is not None:  # product may have been removed since
                product.adjust_stock(item.quantity)
        self._persist()
        return order

    def list_orders(self, status=None):
        orders = [self._orders[key] for key in sorted(self._orders)]
        if status is not None:
            orders = [o for o in orders if o.status is status]
        return orders

    # -- reporting ------------------------------------------------------------
    def sales_summary(self):
        """Aggregate sales figures across all orders.

        Revenue counts COMPLETED orders only; PLACED orders are reported
        separately as pending so the numbers are never overstated.
        """
        completed = self.list_orders(OrderStatus.COMPLETED)
        placed = self.list_orders(OrderStatus.PLACED)
        cancelled = self.list_orders(OrderStatus.CANCELLED)

        units_by_sku = Counter()
        for order in completed:
            for item in order.items:
                units_by_sku[item.sku] += item.quantity
        best_seller = None
        if units_by_sku:
            sku, units = units_by_sku.most_common(1)[0]
            best_seller = {"sku": sku, "units_sold": units}

        return {
            "total_products": len(self._products),
            "inventory_value": round(
                sum(p.stock_value for p in self._products.values()), 2
            ),
            "total_orders": len(self._orders),
            "completed_orders": len(completed),
            "placed_orders": len(placed),
            "cancelled_orders": len(cancelled),
            "total_revenue": round(sum(o.total for o in completed), 2),
            "pending_revenue": round(sum(o.total for o in placed), 2),
            "units_sold": sum(units_by_sku.values()),
            "best_seller": best_seller,
        }
