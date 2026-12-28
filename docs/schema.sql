-- MedAlert database schema: 51 tables, PostgreSQL.
-- This is the DESIGN. In the app the same tables are made by Alembic migrations, phase by phase.
-- Quantities count the smallest unit sold (one tablet, one bottle). Money is numeric, never float.

-- ========== 1. PEOPLE AND PHARMACIES (Phase 3) ==========

CREATE TABLE users (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email           text NOT NULL,
    password_hash   text NOT NULL,
    email_verified_at timestamptz,
    is_super_admin  boolean NOT NULL DEFAULT false,
    is_active       boolean NOT NULL DEFAULT true,
    failed_logins   integer NOT NULL DEFAULT 0 CHECK (failed_logins >= 0),
    locked_until    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_unique ON users (lower(email));

-- One row per logged-in browser. Only a hash of the login token is stored.
CREATE TABLE user_sessions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    token_hash      text NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    last_used_at    timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL
);
CREATE INDEX user_sessions_user ON user_sessions (user_id);

-- One-time links: confirm an email address, or set a new password.
CREATE TABLE user_tokens (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    purpose         text NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
    token_hash      text NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL,
    used_at         timestamptz
);
CREATE INDEX user_tokens_user ON user_tokens (user_id);

CREATE TABLE pharmacies (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL,
    registration_number text,
    phone           text,
    email           text,
    address         text,
    currency        char(3) NOT NULL DEFAULT 'BDT',
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'closed')),
    is_sample       boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE pharmacy_branches (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL REFERENCES pharmacies,
    name            text NOT NULL,
    phone           text,
    address         text,
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (pharmacy_id, name),
    UNIQUE (id, pharmacy_id)
);

