"""Category service for managing item categories and fares."""
from typing import Optional, List
from decimal import Decimal
from datetime import datetime

from app.database import db_manager, execute, fetch_one, fetch_all
from app.models.category import CategoryCreate, CategoryUpdate, CategoryResponse, VehicleType


class CategoryService:
    """Handles category CRUD operations and fare lookups."""

    async def create_category(self, category: CategoryCreate) -> CategoryResponse:
        """Create a new category."""
        category_id = self._generate_uuid()
        await execute(
            """
            INSERT INTO categories (id, name, description, vehicle_type, base_fare, per_km_rate, is_active, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                category_id,
                category.name,
                category.description,
                category.vehicle_type.value,
                category.base_fare,
                category.per_km_rate,
                category.is_active,
                datetime.utcnow()
            )
        )
        return await self.get_category(category_id)

    async def get_category(self, category_id: str) -> Optional[CategoryResponse]:
        """Get category by ID."""
        row = await fetch_one("SELECT * FROM categories WHERE id = %s", (category_id,))
        if not row:
            return None
        return self._row_to_category(row)

    async def get_category_by_name(self, name: str) -> Optional[CategoryResponse]:
        """Get category by name."""
        row = await fetch_one("SELECT * FROM categories WHERE name = %s", (name,))
        if not row:
            return None
        return self._row_to_category(row)

    async def list_categories(self, active_only: bool = True) -> List[CategoryResponse]:
        """List all categories."""
        query = "SELECT * FROM categories"
        params = ()
        if active_only:
            query += " WHERE is_active = TRUE"
        query += " ORDER BY name"

        rows = await fetch_all(query, params)
        return [self._row_to_category(row) for row in rows]

    async def update_category(self, category_id: str, update: CategoryUpdate) -> Optional[CategoryResponse]:
        """Update category details."""
        updates = []
        params = []

        if update.description is not None:
            updates.append("description = %s")
            params.append(update.description)
        if update.vehicle_type is not None:
            updates.append("vehicle_type = %s")
            params.append(update.vehicle_type.value)
        if update.base_fare is not None:
            updates.append("base_fare = %s")
            params.append(update.base_fare)
        if update.per_km_rate is not None:
            updates.append("per_km_rate = %s")
            params.append(update.per_km_rate)
        if update.is_active is not None:
            updates.append("is_active = %s")
            params.append(update.is_active)

        if not updates:
            return await self.get_category(category_id)

        params.append(category_id)
        query = f"UPDATE categories SET {', '.join(updates)} WHERE id = %s"
        await execute(query, tuple(params))
        return await self.get_category(category_id)

    async def delete_category(self, category_id: str) -> bool:
        """Delete a category (soft delete by setting inactive)."""
        result = await execute(
            "UPDATE categories SET is_active = FALSE WHERE id = %s",
            (category_id,)
        )
        return result > 0

    async def get_fare_rates(self, category_id: str) -> Optional[dict]:
        """Get base fare and per-km rate for a category."""
        row = await fetch_one(
            "SELECT base_fare, per_km_rate, vehicle_type FROM categories WHERE id = %s AND is_active = TRUE",
            (category_id,)
        )
        if not row:
            return None
        return {
            "base_fare": row["base_fare"],
            "per_km_rate": row["per_km_rate"],
            "vehicle_type": row["vehicle_type"]
        }

    async def seed_default_categories(self) -> List[CategoryResponse]:
        """Seed default categories if they don't exist."""
        defaults = [
            {
                "id": "cat-furniture",
                "name": "furniture",
                "description": "Furniture items like chairs, tables, beds",
                "vehicle_type": VehicleType.THREE_WHEELER.value,
                "base_fare": Decimal("3.00"),
                "per_km_rate": Decimal("1.50"),
            },
            {
                "id": "cat-appliance",
                "name": "appliance",
                "description": "Appliances like refrigerators, washing machines",
                "vehicle_type": VehicleType.FOUR_WHEELER.value,
                "base_fare": Decimal("5.00"),
                "per_km_rate": Decimal("2.00"),
            },
            {
                "id": "cat-bulk",
                "name": "bulk",
                "description": "Bulk items, construction materials",
                "vehicle_type": VehicleType.FOUR_WHEELER.value,
                "base_fare": Decimal("8.00"),
                "per_km_rate": Decimal("2.50"),
            },
            {
                "id": "cat-general",
                "name": "general",
                "description": "General cargo, boxes, packages",
                "vehicle_type": VehicleType.THREE_WHEELER.value,
                "base_fare": Decimal("2.00"),
                "per_km_rate": Decimal("1.25"),
            },
        ]

        created = []
        for cat in defaults:
            existing = await fetch_one("SELECT id FROM categories WHERE name = %s", (cat["name"],))
            if not existing:
                await execute(
                    """
                    INSERT INTO categories (id, name, description, vehicle_type, base_fare, per_km_rate, is_active, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        cat["id"],
                        cat["name"],
                        cat["description"],
                        cat["vehicle_type"],
                        cat["base_fare"],
                        cat["per_km_rate"],
                        True,
                        datetime.utcnow()
                    )
                )
                created.append(await self.get_category(cat["id"]))

        return created

    def _row_to_category(self, row: dict) -> CategoryResponse:
        """Convert database row to CategoryResponse."""
        return CategoryResponse(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            vehicle_type=VehicleType(row["vehicle_type"]),
            base_fare=row["base_fare"],
            per_km_rate=row["per_km_rate"],
            is_active=row["is_active"],
            created_at=row["created_at"]
        )

    def _generate_uuid(self) -> str:
        """Generate a UUID-like string."""
        import uuid
        return str(uuid.uuid4())


# Global instance
category_service = CategoryService()