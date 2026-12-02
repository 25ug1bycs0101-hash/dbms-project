-- =============================================================
-- Automated Inventory Reorder System — SQLite Triggers
-- =============================================================

-- Audit 1: Log new products inserted into product table
CREATE TRIGGER IF NOT EXISTS trg_audit_product_insert
AFTER INSERT ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'product',
        NEW.product_id,
        'INSERT',
        NULL,
        'sku=' || NEW.sku || ',name=' || NEW.name
            || ',unit_price=' || NEW.unit_price
            || ',is_active=' || NEW.is_active,
        datetime('now')
    );
END;

-- Audit 2: Log updates made to product rows
CREATE TRIGGER IF NOT EXISTS trg_audit_product_update
AFTER UPDATE ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'product',
        NEW.product_id,
        'UPDATE',
        'sku=' || OLD.sku || ',name=' || OLD.name
            || ',unit_price=' || OLD.unit_price
            || ',is_active=' || OLD.is_active,
        'sku=' || NEW.sku || ',name=' || NEW.name
            || ',unit_price=' || NEW.unit_price
            || ',is_active=' || NEW.is_active,
        datetime('now')
    );
END;

-- Audit 3: Log product deletions
CREATE TRIGGER IF NOT EXISTS trg_audit_product_delete
AFTER DELETE ON product
FOR EACH ROW
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'product',
        OLD.product_id,
        'DELETE',
        'sku=' || OLD.sku || ',name=' || OLD.name,
        NULL,
        datetime('now')
    );
END;

-- Audit 4: Log initial stock rows inserted
CREATE TRIGGER IF NOT EXISTS trg_audit_stock_insert
AFTER INSERT ON stock
FOR EACH ROW
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'stock',
        NEW.product_id,
        'INSERT',
        NULL,
        'quantity_on_hand=' || NEW.quantity_on_hand,
        datetime('now')
    );
END;

-- Audit 5: Log stock quantity changes
CREATE TRIGGER IF NOT EXISTS trg_audit_stock_update
AFTER UPDATE ON stock
FOR EACH ROW
WHEN OLD.quantity_on_hand != NEW.quantity_on_hand
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'stock',
        NEW.product_id,
        'UPDATE',
        'quantity_on_hand=' || OLD.quantity_on_hand,
        'quantity_on_hand=' || NEW.quantity_on_hand,
        datetime('now')
    );
END;

-- Audit 6: Log new purchase orders created
CREATE TRIGGER IF NOT EXISTS trg_audit_po_insert
AFTER INSERT ON purchase_order
FOR EACH ROW
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'purchase_order',
        NEW.po_id,
        'INSERT',
        NULL,
        'status=' || NEW.status
            || ',supplier_id=' || NEW.supplier_id
            || ',is_auto_generated=' || NEW.is_auto_generated,
        datetime('now')
    );
END;

-- Audit 7: Log purchase order status transitions
CREATE TRIGGER IF NOT EXISTS trg_audit_po_update
AFTER UPDATE ON purchase_order
FOR EACH ROW
WHEN OLD.status != NEW.status
BEGIN
    INSERT INTO audit_log(table_name, record_id, action, old_value, new_value, changed_at)
    VALUES (
        'purchase_order',
        NEW.po_id,
        'UPDATE',
        'status=' || OLD.status,
        'status=' || NEW.status,
        datetime('now')
    );
END;

-- Guard 1: Prevent inserting negative stock on hand
CREATE TRIGGER IF NOT EXISTS trg_stock_no_negative_insert
BEFORE INSERT ON stock
FOR EACH ROW
WHEN NEW.quantity_on_hand < 0
BEGIN
    SELECT RAISE(ABORT, 'Stock cannot go negative');
END;

-- Guard 2: Prevent updating stock on hand to a negative value
CREATE TRIGGER IF NOT EXISTS trg_stock_no_negative_update
BEFORE UPDATE OF quantity_on_hand ON stock
FOR EACH ROW
WHEN NEW.quantity_on_hand < 0
BEGIN
    SELECT RAISE(ABORT, 'Stock cannot go negative');
END;