CREATE TABLE uploaded_documents (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    uploaded_by     bigint NOT NULL REFERENCES users,
    pharmacy_id     bigint REFERENCES pharmacies,
    kind            text NOT NULL CHECK (kind IN ('photo', 'invoice', 'import')),
    file_path       text NOT NULL UNIQUE,
    original_name   text NOT NULL,
    content_type    text NOT NULL,
    size_bytes      bigint NOT NULL CHECK (size_bytes > 0),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE user_profiles (
    user_id         bigint PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    full_name       text NOT NULL,
    phone           text,
    photo_id        bigint REFERENCES uploaded_documents ON DELETE SET NULL,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE user_settings (
    user_id         bigint PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    timezone        text NOT NULL DEFAULT 'Asia/Dhaka',
    expiry_notice_days integer[] NOT NULL DEFAULT '{90,60,30,7}',
    expiry_notices_on   boolean NOT NULL DEFAULT true,
    reminder_notices_on boolean NOT NULL DEFAULT true,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE roles (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            text NOT NULL UNIQUE,
    name            text NOT NULL
);

CREATE TABLE permissions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code            text NOT NULL UNIQUE,
    description     text NOT NULL
);

-- needs_owner_ok = true is the "If allowed" cell of the Part 2 table.
CREATE TABLE role_permissions (
    role_id         bigint NOT NULL REFERENCES roles,
    permission_id   bigint NOT NULL REFERENCES permissions,
    needs_owner_ok  boolean NOT NULL DEFAULT false,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE pharmacy_members (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL REFERENCES pharmacies,
    user_id         bigint NOT NULL REFERENCES users,
    role_id         bigint NOT NULL REFERENCES roles,
    status          text NOT NULL DEFAULT 'invited' CHECK (status IN ('invited', 'active', 'removed')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (pharmacy_id, user_id),
    UNIQUE (id, pharmacy_id)
);
CREATE INDEX pharmacy_members_user ON pharmacy_members (user_id);

-- Both links carry pharmacy_id, so a member can only get branches of their own pharmacy.
CREATE TABLE member_branches (
    member_id       bigint NOT NULL,
    branch_id       bigint NOT NULL,
    pharmacy_id     bigint NOT NULL,
    PRIMARY KEY (member_id, branch_id),
    FOREIGN KEY (member_id, pharmacy_id) REFERENCES pharmacy_members (id, pharmacy_id) ON DELETE CASCADE,
    FOREIGN KEY (branch_id, pharmacy_id) REFERENCES pharmacy_branches (id, pharmacy_id)
);

CREATE TABLE member_permissions (
    member_id       bigint NOT NULL REFERENCES pharmacy_members ON DELETE CASCADE,
    permission_id   bigint NOT NULL REFERENCES permissions,
    granted_by      bigint NOT NULL REFERENCES users,
    granted_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (member_id, permission_id)
);

CREATE TABLE audit_logs (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint REFERENCES users,
    pharmacy_id     bigint REFERENCES pharmacies,
    action          text NOT NULL,
    table_name      text,
    record_id       bigint,
    details         jsonb NOT NULL DEFAULT '{}',
    request_id      text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_logs_pharmacy ON audit_logs (pharmacy_id, created_at);

-- ========== 2. MEDICINE INFORMATION (Phase 5) ==========

CREATE TABLE medicine_categories (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL UNIQUE
);

CREATE TABLE manufacturers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL UNIQUE,
    country         text
);

CREATE TABLE ingredients (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL UNIQUE
);

-- Empty information columns mean "not known yet". The app must say so, never guess.
CREATE TABLE medicines (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brand_name      text NOT NULL,
    generic_name    text,
    strength        text,
    dosage_form     text NOT NULL,
    sold_as         text NOT NULL DEFAULT 'tablet',
    category_id     bigint REFERENCES medicine_categories,
    manufacturer_id bigint REFERENCES manufacturers,
    common_uses     text,
    side_effects    text,
    warnings        text,
    storage_instructions text,
    verification_status text NOT NULL DEFAULT 'pending'
        CHECK (verification_status IN ('pending', 'verified', 'rejected')),
    is_sample       boolean NOT NULL DEFAULT false,
    submitted_by    bigint REFERENCES users,
    verified_by     bigint REFERENCES users,
    verified_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (verification_status <> 'verified' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL)),
    CHECK (NOT (is_sample AND verification_status = 'verified'))
);
-- The same product cannot be saved twice.
CREATE UNIQUE INDEX medicines_no_duplicates ON medicines
    (lower(brand_name), lower(coalesce(strength, '')), lower(dosage_form), coalesce(manufacturer_id, 0))
    WHERE verification_status <> 'rejected';
CREATE INDEX medicines_generic ON medicines (lower(generic_name));

CREATE TABLE medicine_ingredients (
    medicine_id     bigint NOT NULL REFERENCES medicines ON DELETE CASCADE,
    ingredient_id   bigint NOT NULL REFERENCES ingredients,
    amount          text,
    PRIMARY KEY (medicine_id, ingredient_id)
);
CREATE INDEX medicine_ingredients_ingredient ON medicine_ingredients (ingredient_id);

CREATE TABLE medicine_identifiers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    medicine_id     bigint NOT NULL REFERENCES medicines ON DELETE CASCADE,
    kind            text NOT NULL CHECK (kind IN ('barcode', 'qr')),
    code            text NOT NULL,
    UNIQUE (kind, code)
);

CREATE TABLE medicine_information_sources (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    medicine_id     bigint NOT NULL REFERENCES medicines ON DELETE CASCADE,
    source_name     text NOT NULL,
    url             text,
    covers          text NOT NULL,
    checked_on      date NOT NULL
);
CREATE INDEX medicine_sources_medicine ON medicine_information_sources (medicine_id);

CREATE TABLE medicine_reports (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    medicine_id     bigint NOT NULL REFERENCES medicines ON DELETE CASCADE,
    reported_by     bigint REFERENCES users ON DELETE SET NULL,
    message         text NOT NULL,
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'fixed', 'rejected')),
    handled_by      bigint REFERENCES users,
    created_at      timestamptz NOT NULL DEFAULT now(),
    handled_at      timestamptz
);

-- ========== 3. PERSONAL MEDICINES (Phases 5 and 6) ==========

