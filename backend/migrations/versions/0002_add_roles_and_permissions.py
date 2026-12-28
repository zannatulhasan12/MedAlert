"""Add the 4 pharmacy roles and 17 permissions (design Parts 2 and 7)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

ROLES = {
    "owner": "Pharmacy Owner",
    "pharmacist": "Pharmacist",
    "inventory_manager": "Inventory Manager",
    "cashier": "Cashier",
}

# code: (description, roles that have it, roles where the owner must turn it on)
PERMISSIONS = {
    "sales.create": ("Sell at the counter", "owner pharmacist cashier", ""),
    "sales.discount": ("Give a discount", "owner", "pharmacist cashier"),
    "sales.return": ("Accept a return or cancel a sale", "owner pharmacist", ""),
    "sales.view_own": ("See their own sales", "owner pharmacist cashier", ""),
    "sales.view_all": ("See all sales of their branches", "owner pharmacist", ""),
    "sales.choose_batch": ("Sell from a different batch than FEFO chose", "owner", "pharmacist"),
    "stock.view": ("See stock", "owner pharmacist inventory_manager", ""),
    "stock.adjust": ("Correct a stock count", "owner inventory_manager", "pharmacist"),
    "batches.manage": ("Add medicines and batches", "owner pharmacist inventory_manager", ""),
    "alerts.view": ("See expiry and low-stock alerts", "owner pharmacist inventory_manager", ""),
    "purchasing.manage": ("Manage suppliers and purchases", "owner inventory_manager", ""),
    "purchasing.approve": ("Approve a purchase order", "owner pharmacist", ""),
    "transfers.request": ("Ask for a transfer between branches", "owner pharmacist inventory_manager", ""),
    "transfers.approve": ("Approve a transfer between branches", "owner", ""),
    "reports.stock": ("See stock and expiry reports", "owner pharmacist inventory_manager", ""),
    "reports.money": ("See money reports", "owner", ""),
    "staff.manage": ("Manage staff, roles and pharmacy settings", "owner", ""),
}


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("INSERT INTO roles (code, name) VALUES (:code, :name)"),
        [{"code": code, "name": name} for code, name in ROLES.items()],
    )
    connection.execute(
        sa.text("INSERT INTO permissions (code, description) VALUES (:code, :description)"),
        [{"code": code, "description": row[0]} for code, row in PERMISSIONS.items()],
    )
    connection.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_id, needs_owner_ok) "
            "SELECT roles.id, permissions.id, :needs_owner_ok FROM roles, permissions "
            "WHERE roles.code = :role AND permissions.code = :permission"
        ),
        [
            {"role": role, "permission": code, "needs_owner_ok": needs_owner_ok}
            for code, (_, allowed, ask_owner) in PERMISSIONS.items()
            for needs_owner_ok, roles in ((False, allowed), (True, ask_owner))
            for role in roles.split()
        ],
    )


def downgrade() -> None:
    op.execute("DELETE FROM role_permissions")
    op.execute("DELETE FROM permissions")
    op.execute("DELETE FROM roles")
