-- Checks the schema with the FEFO example from the MedAlert plan. All data here is made up.
-- Everything is undone at the end (ROLLBACK), so it leaves nothing behind.
\set ON_ERROR_STOP on
BEGIN;
CREATE FUNCTION pg_temp.must_fail(label text, statement text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN integrity_constraint_violation OR check_violation OR foreign_key_violation OR unique_violation THEN
        RAISE NOTICE 'OK  refused: %', label;
        RETURN;
    END;
    RAISE EXCEPTION 'NOT refused: %', label;
END $$;

DO $$
DECLARE
    u bigint; p1 bigint; p2 bigint; b1 bigint; b2 bigint; b3 bigint; m bigint; m2 bigint; r bigint; mem bigint;
    inv bigint; inv2 bigint; inv_other bigint; ba bigint; bb bigint; bc bigint; bexp bigint; bother bigint;
    s bigint; si bigint; d bigint; need int := 25; take int; row record; k uuid := gen_random_uuid(); left_stock int[];
BEGIN
    INSERT INTO users (email, password_hash) VALUES ('test@example.com', 'x') RETURNING id INTO u;
    INSERT INTO pharmacies (name, is_sample) VALUES ('Sample A', true) RETURNING id INTO p1;
    INSERT INTO pharmacies (name, is_sample) VALUES ('Sample B', true) RETURNING id INTO p2;
    INSERT INTO pharmacy_branches (pharmacy_id, name) VALUES (p1, 'Main') RETURNING id INTO b1;
    INSERT INTO pharmacy_branches (pharmacy_id, name) VALUES (p2, 'Main') RETURNING id INTO b2;
    INSERT INTO pharmacy_branches (pharmacy_id, name) VALUES (p1, 'Second') RETURNING id INTO b3;
    INSERT INTO roles (code, name) VALUES ('test_role', 'Test') RETURNING id INTO r;
    INSERT INTO pharmacy_members (pharmacy_id, user_id, role_id, status) VALUES (p1, u, r, 'active') RETURNING id INTO mem;
    INSERT INTO medicines (brand_name, dosage_form, is_sample) VALUES ('Sample medicine 1', 'tablet', true) RETURNING id INTO m;
    INSERT INTO medicines (brand_name, dosage_form, is_sample) VALUES ('Sample medicine 2', 'tablet', true) RETURNING id INTO m2;
    INSERT INTO inventory (branch_id, medicine_id, selling_price) VALUES (b1, m, 2) RETURNING id INTO inv;
    INSERT INTO inventory (branch_id, medicine_id, selling_price) VALUES (b1, m2, 3) RETURNING id INTO inv2;
    INSERT INTO inventory (branch_id, medicine_id, selling_price) VALUES (b2, m, 2) RETURNING id INTO inv_other;
    INSERT INTO medicine_batches (inventory_id, branch_id, batch_number, expiry_date, quantity, purchase_price)
        VALUES (inv, b1, 'OLD', current_date - 1, 10, 1) RETURNING id INTO bexp;
    INSERT INTO medicine_batches (inventory_id, branch_id, batch_number, expiry_date, quantity, purchase_price)
        VALUES (inv, b1, 'B001', current_date + 30, 20, 1) RETURNING id INTO ba;
    INSERT INTO medicine_batches (inventory_id, branch_id, batch_number, expiry_date, quantity, purchase_price)
        VALUES (inv, b1, 'B002', current_date + 240, 50, 1) RETURNING id INTO bb;
    INSERT INTO medicine_batches (inventory_id, branch_id, batch_number, expiry_date, quantity, purchase_price)
        VALUES (inv, b1, 'B003', current_date + 360, 30, 1) RETURNING id INTO bc;
    INSERT INTO medicine_batches (inventory_id, branch_id, batch_number, expiry_date, quantity, purchase_price)
        VALUES (inv_other, b2, 'X1', current_date + 30, 5, 1) RETURNING id INTO bother;

    -- Sell 25 with FEFO: earliest expiry first, expired batches skipped, rows locked.
    INSERT INTO sales (branch_id, cashier_id, receipt_number, subtotal, total, request_key)
        VALUES (b1, u, 'R-1', 50, 50, k) RETURNING id INTO s;
    INSERT INTO sale_items (sale_id, branch_id, inventory_id, quantity, unit_price) VALUES (s, b1, inv, 25, 2) RETURNING id INTO si;
    FOR row IN SELECT id, quantity FROM medicine_batches
               WHERE inventory_id = inv AND status = 'active' AND quantity > 0 AND expiry_date > current_date
               ORDER BY expiry_date, id FOR UPDATE LOOP
        EXIT WHEN need = 0;
        take := least(need, row.quantity);
        UPDATE medicine_batches SET quantity = quantity - take WHERE id = row.id;
        INSERT INTO sale_batch_deductions (sale_item_id, batch_id, inventory_id, quantity, unit_cost)
            VALUES (si, row.id, inv, take, 1) RETURNING id INTO d;
        INSERT INTO stock_transactions (batch_id, change, quantity_after, deduction_id, done_by)
            VALUES (row.id, -take, row.quantity - take, d, u);
        need := need - take;
    END LOOP;
    SELECT array_agg(quantity ORDER BY expiry_date) INTO left_stock FROM medicine_batches WHERE inventory_id = inv;
    ASSERT need = 0 AND left_stock = ARRAY[10, 0, 45, 30], format('FEFO result wrong: %s', left_stock);
    RAISE NOTICE 'OK  FEFO: B001 = 0, B002 = 45, B003 = 30, expired batch untouched';

    PERFORM pg_temp.must_fail('stock below zero', format('UPDATE medicine_batches SET quantity = quantity - 1 WHERE id = %s', ba));
    PERFORM pg_temp.must_fail('the same sale sent twice', format(
        'INSERT INTO sales (branch_id, cashier_id, receipt_number, subtotal, total, request_key) VALUES (%s, %s, ''R-2'', 50, 50, %L)', b1, u, k));
    PERFORM pg_temp.must_fail('selling from another pharmacy''s batch', format(
        'INSERT INTO sale_batch_deductions (sale_item_id, batch_id, inventory_id, quantity, unit_cost) VALUES (%s, %s, %s, 1, 1)', si, bother, inv));
    PERFORM pg_temp.must_fail('selling another pharmacy''s medicine', format(
        'INSERT INTO sale_items (sale_id, branch_id, inventory_id, quantity, unit_price) VALUES (%s, %s, %s, 1, 1)', s, b1, inv_other));
    PERFORM pg_temp.must_fail('giving staff another pharmacy''s branch', format(
        'INSERT INTO member_branches VALUES (%s, %s, %s)', mem, b2, p1));
    PERFORM pg_temp.must_fail('transfer to another pharmacy', format(
        'INSERT INTO stock_transfers (pharmacy_id, from_branch_id, to_branch_id, requested_by) VALUES (%s, %s, %s, %s)', p1, b1, b2, u));
    PERFORM pg_temp.must_fail('dispatching a transfer nobody approved', format(
        'INSERT INTO stock_transfers (pharmacy_id, from_branch_id, to_branch_id, requested_by, status) VALUES (%s, %s, %s, %s, ''dispatched'')', p1, b1, b3, u));
    PERFORM pg_temp.must_fail('a stock change with no cause', format(
        'INSERT INTO stock_transactions (batch_id, change, quantity_after, done_by) VALUES (%s, 5, 50, %s)', bb, u));
    PERFORM pg_temp.must_fail('sample medicine marked verified', format(
        'UPDATE medicines SET verification_status = ''verified'', verified_by = %s, verified_at = now() WHERE id = %s', u, m));
    PERFORM pg_temp.must_fail('two accounts with one email', 'INSERT INTO users (email, password_hash) VALUES (''TEST@example.com'', ''x'')');
    PERFORM pg_temp.must_fail('the same medicine saved twice', 'INSERT INTO medicines (brand_name, dosage_form) VALUES (''sample MEDICINE 1'', ''Tablet'')');
END $$;
ROLLBACK;