CREATE TABLE personal_medicine_cabinets (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint NOT NULL UNIQUE REFERENCES users ON DELETE CASCADE,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- expiry_date is empty until the user reads it from the package.
CREATE TABLE personal_medicine_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cabinet_id      bigint NOT NULL REFERENCES personal_medicine_cabinets ON DELETE CASCADE,
    medicine_id     bigint REFERENCES medicines,
    typed_name      text,
    photo_id        bigint REFERENCES uploaded_documents ON DELETE SET NULL,
    quantity        integer NOT NULL CHECK (quantity >= 0),
    batch_number    text,
    expiry_date     date,
    purchase_date   date,
    storage_instructions text,
    notes           text,
    removed_at      timestamptz,
    removed_reason  text CHECK (removed_reason IN ('used', 'expired', 'thrown_away', 'other')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (medicine_id IS NOT NULL OR typed_name IS NOT NULL)
);
CREATE INDEX personal_items_cabinet_expiry ON personal_medicine_items (cabinet_id, expiry_date);

CREATE TABLE personal_reminders (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    item_id         bigint REFERENCES personal_medicine_items ON DELETE SET NULL,
    name            text NOT NULL,
    medicine_name   text NOT NULL,
    times_of_day    time[] NOT NULL CHECK (cardinality(times_of_day) > 0),
    days_of_week    integer[] NOT NULL DEFAULT '{1,2,3,4,5,6,7}'
        CHECK (cardinality(days_of_week) > 0 AND days_of_week <@ ARRAY[1,2,3,4,5,6,7]),
    start_date      date NOT NULL,
    end_date        date,
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date IS NULL OR end_date >= start_date)
);
CREATE INDEX personal_reminders_user ON personal_reminders (user_id);

CREATE TABLE reminder_logs (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reminder_id     bigint NOT NULL REFERENCES personal_reminders ON DELETE CASCADE,
    due_at          timestamptz NOT NULL,
    status          text NOT NULL CHECK (status IN ('completed', 'missed')),
    recorded_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (reminder_id, due_at)
);

-- dedupe_key stops the daily job from sending the same message twice.
CREATE TABLE notifications (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    pharmacy_id     bigint REFERENCES pharmacies,
    kind            text NOT NULL,
    title           text NOT NULL,
    body            text NOT NULL,
    dedupe_key      text NOT NULL,
    read_at         timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, dedupe_key)
);

-- ========== 4. PHARMACY STOCK (Phase 7; transfers Phase 10) ==========

CREATE TABLE inventory (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id       bigint NOT NULL REFERENCES pharmacy_branches,
    medicine_id     bigint NOT NULL REFERENCES medicines,
    selling_price   numeric(12,2) NOT NULL CHECK (selling_price >= 0),
    reorder_level   integer NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (branch_id, medicine_id),
    UNIQUE (id, branch_id)
);
CREATE INDEX inventory_medicine ON inventory (medicine_id);

-- "Expired" is not a status: it is worked out from expiry_date, so it is never out of date.
CREATE TABLE medicine_batches (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_id    bigint NOT NULL,
    branch_id       bigint NOT NULL,
    batch_number    text NOT NULL,
    expiry_date     date NOT NULL,
    quantity        integer NOT NULL CHECK (quantity >= 0),
    purchase_price  numeric(12,2) NOT NULL CHECK (purchase_price >= 0),
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'blocked', 'recalled')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (inventory_id, branch_id) REFERENCES inventory (id, branch_id),
    UNIQUE (inventory_id, batch_number, expiry_date),
    UNIQUE (id, inventory_id),
    UNIQUE (id, branch_id)
);
CREATE INDEX medicine_batches_fefo ON medicine_batches (inventory_id, expiry_date)
    WHERE quantity > 0 AND status = 'active';
CREATE INDEX medicine_batches_expiry ON medicine_batches (branch_id, expiry_date);

CREATE TABLE stock_adjustments (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id        bigint NOT NULL REFERENCES medicine_batches,
    change          integer NOT NULL CHECK (change <> 0),
    reason          text NOT NULL CHECK (reason IN ('damaged', 'lost', 'expired', 'miscount', 'other')),
    note            text,
    adjusted_by     bigint NOT NULL REFERENCES users,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (reason <> 'other' OR note IS NOT NULL)
);
CREATE INDEX stock_adjustments_batch ON stock_adjustments (batch_id);

