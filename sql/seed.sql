-- =============================================================
-- Automated Inventory Reorder System — Seed Data
-- 5 categories, 15 products, 4 suppliers, ~60 days sales history
-- =============================================================

PRAGMA foreign_keys = ON;

-- -------------------------------------------------------------
-- Categories
-- -------------------------------------------------------------
INSERT INTO category(name) VALUES
    ('Beverages'),
    ('Snacks'),
    ('Dairy'),
    ('Produce'),
    ('Frozen Foods');

-- -------------------------------------------------------------
-- Suppliers
-- -------------------------------------------------------------
INSERT INTO supplier(name, contact_email, contact_phone, lead_time_days, reliability_score) VALUES
    ('FreshDirect Co.',    'orders@freshdirect.com',   '+1-800-111-2222',  3, 9.2),
    ('BulkBuy Wholesale',  'supply@bulkbuy.com',       '+1-800-333-4444',  7, 7.5),
    ('QuickShip Ltd.',     'fulfil@quickship.com',     '+1-800-555-6666',  2, 8.8),
    ('ValueVend Inc.',     'purchase@valuevend.com',   '+1-800-777-8888', 10, 6.0);

-- -------------------------------------------------------------
-- Products  (reorder_level=20, reorder_quantity=50 defaults)
-- -------------------------------------------------------------
INSERT INTO product(sku, name, category_id, unit_price, reorder_level, reorder_quantity) VALUES
    -- Beverages (category 1)
    ('BEV-001', 'Mineral Water 1L',      1,  0.99, 30, 100),
    ('BEV-002', 'Orange Juice 1L',       1,  2.49, 20,  60),
    ('BEV-003', 'Energy Drink 250ml',    1,  1.89, 25,  80),
    -- Snacks (category 2)
    ('SNK-001', 'Potato Chips 200g',     2,  1.49, 20,  60),
    ('SNK-002', 'Mixed Nuts 500g',       2,  5.99, 15,  40),
    ('SNK-003', 'Granola Bar 6-pack',    2,  3.29, 20,  50),
    ('SNK-004', 'Pretzels 300g',         2,  1.79, 15,  45),
    -- Dairy (category 3)
    ('DAI-001', 'Whole Milk 2L',         3,  1.89, 25,  70),
    ('DAI-002', 'Cheddar Cheese 500g',   3,  4.49, 15,  40),
    ('DAI-003', 'Greek Yogurt 500g',     3,  3.99, 15,  35),
    -- Produce (category 4)
    ('PRD-001', 'Banana Bunch (6)',      4,  1.29, 20,  50),
    ('PRD-002', 'Apple Bag 1.5kg',       4,  3.49, 15,  40),
    -- Frozen Foods (category 5)
    ('FRZ-001', 'Frozen Pizza 400g',     5,  4.99, 20,  50),
    ('FRZ-002', 'Frozen Peas 1kg',       5,  2.29, 15,  40),
    ('FRZ-003', 'Ice Cream Tub 1L',      5,  5.49, 10,  30);

