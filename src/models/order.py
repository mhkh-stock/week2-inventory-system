"""Order and OrderItem models with a guarded status flow."""

from datetime import datetime
from enum import Enum

from src.exceptions import InvalidOrderError, ValidationError


class OrderStatus(Enum):
    PLACED = "PLACED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class OrderItem:
    """One line of an order.

    The product name and unit price are snapshotted at order time, so
    later price changes never rewrite past orders.
    """

    def __init__(self, sku, product_name, unit_price, quantity):
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise ValidationError("Order quantity must be a whole number.")
        if quantity <= 0:
            raise ValidationError("Order quantity must be greater than zero.")
        self._sku = sku
        self._product_name = product_name
        self._unit_price = round(float(unit_price), 2)
        self._quantity = quantity

    @property
    def sku(self):
        return self._sku

    @property
    def product_name(self):
        return self._product_name

    @property
    def unit_price(self):
        return self._unit_price

    @property
    def quantity(self):
        return self._quantity

    @property
    def line_total(self):
        return round(self._unit_price * self._quantity, 2)

    def to_dict(self):
        return {
            "sku": self._sku,
            "product_name": self._product_name,
            "unit_price": self._unit_price,
            "quantity": self._quantity,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            sku=data["sku"],
            product_name=data["product_name"],
            unit_price=data["unit_price"],
            quantity=data["quantity"],
        )

    def __repr__(self):
        return f"OrderItem(sku={self._sku!r}, quantity={self._quantity})"


class Order:
    """A customer order: PLACED -> COMPLETED or PLACED -> CANCELLED."""

    def __init__(self, order_id, customer_name, items,
                 status=OrderStatus.PLACED, created_at=None):
        if not isinstance(customer_name, str) or not customer_name.strip():
            raise ValidationError("Customer name must be non-empty text.")
        if not items:
            raise InvalidOrderError("An order must contain at least one item.")
        self._order_id = order_id
        self._customer_name = customer_name.strip()
        self._items = list(items)
        self._status = status
        self._created_at = created_at or datetime.now().isoformat(timespec="seconds")

    @property
    def order_id(self):
        return self._order_id

    @property
    def customer_name(self):
        return self._customer_name

    @property
    def items(self):
        return list(self._items)  # copy: callers cannot mutate the order

    @property
    def status(self):
        return self._status

    @property
    def created_at(self):
        return self._created_at

    @property
    def total(self):
        return round(sum(item.line_total for item in self._items), 2)

    @property
    def total_units(self):
        return sum(item.quantity for item in self._items)

    def complete(self):
        if self._status is not OrderStatus.PLACED:
            raise InvalidOrderError(
                f"Order #{self._order_id} is {self._status.value} "
                "and cannot be completed."
            )
        self._status = OrderStatus.COMPLETED

    def cancel(self):
        if self._status is not OrderStatus.PLACED:
            raise InvalidOrderError(
                f"Order #{self._order_id} is {self._status.value} "
                "and cannot be cancelled."
            )
        self._status = OrderStatus.CANCELLED

    def to_dict(self):
        return {
            "order_id": self._order_id,
            "customer_name": self._customer_name,
            "items": [item.to_dict() for item in self._items],
            "status": self._status.value,
            "created_at": self._created_at,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            order_id=data["order_id"],
            customer_name=data["customer_name"],
            items=[OrderItem.from_dict(item) for item in data["items"]],
            status=OrderStatus(data["status"]),
            created_at=data["created_at"],
        )

    def __repr__(self):
        return (
            f"Order(id={self._order_id}, customer={self._customer_name!r}, "
            f"status={self._status.value}, total={self.total})"
        )