-- The branch ids are repeated in the items so stock can only leave and enter the right branches.
CREATE TABLE stock_transfers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL,
    from_branch_id  bigint NOT NULL,
    to_branch_id    bigint NOT NULL,
    status          text NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested', 'approved', 'rejected', 'dispatched', 'received')),
    requested_by    bigint NOT NULL REFERENCES users,
    approved_by     bigint REFERENCES users,
    received_by     bigint REFERENCES users,
    created_at      timestamptz NOT NULL DEFAULT now(),
    dispatched_at   timestamptz,
    received_at     timestamptz,
    FOREIGN KEY (from_branch_id, pharmacy_id) REFERENCES pharmacy_branches (id, pharmacy_id),
    FOREIGN KEY (to_branch_id, pharmacy_id) REFERENCES pharmacy_branches (id, pharmacy_id),
    UNIQUE (id, from_branch_id),
    UNIQUE (id, to_branch_id),
    CHECK (from_branch_id <> to_branch_id),
    CHECK (status IN ('requested', 'rejected') OR approved_by IS NOT NULL)
);

CREATE TABLE stock_transfer_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stock_transfer_id bigint NOT NULL,
    from_branch_id  bigint NOT NULL,
    to_branch_id    bigint NOT NULL,
    from_batch_id   bigint NOT NULL,
    to_batch_id     bigint,
    quantity        integer NOT NULL CHECK (quantity > 0),
    received_quantity integer CHECK (received_quantity BETWEEN 0 AND quantity),
    FOREIGN KEY (stock_transfer_id, from_branch_id) REFERENCES stock_transfers (id, from_branch_id),
    FOREIGN KEY (stock_transfer_id, to_branch_id) REFERENCES stock_transfers (id, to_branch_id),
    FOREIGN KEY (from_batch_id, from_branch_id) REFERENCES medicine_batches (id, branch_id),
    FOREIGN KEY (to_batch_id, to_branch_id) REFERENCES medicine_batches (id, branch_id),
    UNIQUE (stock_transfer_id, from_batch_id)
);

-- ========== 5. BUYING (Phase 8) ==========

CREATE TABLE suppliers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL REFERENCES pharmacies,
    name            text NOT NULL,
    contact_person  text,
    phone           text,
    email           text,
    address         text,
    payment_terms   text,
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (pharmacy_id, name),
    UNIQUE (id, pharmacy_id)
);

CREATE TABLE supplier_medicines (
    supplier_id     bigint NOT NULL REFERENCES suppliers ON DELETE CASCADE,
    medicine_id     bigint NOT NULL REFERENCES medicines,
    unit_price      numeric(12,2) CHECK (unit_price >= 0),
    delivery_days   integer CHECK (delivery_days >= 0),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (supplier_id, medicine_id)
);

CREATE TABLE purchase_orders (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL,
    branch_id       bigint NOT NULL,
    supplier_id     bigint NOT NULL,
    status          text NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'approved', 'ordered', 'partly_received', 'received', 'cancelled')),
    created_by      bigint NOT NULL REFERENCES users,
    approved_by     bigint REFERENCES users,
    expected_on     date,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (branch_id, pharmacy_id) REFERENCES pharmacy_branches (id, pharmacy_id),
    FOREIGN KEY (supplier_id, pharmacy_id) REFERENCES suppliers (id, pharmacy_id),
    UNIQUE (id, branch_id, supplier_id),
    CHECK (status IN ('draft', 'cancelled') OR approved_by IS NOT NULL)
);
CREATE INDEX purchase_orders_branch ON purchase_orders (branch_id, created_at);

CREATE TABLE purchase_order_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purchase_order_id bigint NOT NULL REFERENCES purchase_orders ON DELETE CASCADE,
    medicine_id     bigint NOT NULL REFERENCES medicines,
    quantity        integer NOT NULL CHECK (quantity > 0),
    unit_price      numeric(12,2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (purchase_order_id, medicine_id)
);

-- purchase_order_id is empty when the pharmacy bought without making an order first.
CREATE TABLE goods_receipts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pharmacy_id     bigint NOT NULL,
    branch_id       bigint NOT NULL,
    supplier_id     bigint NOT NULL,
    purchase_order_id bigint,
    invoice_number  text,
    invoice_file_id bigint REFERENCES uploaded_documents ON DELETE SET NULL,
    received_by     bigint NOT NULL REFERENCES users,
    received_at     timestamptz NOT NULL DEFAULT now(),
    request_key     uuid NOT NULL,
    FOREIGN KEY (branch_id, pharmacy_id) REFERENCES pharmacy_branches (id, pharmacy_id),
    FOREIGN KEY (supplier_id, pharmacy_id) REFERENCES suppliers (id, pharmacy_id),
    FOREIGN KEY (purchase_order_id, branch_id, supplier_id) REFERENCES purchase_orders (id, branch_id, supplier_id),
    UNIQUE (id, branch_id),
    UNIQUE (branch_id, request_key)
);

