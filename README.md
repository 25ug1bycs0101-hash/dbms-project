# Automated Inventory Reorder System (DBMS Project)

A supermarket inventory management and automated purchase-order system built with **Python 3.11+**, **FastAPI**, **Jinja2**, and **SQLite** (using Python's built-in `sqlite3` module—no external database server or `.env` database configuration required).

---

## Quick Start

```bash
pip install -r requirements.txt
python init_db.py --seed
uvicorn app.main:app --reload
```

Open the web dashboard at `http://127.0.0.1:8000` (interactive API docs at `http://127.0.0.1:8000/docs`).

To delete `inventory.db` and rebuild everything from scratch with fresh sample data:

```bash
python init_db.py --fresh --seed
```

---

## Project Structure

```text
.
├── app/
│   ├── db.py                  # SQLite connection helper (PRAGMA foreign_keys = ON, sqlite3.Row)
│   ├── main.py                # FastAPI entry point & static file mount
│   ├── schemas.py             # Pydantic request models
│   ├── routers/
│   │   ├── api.py             # JSON REST API endpoints (/sales, /api/*)
│   │   └── pages.py           # Jinja2 UI routes (/, /products, /suppliers, /purchase-orders, /reports)
│   └── services/
│       └── inventory.py       # Atomic 5-step sale + reorder logic & reporting queries
├── frontend/
│   ├── static/style.css       # Clean dashboard stylesheet
│   └── templates/             # Jinja2 HTML pages (base, dashboard, products, suppliers, purchase_orders, reports)
├── sql/
│   ├── schema.sql             # 9 relational tables with FOREIGN KEY and CHECK constraints
│   ├── triggers.sql           # Audit logging triggers + negative-stock guard trigger
│   ├── views.sql              # 4 reporting views (low stock, movers, suppliers, monthly summary)
│   ├── seed.sql               # Sample supermarket categories, products, suppliers, stock, and sales history
│   └── queries.sql            # Numbered SQL cheat sheet with 1-line explanations for DBMS viva
├── tests/
│   └── test_reorder.py        # 5 pytest integration tests using a temporary SQLite DB
├── init_db.py                 # Creates inventory.db from sql/ files (--seed, --fresh)
└── requirements.txt
```

---

## Database Design (SQLite)

### 9 Tables (`sql/schema.sql`)
1. `category` — product categories
2. `product` — SKU, name, `unit_price`, `reorder_level`, `reorder_quantity`
3. `supplier` — vendor contact details and `reliability_score`
4. `product_supplier` — supplier pricing (`unit_cost`) and delivery `lead_time_days` per product
5. `stock` — current `quantity_on_hand` (`CHECK (quantity_on_hand >= 0)`)
6. `stock_transaction` — `SALE`, `RESTOCK`, and `ADJUSTMENT` ledger
7. `purchase_order` — order header (`PENDING`, `SENT`, `RECEIVED`, `CANCELLED`), strategy, and simulated email log
8. `po_item` — line items belonging to each purchase order
9. `audit_log` — change history written automatically by SQLite triggers

### Triggers (`sql/triggers.sql`)
- `trg_stock_no_negative_insert` / `trg_stock_no_negative_update` — uses `RAISE(ABORT, 'Stock cannot go negative')`
- `trg_product_after_*`, `trg_stock_after_*`, `trg_po_after_*` — logs inserts, updates, and deletes into `audit_log` with `datetime('now')`

### Reporting Views (`sql/views.sql`)
- `v_low_stock` — active products at or below `reorder_level`
- `v_product_movement` — 30-day sales totals classifying `FAST`, `MODERATE`, and `SLOW` movers
- `v_supplier_performance` — total orders, received/open/cancelled counts, and spend per supplier
- `v_monthly_summary` — monthly sales volume, estimated revenue, and restock units

---

## 5-Step Automated Reorder Flow

1. **Receive sale**: `POST /sales` accepts `{ "product_id": 1, "qty": 6, "strategy": "CHEAPEST" }`.
2. **Deduct stock safely**: Runs `UPDATE stock SET quantity_on_hand = quantity_on_hand - ? WHERE product_id = ? AND quantity_on_hand >= ?` inside a single SQLite transaction; rejects oversells if `rowcount == 0` and rolls back on any error.
3. **Check threshold**: Tests whether `quantity_on_hand <= reorder_level`.
4. **Duplicate guard**: Skips PO creation if an open PO (`PENDING` or `SENT`) already exists for that product.
5. **Create PO & simulated email**: Picks the supplier using `CHEAPEST` (default), `FASTEST`, or `MOST_RELIABLE`, computes order quantity in Python (`app/services/inventory.py`), inserts `purchase_order` (`PENDING`) + `po_item`, and logs a simulated email.

### Order Quantity Formula
```python
order_qty = math.ceil(avg_daily_30d * lead_time_days) + math.ceil(avg_daily_30d * 7) - quantity_on_hand
```
- Falls back to `product.reorder_quantity` when there is no 30-day sales history.
- Clamped to a minimum of `1`.

---

## Running Tests

```bash
python -m pytest tests/ -v
```

All 5 tests run against an isolated temporary SQLite database and cover:
1. One PO created when a sale crosses `reorder_level`
2. No duplicate PO while an open PO exists
3. Receiving a PO updates status to `RECEIVED` and restores stock
4. Triggers populate `audit_log` and block negative stock
5. Overselling returns HTTP `400` and leaves stock unchanged
