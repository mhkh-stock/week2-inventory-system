"""Command-line interface for the Modular Inventory & Order Management System.

Run interactively:   python -m src.main
Run the demo:        python -m src.main --demo
Custom data file:    python -m src.main --data path/to/file.json
"""

import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.exceptions import InventoryError
from src.models.order import OrderStatus
from src.services.inventory_service import Inventory
from src.storage.json_store import JsonStore

try:
    from tabulate import tabulate
except ImportError:  # graceful fallback if tabulate is not installed
    def tabulate(rows, headers=(), tablefmt=None):
        lines = [" | ".join(str(h) for h in headers)]
        lines += [" | ".join(str(cell) for cell in row) for row in rows]
        return "\n".join(lines)

DEFAULT_DATA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "inventory.json",
)


# --------------------------------------------------------------------------
# Display helpers
# --------------------------------------------------------------------------
def show_products(products, title="Products"):
    print(f"\n{title}")
    if not products:
        print("  (none)")
        return
    rows = [
        [p.sku, p.name, p.category, f"{p.price:,.2f}", p.stock,
         f"{p.stock_value:,.2f}"]
        for p in products
    ]
    print(tabulate(
        rows,
        headers=["SKU", "Name", "Category", "Price", "Stock", "Value"],
        tablefmt="grid",
    ))


def show_orders(orders, title="Orders"):
    print(f"\n{title}")
    if not orders:
        print("  (none)")
        return
    rows = []
    for order in orders:
        items = ", ".join(f"{i.sku} x{i.quantity}" for i in order.items)
        rows.append([
            order.order_id, order.customer_name, items,
            f"{order.total:,.2f}", order.status.value, order.created_at,
        ])
    print(tabulate(
        rows,
        headers=["ID", "Customer", "Items", "Total", "Status", "Placed at"],
        tablefmt="grid",
    ))


def show_summary(summary):
    print("\nSales Summary")
    rows = [
        ["Products in catalogue", summary["total_products"]],
        ["Inventory value", f"{summary['inventory_value']:,.2f}"],
        ["Total orders", summary["total_orders"]],
        ["Completed / Placed / Cancelled",
         f"{summary['completed_orders']} / {summary['placed_orders']} / "
         f"{summary['cancelled_orders']}"],
        ["Total revenue (completed)", f"{summary['total_revenue']:,.2f}"],
        ["Pending revenue (placed)", f"{summary['pending_revenue']:,.2f}"],
        ["Units sold", summary["units_sold"]],
    ]
    if summary["best_seller"]:
        best = summary["best_seller"]
        rows.append(["Best seller",
                     f"{best['sku']} ({best['units_sold']} units)"])
    print(tabulate(rows, headers=["Metric", "Value"], tablefmt="grid"))


# --------------------------------------------------------------------------
# Input helpers (validation errors become friendly messages, no tracebacks)
# --------------------------------------------------------------------------
def ask(prompt):
    return input(prompt).strip()


def ask_int(prompt):
    raw = ask(prompt)
    try:
        return int(raw)
    except ValueError:
        raise InventoryError(f"'{raw}' is not a whole number.")


def ask_float(prompt):
    raw = ask(prompt)
    try:
        return float(raw)
    except ValueError:
        raise InventoryError(f"'{raw}' is not a valid number.")


# --------------------------------------------------------------------------
# Interactive menu
# --------------------------------------------------------------------------
MENU = """
=== Modular Inventory & Order Management System ===
 1. Add product            7. Place order
 2. Update product         8. Complete order
 3. Remove product         9. Cancel order
 4. Search products       10. Order history
 5. List products         11. Low-stock report
 6. Adjust stock          12. Sales summary
 0. Exit
"""


