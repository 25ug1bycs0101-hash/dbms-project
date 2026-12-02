-- =============================================================================
-- Automated Inventory Reorder System - SQLite Triggers
-- =============================================================================

-- Guard 1: Prevent inserting a negative stock quantity
CREATE TRIGGER IF NOT EXISTS trg_stock_no_negative_insert
BEFORE INSERT ON stock
FOR EACH ROW
WHEN NEW.quantity_on_hand < 0
BEGIN
    SELECT RAISE(ABORT, 'Stock cannot go negative');
END;

-- Guard 2: Prevent updating stock to a negative quantity
CREATE TRIGGER IF NOT EXISTS trg_stock_no_negative_update
BEFORE UPDATE ON stock
FOR EACH ROW
WHEN NEW.quantity_on_hand < 0
BEGIN
    SELECT RAISE(ABORT, 'Stock cannot go negative');
END;

-- Audit 1: Log new products created
CREATE TRIGGER IF NOT EXISTS trg_product_after_insert
AFTER INSERT ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'product',
        NEW.product_id,
        'INSERT',
        NULL,
        'sku=' || NEW.sku || ', name=' || NEW.name || ', price=' || NEW.unit_price || ', reorder_level=' || NEW.reorder_level,
        datetime('now')
    );
END;

-- Audit 2: Log product updates (price, reorder level, active flag)
CREATE TRIGGER IF NOT EXISTS trg_product_after_update
AFTER UPDATE ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'product',
        NEW.product_id,
        'UPDATE',
        'price=' || OLD.unit_price || ', reorder_level=' || OLD.reorder_level || ', active=' || OLD.is_active,
        'price=' || NEW.unit_price || ', reorder_level=' || NEW.reorder_level || ', active=' || NEW.is_active,
        datetime('now')
    );
END;

-- Audit 3: Log product deletions
CREATE TRIGGER IF NOT EXISTS trg_product_after_delete
AFTER DELETE ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'product',
        OLD.product_id,
        'DELETE',
        'sku=' || OLD.sku || ', name=' || OLD.name,
        NULL,
        datetime('now')
    );
END;

-- Audit 4: Log initial stock creation
CREATE TRIGGER IF NOT EXISTS trg_stock_after_insert
AFTER INSERT ON stock
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'stock',
        NEW.stock_id,
        'INSERT',
        NULL,
        'product_id=' || NEW.product_id || ', qty=' || NEW.quantity_on_hand,
        datetime('now')
    );
END;

-- Audit 5: Log every stock quantity change
CREATE TRIGGER IF NOT EXISTS trg_stock_after_update
AFTER UPDATE ON stock
FOR EACH ROW
WHEN OLD.quantity_on_hand != NEW.quantity_on_hand
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'stock',
        NEW.stock_id,
        'UPDATE',
        'product_id=' || OLD.product_id || ', qty=' || OLD.quantity_on_hand,
        'product_id=' || NEW.product_id || ', qty=' || NEW.quantity_on_hand,
        datetime('now')
    );
END;

-- Audit 6: Log new purchase orders
CREATE TRIGGER IF NOT EXISTS trg_po_after_insert
AFTER INSERT ON purchase_order
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'purchase_order',
        NEW.po_id,
        'INSERT',
        NULL,
        'supplier_id=' || NEW.supplier_id || ', status=' || NEW.status || ', total_cost=' || NEW.total_cost,
        datetime('now')
    );
END;

-- Audit 7: Log purchase order status updates (PENDING -> SENT -> RECEIVED / CANCELLED)
CREATE TRIGGER IF NOT EXISTS trg_po_after_update
AFTER UPDATE ON purchase_order
FOR EACH ROW
WHEN OLD.status != NEW.status
BEGIN
    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, created_at)
    VALUES (
        'purchase_order',
        NEW.po_id,
        'UPDATE',
        'status=' || OLD.status,
        'status=' || NEW.status,
        datetime('now')
    );
END;
