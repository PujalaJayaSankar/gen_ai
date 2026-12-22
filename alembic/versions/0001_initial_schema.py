"""Initial schema for the Cargo Transportation API.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-21
"""
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


TABLES = {
    "users": """
        CREATE TABLE IF NOT EXISTS users (
            id CHAR(36) PRIMARY KEY,
            phone VARCHAR(20) NOT NULL UNIQUE,
            email VARCHAR(255) NULL,
            full_name VARCHAR(100) NOT NULL,
            role ENUM('rider', 'driver', 'admin', 'dept_admin') NOT NULL DEFAULT 'rider',
            department_id CHAR(36) NULL,
            password_hash VARCHAR(255) NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            is_verified BOOLEAN NOT NULL DEFAULT FALSE,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_login_at DATETIME NULL,
            INDEX idx_users_role (role)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "otp_codes": """
        CREATE TABLE IF NOT EXISTS otp_codes (
            phone VARCHAR(20) PRIMARY KEY,
            secret VARCHAR(64) NOT NULL,
            otp_code VARCHAR(8) NOT NULL,
            expires_at DATETIME NOT NULL,
            attempts INT NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "otp_requests": """
        CREATE TABLE IF NOT EXISTS otp_requests (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            phone VARCHAR(20) NOT NULL,
            requested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_otp_requests_phone_time (phone, requested_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "categories": """
        CREATE TABLE IF NOT EXISTS categories (
            id VARCHAR(36) PRIMARY KEY,
            name VARCHAR(30) NOT NULL UNIQUE,
            description TEXT NULL,
            vehicle_type ENUM('3-wheeler', '4-wheeler') NOT NULL,
            base_fare DECIMAL(10, 2) NOT NULL,
            per_km_rate DECIMAL(10, 2) NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "drivers": """
        CREATE TABLE IF NOT EXISTS drivers (
            id VARCHAR(36) PRIMARY KEY,
            user_id VARCHAR(36) NOT NULL UNIQUE,
            license_number VARCHAR(50) NOT NULL,
            vehicle_number VARCHAR(20) NOT NULL,
            vehicle_type ENUM('3-wheeler', '4-wheeler') NOT NULL,
            capacity_kg DECIMAL(10, 2) NOT NULL,
            rating DECIMAL(3, 2) NOT NULL DEFAULT 0.00,
            is_online BOOLEAN NOT NULL DEFAULT FALSE,
            current_location_lat DECIMAL(10, 7) NULL,
            current_location_lon DECIMAL(10, 7) NULL,
            last_seen_at DATETIME NULL,
            background_check_status ENUM('pending', 'verified', 'rejected') NOT NULL DEFAULT 'pending',
            vehicle_inspection_status ENUM('pending', 'passed', 'failed') NOT NULL DEFAULT 'pending',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_drivers_online (is_online, vehicle_type),
            CONSTRAINT fk_drivers_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "vehicles": """
        CREATE TABLE IF NOT EXISTS vehicles (
            id VARCHAR(36) PRIMARY KEY,
            driver_id VARCHAR(36) NOT NULL,
            vehicle_type ENUM('3-wheeler', '4-wheeler') NOT NULL,
            capacity_kg DECIMAL(10, 2) NOT NULL,
            fuel_type ENUM('petrol', 'diesel', 'electric') NOT NULL,
            status ENUM('available', 'in_service', 'maintenance', 'retired') NOT NULL DEFAULT 'available',
            current_location_lat DECIMAL(10, 7) NULL,
            current_location_lon DECIMAL(10, 7) NULL,
            last_location_update DATETIME NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_vehicles_driver (driver_id),
            CONSTRAINT fk_vehicles_driver FOREIGN KEY (driver_id) REFERENCES drivers (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "bookings": """
        CREATE TABLE IF NOT EXISTS bookings (
            id VARCHAR(36) PRIMARY KEY,
            rider_id VARCHAR(36) NOT NULL,
            driver_id VARCHAR(36) NULL,
            vehicle_id VARCHAR(36) NULL,
            item_category_id VARCHAR(36) NOT NULL,
            pickup_location_lat DECIMAL(10, 7) NOT NULL,
            pickup_location_lon DECIMAL(10, 7) NOT NULL,
            drop_off_location_lat DECIMAL(10, 7) NOT NULL,
            drop_off_location_lon DECIMAL(10, 7) NOT NULL,
            distance_km DECIMAL(10, 2) NOT NULL,
            base_fare DECIMAL(10, 2) NOT NULL,
            per_km_rate DECIMAL(10, 2) NOT NULL,
            waiting_charge DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
            fare_estimate DECIMAL(10, 2) NOT NULL,
            status ENUM('requested', 'accepted', 'en_route', 'completed', 'cancelled', 'in_review')
                NOT NULL DEFAULT 'requested',
            requested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            accepted_at DATETIME NULL,
            en_route_at DATETIME NULL,
            completed_at DATETIME NULL,
            cancelled_at DATETIME NULL,
            cancellation_reason VARCHAR(50) NULL,
            refund_amount DECIMAL(10, 2) NULL,
            trip_hash VARCHAR(64) NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_bookings_rider (rider_id, requested_at),
            INDEX idx_bookings_driver (driver_id, status),
            INDEX idx_bookings_status (status),
            CONSTRAINT fk_bookings_rider FOREIGN KEY (rider_id) REFERENCES users (id),
            CONSTRAINT fk_bookings_driver FOREIGN KEY (driver_id) REFERENCES drivers (id) ON DELETE SET NULL,
            CONSTRAINT fk_bookings_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles (id) ON DELETE SET NULL,
            CONSTRAINT fk_bookings_category FOREIGN KEY (item_category_id) REFERENCES categories (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "payments": """
        CREATE TABLE IF NOT EXISTS payments (
            id VARCHAR(36) PRIMARY KEY,
            booking_id VARCHAR(36) NOT NULL,
            amount DECIMAL(10, 2) NOT NULL,
            currency VARCHAR(3) NOT NULL DEFAULT 'INR',
            payment_method ENUM('upi', 'card', 'netbanking', 'wallet') NULL,
            status ENUM('pending', 'processing', 'paid', 'failed', 'refunded', 'partially_refunded')
                NOT NULL DEFAULT 'pending',
            razorpay_order_id VARCHAR(100) NULL,
            razorpay_payment_id VARCHAR(100) NULL,
            razorpay_signature VARCHAR(255) NULL,
            paid_at DATETIME NULL,
            refunded_at DATETIME NULL,
            refund_amount DECIMAL(10, 2) NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_payments_booking (booking_id),
            INDEX idx_payments_order (razorpay_order_id),
            CONSTRAINT fk_payments_booking FOREIGN KEY (booking_id) REFERENCES bookings (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "ratings": """
        CREATE TABLE IF NOT EXISTS ratings (
            id VARCHAR(36) PRIMARY KEY,
            booking_id VARCHAR(36) NOT NULL,
            rider_id VARCHAR(36) NOT NULL,
            driver_id VARCHAR(36) NOT NULL,
            rating TINYINT NOT NULL,
            review TEXT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uq_ratings_booking_rider (booking_id, rider_id),
            INDEX idx_ratings_driver (driver_id),
            CONSTRAINT fk_ratings_booking FOREIGN KEY (booking_id) REFERENCES bookings (id),
            CONSTRAINT fk_ratings_driver FOREIGN KEY (driver_id) REFERENCES drivers (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "disputes": """
        CREATE TABLE IF NOT EXISTS disputes (
            id VARCHAR(36) PRIMARY KEY,
            booking_id VARCHAR(36) NOT NULL,
            raised_by VARCHAR(36) NOT NULL,
            issue_type VARCHAR(30) NOT NULL DEFAULT 'other',
            description TEXT NOT NULL,
            status ENUM('open', 'in_review', 'resolved', 'rejected') NOT NULL DEFAULT 'open',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            resolved_at DATETIME NULL,
            INDEX idx_disputes_booking (booking_id),
            INDEX idx_disputes_status (status),
            CONSTRAINT fk_disputes_booking FOREIGN KEY (booking_id) REFERENCES bookings (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "fcm_tokens": """
        CREATE TABLE IF NOT EXISTS fcm_tokens (
            user_id VARCHAR(36) PRIMARY KEY,
            token TEXT NOT NULL,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            CONSTRAINT fk_fcm_tokens_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "app_settings": """
        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key VARCHAR(64) PRIMARY KEY,
            setting_value VARCHAR(255) NOT NULL,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "audit_logs": """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id CHAR(36) PRIMARY KEY,
            actor_id VARCHAR(36) NULL,
            action VARCHAR(64) NOT NULL,
            entity_type VARCHAR(32) NOT NULL,
            entity_id VARCHAR(64) NULL,
            old_values JSON NULL,
            new_values JSON NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_audit_logs_actor (actor_id),
            INDEX idx_audit_logs_entity (entity_type, entity_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
}

CREATE_ORDER = [
    "users",
    "otp_codes",
    "otp_requests",
    "categories",
    "drivers",
    "vehicles",
    "bookings",
    "payments",
    "ratings",
    "disputes",
    "fcm_tokens",
    "app_settings",
    "audit_logs",
]

DROP_ORDER = [
    "audit_logs",
    "app_settings",
    "fcm_tokens",
    "disputes",
    "ratings",
    "payments",
    "bookings",
    "vehicles",
    "drivers",
    "categories",
    "otp_requests",
    "otp_codes",
    "users",
]


def upgrade() -> None:
    for table in CREATE_ORDER:
        op.execute(TABLES[table])

    # Default waiting charge setting
    op.execute(
        "INSERT IGNORE INTO app_settings (setting_key, setting_value) "
        "VALUES ('waiting_charge_per_min', '0.50')"
    )

    # Seed the 4 MVP categories (PRD section 7.3)
    op.execute(
        "INSERT IGNORE INTO categories (id, name, description, vehicle_type, base_fare, per_km_rate, is_active) VALUES "
        "('cat-furniture', 'furniture', 'Furniture items like chairs, tables, beds', '3-wheeler', 3.00, 1.50, TRUE), "
        "('cat-appliance', 'appliance', 'Appliances like refrigerators, washing machines', '4-wheeler', 5.00, 2.00, TRUE), "
        "('cat-bulk', 'bulk', 'Bulk items, construction materials', '4-wheeler', 8.00, 2.50, TRUE), "
        "('cat-general', 'general', 'General cargo, boxes, packages', '3-wheeler', 2.00, 1.25, TRUE)"
    )


def downgrade() -> None:
    for table in DROP_ORDER:
        op.execute(f"DROP TABLE IF EXISTS {table}")
