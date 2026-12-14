"""Custom exception hierarchy for the inventory system.

Every domain error inherits from InventoryError so the CLI can catch one
base class and show a clean message instead of a raw traceback.
"""


class InventoryError(Exception):
    """Base class for all inventory-domain errors."""


class ValidationError(InventoryError):
    """Raised when user input fails validation (bad price, quantity, ...)."""


class DuplicateSKUError(InventoryError):
    """Raised when adding a product whose SKU already exists."""


class ProductNotFoundError(InventoryError):
    """Raised when an operation references a SKU that does not exist."""


class InsufficientStockError(InventoryError):
    """Raised when an order or stock adjustment exceeds available stock."""


class InvalidOrderError(InventoryError):
    """Raised for invalid orders or illegal order-status transitions."""


class OrderNotFoundError(InventoryError):
    """Raised when an operation references an unknown order ID."""


class StorageError(InventoryError):
    """Raised when the JSON data file cannot be read or written."""
