"""Admin service: dashboard analytics, user/booking listing, rate config, audit logs."""
import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.database import execute, fetch_all, fetch_one
from app.services.booking_service import booking_service
from app.models.booking import BookingStatus


class AdminService:
    """Read and write operations used by admin endpoints."""

    async def get_dashboard(self) -> Dict[str, Any]:
        """Return system analytics for the admin dashboard."""
        role_rows = await fetch_all("SELECT role, COUNT(*) AS count FROM users GROUP BY role")
        users_by_role = {row["role"]: int(row["count"]) for row in role_rows}

        status_rows = await fetch_all("SELECT status, COUNT(*) AS count FROM bookings GROUP BY status")
        bookings_by_status = {row["status"]: int(row["count"]) for row in status_rows}

        online = await fetch_one(
            "SELECT COUNT(*) AS count FROM drivers WHERE is_online = TRUE"
        )
        revenue = await fetch_one(
            "SELECT COALESCE(SUM(fare_estimate), 0) AS total FROM bookings WHERE status = 'completed'"
        )
        active = await fetch_one(
            "SELECT COUNT(*) AS count FROM bookings WHERE status IN ('requested', 'accepted', 'en_route')"
        )
        open_disputes = await fetch_one(
            "SELECT COUNT(*) AS count FROM disputes WHERE status = 'open'"
        )

        return {
            "users": {
                "total": sum(users_by_role.values()),
                "by_role": users_by_role,
            },
            "drivers_online": int(online["count"]) if online else 0,
            "bookings": {
                "total": sum(bookings_by_status.values()),
                "by_status": bookings_by_status,
                "active": int(active["count"]) if active else 0,
            },
            "total_revenue": float(revenue["total"]) if revenue else 0.0,
            "open_disputes": int(open_disputes["count"]) if open_disputes else 0,
        }

    async def list_users(
        self,
        role: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """List users with optional role filter."""
        if page < 1:
            page = 1
        if limit < 1 or limit > 100:
            limit = 20
        offset = (page - 1) * limit

        query = (
            "SELECT id, phone, email, full_name, role, department_id, is_active, "
            "is_verified, created_at, last_login_at FROM users"
        )
        count_query = "SELECT COUNT(*) AS total FROM users"
        params: List[Any] = []

        if role:
            query += " WHERE role = %s"
            count_query += " WHERE role = %s"
            params.append(role)

        query += " ORDER BY created_at DESC LIMIT %s OFFSET %s"

        total_row = await fetch_one(count_query, tuple(params))
        rows = await fetch_all(query, tuple(params + [limit, offset]))

        users = [
            {
                "id": row["id"],
                "phone": row["phone"],
                "email": row["email"],
                "full_name": row["full_name"],
                "role": row["role"],
                "department_id": row["department_id"],
                "is_active": bool(row["is_active"]),
                "is_verified": bool(row["is_verified"]),
                "created_at": row["created_at"],
                "last_login_at": row["last_login_at"],
            }
            for row in rows
        ]
        return {"users": users, "total": int(total_row["total"]) if total_row else 0}

    async def list_bookings(
        self,
        status_filter: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """List all bookings with optional status filter."""
        if page < 1:
            page = 1
        if limit < 1 or limit > 100:
            limit = 20
        offset = (page - 1) * limit

        query = "SELECT * FROM bookings"
        count_query = "SELECT COUNT(*) AS total FROM bookings"
        params: List[Any] = []

        if status_filter:
            query += " WHERE status = %s"
            count_query += " WHERE status = %s"
            params.append(status_filter)

        query += " ORDER BY requested_at DESC LIMIT %s OFFSET %s"

        total_row = await fetch_one(count_query, tuple(params))
        rows = await fetch_all(query, tuple(params + [limit, offset]))

        bookings = [booking_service._row_to_booking(row) for row in rows]
        return {
            "bookings": bookings,
            "total": int(total_row["total"]) if total_row else 0,
        }

    async def update_rates(
        self,
        actor_id: str,
        category_id: Optional[str] = None,
        category_name: Optional[str] = None,
        base_fare: Optional[Decimal] = None,
        per_km_rate: Optional[Decimal] = None,
        waiting_charge_per_min: Optional[Decimal] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update category fares and the global waiting charge."""
        category = None
        if category_id:
            category = await fetch_one("SELECT * FROM categories WHERE id = %s", (category_id,))
        elif category_name:
            category = await fetch_one("SELECT * FROM categories WHERE name = %s", (category_name,))

        if (category_id or category_name) and not category:
            return None

        updated_category = None
        if category and (base_fare is not None or per_km_rate is not None):
            updates: List[str] = []
            params: List[Any] = []
            if base_fare is not None:
                updates.append("base_fare = %s")
                params.append(base_fare)
            if per_km_rate is not None:
                updates.append("per_km_rate = %s")
                params.append(per_km_rate)
            params.append(category["id"])
            await execute(
                f"UPDATE categories SET {', '.join(updates)} WHERE id = %s",
                tuple(params),
            )
            updated_category = await fetch_one("SELECT * FROM categories WHERE id = %s", (category["id"],))
            await self.log_audit(
                actor_id, "update_category_rates", "category", category["id"],
                old_values={"base_fare": str(category["base_fare"]), "per_km_rate": str(category["per_km_rate"])},
                new_values={"base_fare": str(updated_category["base_fare"]), "per_km_rate": str(updated_category["per_km_rate"])},
            )

        if waiting_charge_per_min is not None:
            old_setting = await fetch_one(
                "SELECT setting_value FROM app_settings WHERE setting_key = 'waiting_charge_per_min'"
            )
            await execute(
                """
                INSERT INTO app_settings (setting_key, setting_value, updated_at)
                VALUES ('waiting_charge_per_min', %s, %s)
                ON DUPLICATE KEY UPDATE setting_value = %s, updated_at = %s
                """,
                (str(waiting_charge_per_min), datetime.utcnow(), str(waiting_charge_per_min), datetime.utcnow()),
            )
            await self.log_audit(
                actor_id, "update_waiting_charge", "app_settings", "waiting_charge_per_min",
                old_values={"waiting_charge_per_min": old_setting["setting_value"] if old_setting else None},
                new_values={"waiting_charge_per_min": str(waiting_charge_per_min)},
            )

        current_waiting = await fetch_one(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'waiting_charge_per_min'"
        )
        return {
            "category": updated_category,
            "waiting_charge_per_min": float(current_waiting["setting_value"]) if current_waiting else None,
        }

    async def log_audit(
        self,
        actor_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None,
    ) -> None:
        """Write an immutable audit log row."""
        await execute(
            """
            INSERT INTO audit_logs (id, actor_id, action, entity_type, entity_id, old_values, new_values, created_at)
            VALUES (UUID(), %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                actor_id,
                action,
                entity_type,
                entity_id,
                json.dumps(old_values) if old_values is not None else None,
                json.dumps(new_values) if new_values is not None else None,
                datetime.utcnow(),
            ),
        )


admin_service = AdminService()
