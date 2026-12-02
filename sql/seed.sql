-- =============================================================================
-- Automated Inventory Reorder System - Sample Seed Data
-- =============================================================================

-- 1. Categories
INSERT INTO category (category_id, name, description) VALUES
(1, 'Dairy & Eggs',          'Milk, eggs, cheese, and chilled dairy staples'),
(2, 'Beverages',             'Water, coffee, tea, and bottled drinks'),
(3, 'Bakery & Grains',       'Fresh breads, rice, flour, and dry grains'),
(4, 'Snacks & Confectionery','Chips, chocolate, and packaged snacks'),
(5, 'Fresh Produce',         'Seasonal fruits and fresh vegetables');

-- 2. Suppliers
INSERT INTO supplier (supplier_id, name, contact_email, phone, reliability_score) VALUES
(1, 'FreshFarm Distributors', 'orders@freshfarm.example.com', '555-0101', 0.96),
(2, 'Metro Wholesale Supply', 'purchasing@metrowholesale.example.com', '555-0102', 0.91),
(3, 'QuickRoute Logistics',   'dispatch@quickroute.example.com', '555-0103', 0.88),
(4, 'GreenValley Organics',   'supply@greenvalley.example.com', '555-0104', 0.98);

-- 3. Products
INSERT INTO product (product_id, sku, name, category_id, unit_price, reorder_level, reorder_quantity, is_active) VALUES
(1,  'MILK-1L',   'Whole Milk 1L',                 1, 2.50, 15, 40, 1),
(2,  'EGG-12PK',  'Free-Range Eggs 12pk',          1, 4.20, 12, 30, 1),
(3,  'CHEE-250G', 'Cheddar Cheese 250g',           1, 3.80, 10, 25, 1),
(4,  'WATR-500M', 'Sparkling Water 500ml',         2, 1.20, 20, 60, 1),
(5,  'COFF-500G', 'Arabica Ground Coffee 500g',    2, 7.50, 10, 24, 1),
(6,  'BRED-SD',   'Sourdough Loaf',                3, 3.40, 12, 30, 1),
(7,  'RICE-2KG',  'Basmati Rice 2kg',              3, 5.60, 8,  20, 1),
(8,  'CHIP-150G', 'Sea Salt Potato Chips 150g',    4, 2.10, 15, 45, 1),
(9,  'CHOC-100G', 'Dark Chocolate Bar 100g',       4, 2.90, 10, 30, 1),
(10, 'APPL-1KG',  'Organic Apples 1kg',            5, 3.90, 14, 35, 1);

-- 4. Product-Supplier links (different costs, lead times, and reliability for strategy demos)
INSERT INTO product_supplier (product_id, supplier_id, unit_cost, lead_time_days, is_preferred) VALUES
-- Whole Milk 1L: Metro=cheapest ($1.45), QuickRoute=fastest (1d), FreshFarm=most reliable (0.96)
(1, 2, 1.45, 5, 1),
(1, 3, 1.80, 1, 0),
(1, 1, 1.65, 3, 0),
-- Free-Range Eggs 12pk
(2, 1, 2.75, 2, 1),
(2, 2, 2.55, 4, 0),
(2, 4, 3.05, 3, 0),
-- Cheddar Cheese 250g
(3, 1, 2.30, 3, 1),
(3, 2, 2.15, 5, 0),
-- Sparkling Water 500ml
(4, 2, 0.55, 4, 1),
(4, 3, 0.72, 1, 0),
-- Arabica Ground Coffee 500g
(5, 2, 4.60, 5, 1),
(5, 4, 5.20, 3, 0),
-- Sourdough Loaf
(6, 1, 1.90, 1, 1),
(6, 3, 2.05, 1, 0),
-- Basmati Rice 2kg
(7, 2, 3.40, 6, 1),
(7, 4, 3.95, 3, 0),
-- Sea Salt Potato Chips 150g
(8, 2, 1.10, 4, 1),
(8, 3, 1.30, 2, 0),
-- Dark Chocolate Bar 100g
(9, 4, 1.85, 3, 1),
(9, 2, 1.60, 5, 0),
-- Organic Apples 1kg
(10, 4, 2.40, 2, 1),
(10, 1, 2.25, 3, 0);