-- -------------------------------------------------------------
-- product_supplier  (each product has 1-3 suppliers)
-- unit_cost is approximately 55-70% of unit_price
-- -------------------------------------------------------------
INSERT INTO product_supplier(product_id, supplier_id, unit_cost, is_preferred) VALUES
    -- BEV-001
    (1, 1, 0.52, 1),
    (1, 2, 0.48, 0),
    (1, 3, 0.55, 0),
    -- BEV-002
    (2, 1, 1.40, 1),
    (2, 4, 1.30, 0),
    -- BEV-003
    (3, 2, 1.05, 1),
    (3, 3, 1.10, 0),
    -- SNK-001
    (4, 2, 0.80, 1),
    (4, 4, 0.75, 0),
    -- SNK-002
    (5, 1, 3.50, 1),
    (5, 2, 3.40, 0),
    (5, 4, 3.20, 0),
    -- SNK-003
    (6, 3, 1.80, 1),
    (6, 4, 1.70, 0),
    -- SNK-004
    (7, 2, 0.95, 1),
    (7, 4, 0.90, 0),
    -- DAI-001
    (8, 1, 1.05, 1),
    (8, 3, 1.00, 0),
    -- DAI-002
    (9, 1, 2.50, 1),
    (9, 2, 2.40, 0),
    -- DAI-003
    (10, 1, 2.20, 1),
    (10, 3, 2.15, 0),
    -- PRD-001
    (11, 1, 0.70, 1),
    (11, 3, 0.68, 0),
    -- PRD-002
    (12, 1, 1.90, 1),
    (12, 2, 1.85, 0),
    -- FRZ-001
    (13, 2, 2.75, 1),
    (13, 4, 2.65, 0),
    -- FRZ-002
    (14, 2, 1.25, 1),
    (14, 3, 1.20, 0),
    -- FRZ-003
    (15, 2, 3.00, 1),
    (15, 4, 2.90, 0);

-- -------------------------------------------------------------
-- Initial stock  (comfortably above reorder levels)
-- -------------------------------------------------------------
INSERT INTO stock(product_id, quantity_on_hand, last_updated) VALUES
    (1,  120, datetime('now')),
    (2,   80, datetime('now')),
    (3,   95, datetime('now')),
    (4,   75, datetime('now')),
    (5,   55, datetime('now')),
    (6,   70, datetime('now')),
    (7,   60, datetime('now')),
    (8,   90, datetime('now')),
    (9,   50, datetime('now')),
    (10,  45, datetime('now')),
    (11,  85, datetime('now')),
    (12,  60, datetime('now')),
    (13,  70, datetime('now')),
    (14,  55, datetime('now')),
    (15,  40, datetime('now'));

-- -------------------------------------------------------------
-- 60 days of historic sales (stock_transaction rows only —
-- we intentionally do NOT adjust stock here so the seeded
-- stock above represents "current" on-hand levels after those
-- sales, which is realistic for a going-concern store).
--
-- We insert roughly 1-4 sale transactions per product per week
-- spread over the last 60 days. The exact dates are synthetic.
-- avg_daily_sales can then be computed from these rows.
-- -------------------------------------------------------------

-- Helper: generate dates going back 1-60 days
-- Products sell at different velocities

