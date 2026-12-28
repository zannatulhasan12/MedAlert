"""Create the 15 tables for accounts, pharmacies, files and the audit log

Revision ID: 0001
Revises:
Create Date: 2026-12-28 14:01:09.009542
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "permissions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("permissions_pkey")),
        sa.UniqueConstraint("code", name=op.f("permissions_code_key")),
    )
    op.create_table(
        "pharmacies",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("registration_number", sa.Text(), nullable=True),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("email", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("currency", sa.CHAR(length=3), server_default="BDT", nullable=False),
        sa.Column("status", sa.Text(), server_default="active", nullable=False),
        sa.Column("is_sample", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'closed')", name=op.f("pharmacies_status_check")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pharmacies_pkey")),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("roles_pkey")),
        sa.UniqueConstraint("code", name=op.f("roles_code_key")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_super_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("failed_logins", sa.Integer(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("failed_logins >= 0", name=op.f("users_failed_logins_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("users_pkey")),
    )
    op.create_index("users_email_unique", "users", [sa.literal_column("lower(email)")], unique=True)
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("pharmacy_id", sa.BigInteger(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("table_name", sa.Text(), nullable=True),
        sa.Column("record_id", sa.BigInteger(), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("request_id", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], name=op.f("audit_logs_pharmacy_id_fkey")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("audit_logs_user_id_fkey")),
        sa.PrimaryKeyConstraint("id", name=op.f("audit_logs_pkey")),
    )
    op.create_index("audit_logs_pharmacy", "audit_logs", ["pharmacy_id", "created_at"], unique=False)
    op.create_table(
        "pharmacy_branches",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("pharmacy_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["pharmacy_id"], ["pharmacies.id"], name=op.f("pharmacy_branches_pharmacy_id_fkey")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pharmacy_branches_pkey")),
        sa.UniqueConstraint("id", "pharmacy_id", name=op.f("pharmacy_branches_id_pharmacy_id_key")),
        sa.UniqueConstraint("pharmacy_id", "name", name=op.f("pharmacy_branches_pharmacy_id_name_key")),
    )
    op.create_table(
        "pharmacy_members",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("pharmacy_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.Text(), server_default="invited", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('invited', 'active', 'removed')", name=op.f("pharmacy_members_status_check")
        ),
        sa.ForeignKeyConstraint(
            ["pharmacy_id"], ["pharmacies.id"], name=op.f("pharmacy_members_pharmacy_id_fkey")
        ),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("pharmacy_members_role_id_fkey")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("pharmacy_members_user_id_fkey")),
        sa.PrimaryKeyConstraint("id", name=op.f("pharmacy_members_pkey")),
        sa.UniqueConstraint("id", "pharmacy_id", name=op.f("pharmacy_members_id_pharmacy_id_key")),
        sa.UniqueConstraint("pharmacy_id", "user_id", name=op.f("pharmacy_members_pharmacy_id_user_id_key")),
    )
    op.create_index("pharmacy_members_user", "pharmacy_members", ["user_id"], unique=False)
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.Column("permission_id", sa.BigInteger(), nullable=False),
        sa.Column("needs_owner_ok", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(
            ["permission_id"], ["permissions.id"], name=op.f("role_permissions_permission_id_fkey")
        ),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("role_permissions_role_id_fkey")),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name=op.f("role_permissions_pkey")),
    )
    op.create_table(
        "uploaded_documents",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("uploaded_by", sa.BigInteger(), nullable=False),
        sa.Column("pharmacy_id", sa.BigInteger(), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("original_name", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "kind IN ('photo', 'invoice', 'import')", name=op.f("uploaded_documents_kind_check")
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("uploaded_documents_size_bytes_check")),
        sa.ForeignKeyConstraint(
            ["pharmacy_id"], ["pharmacies.id"], name=op.f("uploaded_documents_pharmacy_id_fkey")
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], name=op.f("uploaded_documents_uploaded_by_fkey")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("uploaded_documents_pkey")),
        sa.UniqueConstraint("file_path", name=op.f("uploaded_documents_file_path_key")),
    )
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "last_used_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("user_sessions_user_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("user_sessions_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("user_sessions_token_hash_key")),
    )
    op.create_index("user_sessions_user", "user_sessions", ["user_id"], unique=False)
    op.create_table(
        "user_settings",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("timezone", sa.Text(), server_default="Asia/Dhaka", nullable=False),
        sa.Column(
            "expiry_notice_days",
            postgresql.ARRAY(sa.Integer()),
            server_default="{90,60,30,7}",
            nullable=False,
        ),
        sa.Column("expiry_notices_on", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("reminder_notices_on", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("user_settings_user_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("user_settings_pkey")),
    )
    op.create_table(
        "user_tokens",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')", name=op.f("user_tokens_purpose_check")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("user_tokens_user_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("user_tokens_pkey")),
        sa.UniqueConstraint("token_hash", name=op.f("user_tokens_token_hash_key")),
    )
    op.create_index("user_tokens_user", "user_tokens", ["user_id"], unique=False)
    op.create_table(
        "member_branches",
        sa.Column("member_id", sa.BigInteger(), nullable=False),
        sa.Column("branch_id", sa.BigInteger(), nullable=False),
        sa.Column("pharmacy_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id", "pharmacy_id"],
            ["pharmacy_branches.id", "pharmacy_branches.pharmacy_id"],
            name=op.f("member_branches_branch_id_pharmacy_id_fkey"),
        ),
        sa.ForeignKeyConstraint(
            ["member_id", "pharmacy_id"],
            ["pharmacy_members.id", "pharmacy_members.pharmacy_id"],
            name=op.f("member_branches_member_id_pharmacy_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("member_id", "branch_id", name=op.f("member_branches_pkey")),
    )
    op.create_table(
        "member_permissions",
        sa.Column("member_id", sa.BigInteger(), nullable=False),
        sa.Column("permission_id", sa.BigInteger(), nullable=False),
        sa.Column("granted_by", sa.BigInteger(), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["granted_by"], ["users.id"], name=op.f("member_permissions_granted_by_fkey")
        ),
        sa.ForeignKeyConstraint(
            ["member_id"],
            ["pharmacy_members.id"],
            name=op.f("member_permissions_member_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"], ["permissions.id"], name=op.f("member_permissions_permission_id_fkey")
        ),
        sa.PrimaryKeyConstraint("member_id", "permission_id", name=op.f("member_permissions_pkey")),
    )
    op.create_table(
        "user_profiles",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("photo_id", sa.BigInteger(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["photo_id"],
            ["uploaded_documents.id"],
            name=op.f("user_profiles_photo_id_fkey"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("user_profiles_user_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("user_profiles_pkey")),
    )


def downgrade() -> None:
    op.drop_table("user_profiles")
    op.drop_table("member_permissions")
    op.drop_table("member_branches")
    op.drop_index("user_tokens_user", table_name="user_tokens")
    op.drop_table("user_tokens")
    op.drop_table("user_settings")
    op.drop_index("user_sessions_user", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("uploaded_documents")
    op.drop_table("role_permissions")
    op.drop_index("pharmacy_members_user", table_name="pharmacy_members")
    op.drop_table("pharmacy_members")
    op.drop_table("pharmacy_branches")
    op.drop_index("audit_logs_pharmacy", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("users_email_unique", table_name="users")
    op.drop_table("users")
    op.drop_table("roles")
    op.drop_table("pharmacies")
    op.drop_table("permissions")