def run_cli(inventory):
    while True:
        print(MENU)
        choice = ask("Choose an option: ")
        try:
            if choice == "0":
                print("Goodbye.")
                return
            elif choice == "1":
                product = inventory.add_product(
                    sku=ask("SKU: "), name=ask("Name: "),
                    category=ask("Category: "), price=ask_float("Price: "),
                    stock=ask_int("Opening stock: "),
                )
                print(f"Added {product.sku} - {product.name}.")
            elif choice == "2":
                sku = ask("SKU to update: ")
                print("Leave a field blank to keep its current value.")
                name = ask("New name: ") or None
                category = ask("New category: ") or None
                price_raw = ask("New price: ")
                stock_raw = ask("New stock: ")
                product = inventory.update_product(
                    sku, name=name, category=category,
                    price=float(price_raw) if price_raw else None,
                    stock=int(stock_raw) if stock_raw else None,
                )
                print(f"Updated {product.sku} - {product.name}.")
            elif choice == "3":
                product = inventory.remove_product(ask("SKU to remove: "))
                print(f"Removed {product.sku} - {product.name}.")
            elif choice == "4":
                show_products(
                    inventory.search_products(ask("Search text: ")),
                    "Search results",
                )
            elif choice == "5":
                show_products(inventory.list_products())
            elif choice == "6":
                product = inventory.adjust_stock(
                    ask("SKU: "),
                    ask_int("Adjustment (+add / -remove): "),
                )
                print(f"{product.sku} stock is now {product.stock}.")
            elif choice == "7":
                customer = ask("Customer name: ")
                print("Enter order lines as SKU quantity; blank SKU to finish.")
                lines = []
                while True:
                    sku = ask("  SKU: ")
                    if not sku:
                        break
                    lines.append((sku, ask_int("  Quantity: ")))
                order = inventory.place_order(customer, lines)
                print(f"Order #{order.order_id} placed. "
                      f"Total: {order.total:,.2f}")
            elif choice == "8":
                order = inventory.complete_order(ask_int("Order ID: "))
                print(f"Order #{order.order_id} completed.")
            elif choice == "9":
                order = inventory.cancel_order(ask_int("Order ID: "))
                print(f"Order #{order.order_id} cancelled; stock restored.")
            elif choice == "10":
                show_orders(inventory.list_orders(), "Order history")
            elif choice == "11":
                threshold = ask_int("Low-stock threshold (e.g. 5): ")
                show_products(
                    inventory.low_stock_report(threshold),
                    f"Low stock (<= {threshold})",
                )
            elif choice == "12":
                show_summary(inventory.sales_summary())
            else:
                print("Invalid option. Please choose 0-12.")
        except InventoryError as exc:
            print(f"Error: {exc}")
        except ValueError:
            print("Error: please enter numbers where numbers are expected.")


# --------------------------------------------------------------------------
# Repeatable demonstration (for the Team Lead presentation)
# --------------------------------------------------------------------------
def run_demo():
    print("=== DEMO: Modular Inventory & Order Management System ===")
    with tempfile.TemporaryDirectory() as folder:
        store = JsonStore(os.path.join(folder, "demo_inventory.json"))
        inventory = Inventory(store=store)

        print("\n1) Adding products...")
        inventory.add_product("KB-001", "Mechanical Keyboard", "Electronics", 4500, 20)
        inventory.add_product("MS-002", "Wireless Mouse", "Electronics", 1800, 8)
        inventory.add_product("NB-003", "A5 Notebook", "Stationery", 350, 50)
        inventory.add_product("PN-004", "Gel Pen (Pack of 10)", "Stationery", 499, 4)
        show_products(inventory.list_products(), "Catalogue")

        print("\n2) Duplicate SKU is rejected:")
        try:
            inventory.add_product("KB-001", "Copy", "Electronics", 100, 1)
        except InventoryError as exc:
            print(f"   Error: {exc}")

        print("\n3) Placing an order (2 keyboards + 3 mice)...")
        order = inventory.place_order("Ali Raza", [("KB-001", 2), ("MS-002", 3)])
        print(f"   Order #{order.order_id} placed, total {order.total:,.2f}")

        print("\n4) Overselling is rejected and stock stays untouched:")
        try:
            inventory.place_order("Sara Khan", [("MS-002", 99)])
        except InventoryError as exc:
            print(f"   Error: {exc}")
        print(f"   MS-002 stock still {inventory.get_product('MS-002').stock}")

        print("\n5) Completing order #1, then placing + cancelling order #2...")
        inventory.complete_order(order.order_id)
        order2 = inventory.place_order("Sara Khan", [("NB-003", 10)])
        print(f"   NB-003 stock after order: "
              f"{inventory.get_product('NB-003').stock}")
        inventory.cancel_order(order2.order_id)
        print(f"   NB-003 stock after cancel (restored): "
              f"{inventory.get_product('NB-003').stock}")

        show_orders(inventory.list_orders(), "Order history")
        show_products(inventory.low_stock_report(5), "Low-stock report (<= 5)")
        show_summary(inventory.sales_summary())

        print("\n6) Persistence: reloading from the JSON file...")
        reloaded = Inventory(store=JsonStore(store.path))
        print(f"   Reloaded {len(reloaded.list_products())} products and "
              f"{len(reloaded.list_orders())} orders from disk.")
        print("\nDemo finished successfully.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Modular Inventory & Order Management System"
    )
    parser.add_argument("--demo", action="store_true",
                        help="run the repeatable demonstration and exit")
    parser.add_argument("--data", default=DEFAULT_DATA,
                        help="path to the JSON data file")
    args = parser.parse_args(argv)

    if args.demo:
        run_demo()
        return 0

    store = JsonStore(args.data)
    inventory = Inventory(store=store)
    if store.recovered_from_corruption:
        print("Warning: the data file was corrupt; it was backed up as "
              f"{args.data}.corrupt and a fresh inventory was started.")
    print(f"Data file: {args.data}")
    try:
        run_cli(inventory)
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
