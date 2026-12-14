"""Product model with encapsulated, validated state."""

from src.exceptions import InsufficientStockError, ValidationError


class Product:
    """A single stocked item, identified by a unique SKU.

    Attributes are private and only change through validated properties
    or methods, so a Product can never hold an invalid price or a
    negative stock level.
    """

    def __init__(self, sku, name, category, price, stock):
        self._sku = self._validate_text(sku, "SKU").upper()
        self._name = self._validate_text(name, "Product name")
        self._category = self._validate_text(category, "Category")
        self._price = self._validate_price(price)
        self._stock = self._validate_stock(stock)

    # -- validation helpers -------------------------------------------------
    @staticmethod
    def _validate_text(value, field):
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"{field} must be a non-empty text value.")
        return value.strip()

    @staticmethod
    def _validate_price(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError("Price must be a number.")
        if value <= 0:
            raise ValidationError("Price must be greater than zero.")
        return round(float(value), 2)

    @staticmethod
    def _validate_stock(value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Stock must be a whole number.")
        if value < 0:
            raise ValidationError("Stock cannot be negative.")
        return value

    # -- properties ---------------------------------------------------------
    @property
    def sku(self):
        return self._sku

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        self._name = self._validate_text(value, "Product name")

    @property
    def category(self):
        return self._category

    @category.setter
    def category(self, value):
        self._category = self._validate_text(value, "Category")

    @property
    def price(self):
        return self._price

    @price.setter
    def price(self, value):
        self._price = self._validate_price(value)

    @property
    def stock(self):
        return self._stock

    @stock.setter
    def stock(self, value):
        self._stock = self._validate_stock(value)

    @property
    def stock_value(self):
        """Total value of the units currently in stock."""
        return round(self._price * self._stock, 2)

    # -- behaviour ----------------------------------------------------------
    def adjust_stock(self, delta):
        """Increase (positive) or decrease (negative) the stock level."""
        if isinstance(delta, bool) or not isinstance(delta, int):
            raise ValidationError("Stock adjustment must be a whole number.")
        new_stock = self._stock + delta
        if new_stock < 0:
            raise InsufficientStockError(
                f"Cannot remove {-delta} unit(s) of {self._sku}: "
                f"only {self._stock} in stock."
            )
        self._stock = new_stock
        return self._stock

    def is_low_stock(self, threshold=5):
        return self._stock <= threshold

    # -- serialisation ------------------------------------------------------
    def to_dict(self):
        return {
            "sku": self._sku,
            "name": self._name,
            "category": self._category,
            "price": self._price,
            "stock": self._stock,
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            sku=data["sku"],
            name=data["name"],
            category=data["category"],
            price=data["price"],
            stock=data["stock"],
        )

    def __repr__(self):
        return (
            f"Product(sku={self._sku!r}, name={self._name!r}, "
            f"price={self._price}, stock={self._stock})"
        )