CREATE TABLE goods_receipt_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    goods_receipt_id bigint NOT NULL,
    branch_id       bigint NOT NULL,
    batch_id        bigint NOT NULL,
    quantity        integer NOT NULL CHECK (quantity > 0),
    unit_cost       numeric(12,2) NOT NULL CHECK (unit_cost >= 0),
    FOREIGN KEY (goods_receipt_id, branch_id) REFERENCES goods_receipts (id, branch_id),
    FOREIGN KEY (batch_id, branch_id) REFERENCES medicine_batches (id, branch_id),
    UNIQUE (goods_receipt_id, batch_id)
);
CREATE INDEX goods_receipt_items_batch ON goods_receipt_items (batch_id);

-- ========== 6. SALES (Phase 9) ==========

-- request_key: the page makes one key per checkout, so a double click cannot sell twice.
CREATE TABLE sales (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id       bigint NOT NULL REFERENCES pharmacy_branches,
    cashier_id      bigint NOT NULL REFERENCES users,
    receipt_number  text NOT NULL,
    status          text NOT NULL DEFAULT 'completed' CHECK (status IN ('completed', 'cancelled')),
    subtotal        numeric(12,2) NOT NULL CHECK (subtotal >= 0),
    discount        numeric(12,2) NOT NULL DEFAULT 0 CHECK (discount >= 0),
    total           numeric(12,2) NOT NULL CHECK (total >= 0),
    request_key     uuid NOT NULL,
    sold_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (branch_id, receipt_number),
    UNIQUE (branch_id, request_key),
    UNIQUE (id, branch_id),
    CHECK (total = subtotal - discount)
);
CREATE INDEX sales_branch_time ON sales (branch_id, sold_at);

CREATE TABLE sale_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id         bigint NOT NULL,
    branch_id       bigint NOT NULL,
    inventory_id    bigint NOT NULL,
    quantity        integer NOT NULL CHECK (quantity > 0),
    unit_price      numeric(12,2) NOT NULL CHECK (unit_price >= 0),
    line_total      numeric(12,2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    FOREIGN KEY (sale_id, branch_id) REFERENCES sales (id, branch_id),
    FOREIGN KEY (inventory_id, branch_id) REFERENCES inventory (id, branch_id),
    UNIQUE (sale_id, inventory_id),
    UNIQUE (id, inventory_id)
);
CREATE INDEX sale_items_inventory ON sale_items (inventory_id);

-- inventory_id is in both links, so a batch of a different medicine or branch is refused.
CREATE TABLE sale_batch_deductions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_item_id    bigint NOT NULL,
    batch_id        bigint NOT NULL,
    inventory_id    bigint NOT NULL,
    quantity        integer NOT NULL CHECK (quantity > 0),
    unit_cost       numeric(12,2) NOT NULL CHECK (unit_cost >= 0),
    chosen_by_hand  boolean NOT NULL DEFAULT false,
    FOREIGN KEY (sale_item_id, inventory_id) REFERENCES sale_items (id, inventory_id),
    FOREIGN KEY (batch_id, inventory_id) REFERENCES medicine_batches (id, inventory_id),
    UNIQUE (sale_item_id, batch_id)
);
CREATE INDEX sale_batch_deductions_batch ON sale_batch_deductions (batch_id);

CREATE TABLE sale_returns (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id         bigint NOT NULL REFERENCES sales,
    kind            text NOT NULL CHECK (kind IN ('return', 'cancellation')),
    reason          text NOT NULL,
    refund_total    numeric(12,2) NOT NULL CHECK (refund_total >= 0),
    handled_by      bigint NOT NULL REFERENCES users,
    request_key     uuid NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (sale_id, request_key)
);