-- BEV-001  (fast mover ~8/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(1,'SALE',-55, datetime('now','-60 days')),
(1,'SALE',-48, datetime('now','-55 days')),
(1,'SALE',-60, datetime('now','-50 days')),
(1,'SALE',-52, datetime('now','-45 days')),
(1,'SALE',-58, datetime('now','-40 days')),
(1,'SALE',-50, datetime('now','-35 days')),
(1,'SALE',-62, datetime('now','-30 days')),
(1,'SALE',-55, datetime('now','-25 days')),
(1,'SALE',-48, datetime('now','-20 days')),
(1,'SALE',-53, datetime('now','-15 days')),
(1,'SALE',-57, datetime('now','-10 days')),
(1,'SALE',-45, datetime('now','-5 days'));

-- BEV-002  (~4/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(2,'SALE',-28, datetime('now','-60 days')),
(2,'SALE',-25, datetime('now','-50 days')),
(2,'SALE',-30, datetime('now','-40 days')),
(2,'SALE',-27, datetime('now','-30 days')),
(2,'SALE',-22, datetime('now','-20 days')),
(2,'SALE',-25, datetime('now','-10 days'));

-- BEV-003  (~5/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(3,'SALE',-35, datetime('now','-58 days')),
(3,'SALE',-30, datetime('now','-48 days')),
(3,'SALE',-38, datetime('now','-38 days')),
(3,'SALE',-32, datetime('now','-28 days')),
(3,'SALE',-36, datetime('now','-18 days')),
(3,'SALE',-31, datetime('now','-8 days'));

-- SNK-001  (~3/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(4,'SALE',-20, datetime('now','-57 days')),
(4,'SALE',-22, datetime('now','-47 days')),
(4,'SALE',-18, datetime('now','-37 days')),
(4,'SALE',-21, datetime('now','-27 days')),
(4,'SALE',-19, datetime('now','-17 days')),
(4,'SALE',-20, datetime('now','-7 days'));

-- SNK-002  (~2/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(5,'SALE',-14, datetime('now','-56 days')),
(5,'SALE',-12, datetime('now','-42 days')),
(5,'SALE',-15, datetime('now','-28 days')),
(5,'SALE',-13, datetime('now','-14 days'));

-- SNK-003  (~3/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(6,'SALE',-21, datetime('now','-55 days')),
(6,'SALE',-18, datetime('now','-45 days')),
(6,'SALE',-22, datetime('now','-35 days')),
(6,'SALE',-20, datetime('now','-25 days')),
(6,'SALE',-19, datetime('now','-15 days')),
(6,'SALE',-17, datetime('now','-5 days'));

-- SNK-004  (~2/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(7,'SALE',-13, datetime('now','-54 days')),
(7,'SALE',-12, datetime('now','-40 days')),
(7,'SALE',-14, datetime('now','-26 days')),
(7,'SALE',-11, datetime('now','-12 days'));

-- DAI-001  (~5/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(8,'SALE',-35, datetime('now','-59 days')),
(8,'SALE',-32, datetime('now','-49 days')),
(8,'SALE',-38, datetime('now','-39 days')),
(8,'SALE',-34, datetime('now','-29 days')),
(8,'SALE',-36, datetime('now','-19 days')),
(8,'SALE',-33, datetime('now','-9 days'));

-- DAI-002  (~2/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(9,'SALE',-14, datetime('now','-53 days')),
(9,'SALE',-13, datetime('now','-39 days')),
(9,'SALE',-15, datetime('now','-25 days')),
(9,'SALE',-12, datetime('now','-11 days'));

-- DAI-003  (~2/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(10,'SALE',-13, datetime('now','-52 days')),
(10,'SALE',-12, datetime('now','-38 days')),
(10,'SALE',-14, datetime('now','-24 days')),
(10,'SALE',-11, datetime('now','-10 days'));

-- PRD-001  (~4/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(11,'SALE',-28, datetime('now','-59 days')),
(11,'SALE',-25, datetime('now','-49 days')),
(11,'SALE',-30, datetime('now','-39 days')),
(11,'SALE',-26, datetime('now','-29 days')),
(11,'SALE',-27, datetime('now','-19 days')),
(11,'SALE',-24, datetime('now','-9 days'));

-- PRD-002  (~3/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(12,'SALE',-20, datetime('now','-58 days')),
(12,'SALE',-22, datetime('now','-44 days')),
(12,'SALE',-19, datetime('now','-30 days')),
(12,'SALE',-21, datetime('now','-16 days'));

-- FRZ-001  (~3/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(13,'SALE',-21, datetime('now','-57 days')),
(13,'SALE',-18, datetime('now','-43 days')),
(13,'SALE',-22, datetime('now','-29 days')),
(13,'SALE',-20, datetime('now','-15 days'));

-- FRZ-002  (~2/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(14,'SALE',-13, datetime('now','-56 days')),
(14,'SALE',-12, datetime('now','-42 days')),
(14,'SALE',-15, datetime('now','-28 days')),
(14,'SALE',-11, datetime('now','-14 days'));

-- FRZ-003  (slow mover ~1/day)
INSERT INTO stock_transaction(product_id, txn_type, quantity, created_at) VALUES
(15,'SALE', -8, datetime('now','-60 days')),
(15,'SALE', -7, datetime('now','-45 days')),
(15,'SALE', -9, datetime('now','-30 days')),
(15,'SALE', -6, datetime('now','-15 days'));
