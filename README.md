# Automated Inventory Reorder System

A warehouse/store system that watches stock levels and automatically raises purchase orders to the right supplier, in the right quantity, when an item runs low.

**Stack:** Python 3.11+ · FastAPI · SQLite (`sqlite3`) · Jinja2

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Create inventory.db (schema, triggers, views) and load seed data
python init_db.py --seed

# 3. Run the app
uvicorn app.main:app --reload
```

No external database server or `.env` database settings are required—everything runs on the local `inventory.db` SQLite file.

Open **http://localhost:8000** → Dashboard (UI)  
Open **http://localhost:8000/docs** → Auto-generated API docs

### Resetting the database

```bash
python init_db.py --fresh --seed
```

`--fresh` deletes `inventory.db` before rebuilding it from `sql/`.

---

## Project Structure

```text
.
├── sql/
│   ├── schema.sql       ← 9 SQLite tables, FOREIGN KEYs, and CHECK constraints
│   ├── triggers.sql     ← audit triggers + negative-stock guard (RAISE ABORT)
│   ├── views.sql        ← 4 simple SQL reporting views
│   ├── seed.sql         ← sample categories, products, suppliers, stock, and sales
│   └── queries.sql      ← numbered viva cheat sheet with 1-line explanations
├── app/
│   ├── main.py          ← FastAPI app, API routers, and Jinja2 UI pages
│   ├── db.py            ← sqlite3 connection helper (PRAGMA foreign_keys = ON, Row)
│   ├── services/
│   │   └── inventory.py ← business logic (record_sale, check_and_reorder, receive_po)
│   └── routes/
│       ├── products.py  ← GET/POST /products, GET /stock
│       ├── sales.py     ← POST /sales
│       ├── orders.py    ← GET/PATCH /purchase-orders
│       └── reports.py   ← GET /reports/*, /audit-log
├── frontend/
│   ├── templates/       ← Jinja2 UI pages served by FastAPI
│   └── static/
│       └── style.css    ← UI stylesheet served at /static/style.css
├── tests/
│   └── test_reorder.py  ← 5 pytest cases using a temporary SQLite file
├── init_db.py           ← create and initialise inventory.db
├── requirements.txt
└── README.md
```

---

## Database Tables

| Table | Purpose |
|---|---|
| `category` | Product categories (Beverages, Snacks, …) |
| `product` | Catalogue: SKU, price (`REAL`), reorder thresholds |
| `supplier` | Vendor details, lead time, reliability score |
| `product_supplier` | Many-to-many: which supplier sells which product at what cost |
| `stock` | Current on-hand quantity per product (one row, updated in place) |
| `stock_transaction` | Ledger: SALE, RETURN, DELIVERY, ADJUSTMENT |
| `purchase_order` | PO header: supplier, status, dates |
| `po_item` | PO line items: product, qty, unit cost |
| `audit_log` | Trigger-driven change history for `product`, `stock`, `purchase_order` |

`app/db.py` executes `PRAGMA foreign_keys = ON` on every SQLite connection.

---

## 5-Step Reorder Flow

```text
1. POST /sales  {product_id, qty}
        │
        ▼
2. stock.quantity_on_hand -= qty  (atomic WHERE quantity_on_hand >= qty)
   (rejected if qty > on_hand; rolled back on any error)
        │
        ▼
3. Check: quantity_on_hand <= product.reorder_level ?
        │  No → done
        │  Yes ↓
4. Duplicate guard: open PO (PENDING/SENT) already exists?
        │  Yes → skip (no double-order)
        │  No  ↓
5. Select supplier  (CHEAPEST | FASTEST | MOST_RELIABLE)
   Calculate qty in Python (math.ceil):
     ceil(avg_daily_30d * lead_time_days) + ceil(avg_daily_30d * 7) - quantity_on_hand
   Create purchase_order + po_item  (status = PENDING)
   Log simulated email to supplier
```

---

## ER Diagram

```mermaid
erDiagram
    category {
        int category_id PK
        text name
    }
    product {
        int product_id PK
        text sku
        text name
        int category_id FK
        real unit_price
        int reorder_level
        int reorder_quantity
        int is_active
    }
    supplier {
        int supplier_id PK
        text name
        text contact_email
        text contact_phone
        int lead_time_days
        real reliability_score
    }
    product_supplier {
        int product_id FK
        int supplier_id FK
        real unit_cost
        int is_preferred
    }
    stock {
        int product_id PK_FK
        int quantity_on_hand
        text last_updated
    }
    stock_transaction {
        int txn_id PK
        int product_id FK
        text txn_type
        int quantity
        int reference_id
        text created_at
    }
    purchase_order {
        int po_id PK
        int supplier_id FK
        text status
        text created_at
        text expected_date
        text received_at
        int is_auto_generated
    }
    po_item {
        int po_item_id PK
        int po_id FK
        int product_id FK
        int quantity
        real unit_cost
    }
    audit_log {
        int log_id PK
        text table_name
        int record_id
        text action
        text old_value
        text new_value
        text changed_at
    }

    category        ||--o{ product         : "has"
    product         ||--o{ product_supplier : "sold via"
    supplier        ||--o{ product_supplier : "supplies"
    product         ||--||  stock           : "tracked in"
    product         ||--o{ stock_transaction: "logged in"
    supplier        ||--o{ purchase_order   : "fulfils"
    purchase_order  ||--o{ po_item          : "contains"
    product         ||--o{ po_item          : "ordered in"
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/products` | List all active products with stock |
| POST | `/products` | Create a new product |
| GET | `/stock` | Stock levels for all products |
| POST | `/sales` | Record a sale → triggers reorder flow |
| GET | `/purchase-orders` | List all POs (filter by `?status=PENDING`) |
| GET | `/purchase-orders/{id}` | Single PO with line items |
| PATCH | `/purchase-orders/{id}/status` | Advance PO status |
| GET | `/reports/low-stock` | Products at/below reorder level |
| GET | `/reports/fast-slow` | Units sold last 30 days, ranked |
| GET | `/reports/supplier-performance` | PO stats per supplier |
| GET | `/reports/monthly-summary` | PO value/count per month |
| GET | `/audit-log` | Change history (filter by `?table_name=`) |

Full interactive docs at **http://localhost:8000/docs**.

---

## Supplier Selection Strategies

Pass `strategy` in the `POST /sales` body:

| Strategy | Rule |
|---|---|
| `CHEAPEST` (default) | Lowest `unit_cost` in `product_supplier` |
| `FASTEST` | Lowest `lead_time_days` in `supplier` |
| `MOST_RELIABLE` | Highest `reliability_score` in `supplier` |

---

## Smart Order Quantity

```python
order_qty = math.ceil(avg_daily_30d * lead_time_days) + math.ceil(avg_daily_30d * 7) - quantity_on_hand
# Fallback with no sales history: product.reorder_quantity. Minimum: 1 unit.
```

---

## Running Tests

```bash
python -m pytest tests/ -v
```

Expected output:
```text
tests/test_reorder.py::test_a_sale_creates_exactly_one_po      PASSED
tests/test_reorder.py::test_b_no_duplicate_po_on_second_sale   PASSED
tests/test_reorder.py::test_c_receiving_po_restores_stock      PASSED
tests/test_reorder.py::test_d_audit_log_populated              PASSED
tests/test_reorder.py::test_e_sale_exceeding_stock_is_rejected PASSED
```