-- Points to the deduction, so it is always known which batch came back.
CREATE TABLE sale_return_items (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_return_id  bigint NOT NULL REFERENCES sale_returns,
    deduction_id    bigint NOT NULL REFERENCES sale_batch_deductions,
    quantity        integer NOT NULL CHECK (quantity > 0),
    can_be_resold   boolean NOT NULL DEFAULT false,
    note            text,
    UNIQUE (sale_return_id, deduction_id)
);
CREATE INDEX sale_return_items_deduction ON sale_return_items (deduction_id);

-- A refund is a payment row that belongs to a return.
CREATE TABLE payments (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id         bigint NOT NULL REFERENCES sales,
    sale_return_id  bigint REFERENCES sale_returns,
    kind            text NOT NULL DEFAULT 'payment' CHECK (kind IN ('payment', 'refund')),
    method          text NOT NULL CHECK (method IN ('cash', 'card', 'mobile')),
    amount          numeric(12,2) NOT NULL CHECK (amount > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK ((kind = 'refund') = (sale_return_id IS NOT NULL))
);
CREATE INDEX payments_sale ON payments (sale_id);

-- Every plus and minus of stock. Rows are only added, never changed.
-- Exactly one cause is filled in, except for opening stock, which has none.
CREATE TABLE stock_transactions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id        bigint NOT NULL REFERENCES medicine_batches,
    change          integer NOT NULL CHECK (change <> 0),
    quantity_after  integer NOT NULL CHECK (quantity_after >= 0),
    is_opening_stock boolean NOT NULL DEFAULT false,
    deduction_id    bigint REFERENCES sale_batch_deductions,
    return_item_id  bigint REFERENCES sale_return_items,
    receipt_item_id bigint REFERENCES goods_receipt_items,
    transfer_item_id bigint REFERENCES stock_transfer_items,
    adjustment_id   bigint REFERENCES stock_adjustments,
    done_by         bigint NOT NULL REFERENCES users,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (num_nonnulls(deduction_id, return_item_id, receipt_item_id, transfer_item_id, adjustment_id)
           = CASE WHEN is_opening_stock THEN 0 ELSE 1 END)
);
CREATE INDEX stock_transactions_batch ON stock_transactions (batch_id, created_at);

-- ========== 7. DATA SCIENCE (Phase 11) ==========

CREATE TABLE sales_history (
    inventory_id    bigint NOT NULL REFERENCES inventory,
    day             date NOT NULL,
    units_sold      integer NOT NULL CHECK (units_sold >= 0),
    revenue         numeric(12,2) NOT NULL CHECK (revenue >= 0),
    was_out_of_stock boolean NOT NULL DEFAULT false,
    PRIMARY KEY (inventory_id, day)
);

CREATE TABLE demand_forecasts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_id    bigint NOT NULL REFERENCES inventory,
    model_name      text NOT NULL,
    period_start    date NOT NULL,
    period_end      date NOT NULL,
    predicted_units numeric(12,2) NOT NULL CHECK (predicted_units >= 0),
    low_estimate    numeric(12,2),
    high_estimate   numeric(12,2),
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (period_end >= period_start)
);
CREATE INDEX demand_forecasts_inventory ON demand_forecasts (inventory_id, period_start);

CREATE TABLE forecast_evaluations (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_id    bigint NOT NULL REFERENCES inventory,
    model_name      text NOT NULL,
    test_start      date NOT NULL,
    test_end        date NOT NULL,
    mae             numeric(12,4) NOT NULL,
    rmse            numeric(12,4) NOT NULL,
    mape            numeric(12,4),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE reorder_recommendations (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_id    bigint NOT NULL REFERENCES inventory,
    forecast_id     bigint REFERENCES demand_forecasts,
    supplier_id     bigint REFERENCES suppliers,
    quantity        integer NOT NULL CHECK (quantity > 0),
    reason          text NOT NULL,
    status          text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'accepted', 'dismissed')),
    decided_by      bigint REFERENCES users,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (status = 'waiting' OR decided_by IS NOT NULL)
);
CREATE INDEX reorder_recommendations_inventory ON reorder_recommendations (inventory_id);

CREATE TABLE expiry_risk_predictions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id        bigint NOT NULL REFERENCES medicine_batches,
    units_at_risk   integer NOT NULL CHECK (units_at_risk >= 0),
    risk_level      text NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
    reason          text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX expiry_risk_batch ON expiry_risk_predictions (batch_id);