-- 5. Current stock levels (Milk=20 just above threshold 15; Cheese=8 & Apples=10 already low)
INSERT INTO stock (product_id, quantity_on_hand) VALUES
(1,  20),
(2,  18),
(3,  8),
(4,  55),
(5,  22),
(6,  16),
(7,  25),
(8,  30),
(9,  14),
(10, 10);

-- 6. Historical stock transactions (last month + last 30 days; product 9 intentionally has 0 sales)
INSERT INTO stock_transaction (product_id, tx_type, quantity, reference_note, created_at) VALUES
-- Previous month activity (for monthly summary report)
(1,  'RESTOCK', 60, 'Initial monthly delivery',    datetime('now', '-36 days')),
(1,  'SALE',    35, 'Previous month retail sales', datetime('now', '-34 days')),
(4,  'RESTOCK', 80, 'Beverage restock',            datetime('now', '-33 days')),
(4,  'SALE',    40, 'Previous month retail sales', datetime('now', '-32 days')),
-- Last 30 days activity (drives fast/slow movers and 30d average formula)
(1,  'SALE',    35, 'Counter sales batch 1',       datetime('now', '-20 days')),
(1,  'SALE',    30, 'Counter sales batch 2',       datetime('now', '-10 days')),
(1,  'SALE',    25, 'Counter sales batch 3',       datetime('now', '-3 days')),
(2,  'SALE',    20, 'Weekend egg demand',          datetime('now', '-14 days')),
(2,  'SALE',    25, 'Weekday egg sales',           datetime('now', '-5 days')),
(3,  'SALE',    10, 'Deli section sales',          datetime('now', '-8 days')),
(4,  'SALE',    60, 'Beverage promotion',          datetime('now', '-15 days')),
(4,  'SALE',    45, 'Regular water sales',         datetime('now', '-4 days')),
(5,  'SALE',    8,  'Morning coffee shoppers',     datetime('now', '-18 days')),
(6,  'SALE',    15, 'Bakery weekend rush',         datetime('now', '-6 days')),
(6,  'SALE',    15, 'Fresh bread daily sales',     datetime('now', '-2 days')),
(7,  'SALE',    2,  'Dry pantry purchase',         datetime('now', '-22 days')),
(8,  'SALE',    12, 'Snack aisle sales',           datetime('now', '-9 days')),
(10, 'SALE',    18, 'Produce section sales',       datetime('now', '-7 days')),
(6,  'RESTOCK', 30, 'PO #1 delivery received',     datetime('now', '-12 days'));

-- 7. Sample purchase orders (1 historical RECEIVED, 1 active SENT for Cheddar Cheese)
INSERT INTO purchase_order (po_id, supplier_id, status, strategy_used, total_cost, email_log, created_at, received_at) VALUES
(1, 1, 'RECEIVED', 'FASTEST',  57.00, 'SIMULATED EMAIL TO orders@freshfarm.example.com: PO #1 for 30 x Sourdough Loaf', datetime('now', '-14 days'), datetime('now', '-12 days')),
(2, 2, 'SENT',     'CHEAPEST', 53.75, 'SIMULATED EMAIL TO purchasing@metrowholesale.example.com: PO #2 for 25 x Cheddar Cheese 250g', datetime('now', '-2 days'), NULL);

-- 8. Purchase order line items
INSERT INTO po_item (po_id, product_id, ordered_qty, unit_cost, line_total) VALUES
(1, 6, 30, 1.90, 57.00),
(2, 3, 25, 2.15, 53.75);
