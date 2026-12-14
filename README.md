# Modular Inventory & Order Management System

**IT Simplera — Python Development Internship, Week 2 (Task 2 of 8)**
**Author: Muhammad Hashir** · Team Lead: Zafar Ullah

An object-oriented Python application that manages a product catalogue and
customer orders with strict stock control, custom exception handling, and
automatic JSON file persistence — built in a clean modular architecture
(models / services / storage / CLI).

## Problem

Small shops that track stock in notebooks or spreadsheets regularly
oversell items they no longer have, lose order history, and discover
low stock only when a customer asks. This system prevents overselling,
keeps a complete order record, and reports low stock and sales at a
glance.

## Features

- **Product management** — add, update, remove, search, and list products
  with unique-SKU enforcement and validated price/stock values
- **Stock control** — manual stock adjustments that can never push stock
  below zero, plus a low-stock report with a configurable threshold
- **Order management** — place orders with full stock validation
  (insufficient stock is rejected before anything changes), complete or
  cancel orders through a guarded status flow
  (`PLACED -> COMPLETED` / `PLACED -> CANCELLED`), and cancelling an
  order automatically returns its units to stock
- **Atomic orders** — every order line is validated before any stock is
  deducted, so a rejected order never leaves inventory half-updated;
  duplicate SKUs in one order are combined automatically
- **Price snapshots** — each order line stores the product name and unit
  price at order time, so later price changes never rewrite past orders
- **Custom exceptions** — `DuplicateSKUError`, `ProductNotFoundError`,
  `InsufficientStockError`, `InvalidOrderError`, `ValidationError`, and
  more, all under one `InventoryError` base class; the CLI shows clean
  error messages, never raw tracebacks
- **JSON file persistence** — state is saved automatically after every
  change with atomic writes (temp file + rename); a missing file starts
  empty and a corrupt file is backed up and recovered from gracefully
- **Sales summary** — inventory value, order counts by status, completed
  vs. pending revenue, units sold, and best-selling product
- **Formatted CLI** — interactive menu with `tabulate` grid tables, plus a
  one-command `--demo` mode for presentations

## Tech Stack

Python 3.11+ · JSON file storage (standard library) · tabulate · pytest ·
Git & GitHub

## OOP Design

| Class | Responsibility |
|---|---|
| `Product` | One stocked item; encapsulated, validated state (SKU, name, category, price, stock) |
| `OrderItem` | One order line with name/price snapshot and line total |
| `Order` | Customer order with guarded status transitions |
| `Inventory` | Business rules: catalogue, orders, stock validation, reporting |
| `JsonStore` | Atomic JSON load/save with corruption recovery |
| `InventoryError` (+ subclasses) | Typed domain errors for every failure mode |

## Project Structure

```
week2-inventory-system/
├── src/
│   ├── exceptions.py            # custom exception hierarchy
│   ├── models/
│   │   ├── product.py           # Product model
│   │   └── order.py             # Order, OrderItem, OrderStatus
│   ├── services/
│   │   └── inventory_service.py # Inventory business logic
│   ├── storage/
│   │   └── json_store.py        # atomic JSON persistence
│   └── main.py                  # CLI menu + --demo mode
├── tests/
│   └── test_inventory_system.py # pytest suite
├── screenshots/                 # submission screenshots
├── data/                        # inventory.json (created at runtime)
├── requirements.txt
└── README.md
```

## How to Run

```bash
pip install -r requirements.txt
python -m src.main            # interactive menu
python -m src.main --demo     # repeatable demonstration
python -m src.main --data path/to/file.json   # custom data file
```

Data is stored in `data/inventory.json` by default and reloads
automatically on the next run.

## Testing

```bash
pytest -v
```

The suite covers product CRUD, input validation, duplicate-SKU and
insufficient-stock rejection, atomic order placement, the full order
status flow (including illegal transitions), stock restoration on
cancellation, price snapshots, low-stock and sales reporting, and JSON
persistence round-trips including corrupt-file recovery.

## Design Decisions

- **Validate first, mutate second** — order placement checks every line
  before deducting any stock, so failures are side-effect free.
- **Encapsulation** — model attributes are private and change only
  through validated properties/methods; invalid state is impossible to
  construct.
- **Atomic saves** — JSON is written to a temporary file and renamed
  over the target, so a crash mid-save cannot corrupt the data file.
- **Revenue honesty** — the sales summary counts only completed orders
  as revenue; placed orders are shown separately as pending.

## Future Improvements

- SQLite storage backend (applied in the Week 3 clinic system)
- Customer records and per-customer order history
- CSV/Excel export of inventory and sales reports
