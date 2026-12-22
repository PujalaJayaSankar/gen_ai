"""Notification service for FCM push notifications."""
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.config import settings
from app.database import db_manager, execute, fetch_one


class NotificationService:
    """Handles push notifications via Firebase Cloud Messaging."""

    def __init__(self):
        self.firebase_app = None
        self._init_firebase()

    def _init_firebase(self):
        """Initialize Firebase Admin SDK."""
        try:
            import firebase_admin
            from firebase_admin import credentials, messaging

            if settings.FIREBASE_CREDENTIALS_PATH:
                cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
            else:
                # Use default credentials (works on Render/GCP)
                cred = credentials.ApplicationDefault()

            if not firebase_admin._apps:
                self.firebase_app = firebase_admin.initialize_app(cred, {
                    'projectId': settings.FIREBASE_PROJECT_ID
                })
            else:
                self.firebase_app = firebase_admin.get_app()

            self.messaging = messaging
        except Exception as e:
            print(f"Firebase initialization error: {e}")
            self.messaging = None

    async def register_fcm_token(self, user_id: str, fcm_token: str) -> bool:
        """Register or update FCM token for a user."""
        await execute(
            """
            INSERT INTO fcm_tokens (user_id, token, updated_at)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE token = %s, updated_at = %s
            """,
            (user_id, fcm_token, datetime.utcnow(), fcm_token, datetime.utcnow())
        )
        return True

    async def get_fcm_token(self, user_id: str) -> Optional[str]:
        """Get FCM token for a user."""
        row = await fetch_one("SELECT token FROM fcm_tokens WHERE user_id = %s", (user_id,))
        return row["token"] if row else None

    async def send_notification(
        self,
        user_id: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Send push notification to a user."""
        if not self.messaging:
            print("Firebase messaging not initialized")
            return False

        token = await self.get_fcm_token(user_id)
        if not token:
            return False

        try:
            message = self.messaging.Message(
                notification=self.messaging.Notification(
                    title=title,
                    body=body
                ),
                data=data or {},
                token=token
            )
            response = self.messaging.send(message, app=self.firebase_app)
            print(f"Notification sent: {response}")
            return True
        except Exception as e:
            print(f"Notification send error: {e}")
            return False

    async def send_booking_notification(self, driver_id: str, booking: Any) -> bool:
        """Send booking request notification to driver."""
        # Get driver's user_id
        from app.database import fetch_one
        driver = await fetch_one("SELECT user_id FROM drivers WHERE id = %s", (driver_id,))
        if not driver:
            return False

        user_id = driver["user_id"]

        # Get category name
        category = await fetch_one(
            "SELECT name FROM categories WHERE id = %s",
            (booking.item_category_id,)
        )
        category_name = category["name"] if category else "cargo"

        title = "New Booking Request"
        body = f"New {category_name} booking nearby. Tap to view details."
        data = {
            "type": "booking_request",
            "booking_id": booking.id,
            "category": category_name,
            "pickup_lat": str(booking.pickup_location_lat),
            "pickup_lon": str(booking.pickup_location_lon),
            "drop_lat": str(booking.drop_off_location_lat),
            "drop_lon": str(booking.drop_off_location_lon),
            "fare": str(booking.fare_estimate)
        }

        return await self.send_notification(user_id, title, body, data)

    async def send_trip_update(self, user_id: str, booking_id: str, event_type: str, data: dict) -> bool:
        """Send trip status update to rider."""
        event_messages = {
            "driver_accepted": ("Driver Assigned", "Your driver has accepted the booking"),
            "driver_en_route": ("Driver En Route", "Your driver is on the way"),
            "driver_arrived": ("Driver Arrived", "Your driver has arrived at pickup location"),
            "trip_started": ("Trip Started", "Your trip has started"),
            "trip_completed": ("Trip Completed", "Your trip has been completed"),
            "trip_cancelled": ("Trip Cancelled", "Your trip has been cancelled"),
        }

        title, body = event_messages.get(event_type, ("Trip Update", "Your trip status has been updated"))

        notification_data = {
            "type": "trip_update",
            "booking_id": booking_id,
            "event_type": event_type,
            **data
        }

        return await self.send_notification(user_id, title, body, notification_data)

    async def send_emergency_alert(
        self,
        user_id: str,
        booking_id: str,
        location: dict,
        message: str
    ) -> bool:
        """Send emergency alert to contacts."""
        title = "Emergency Alert"
        body = message

        data = {
            "type": "emergency",
            "booking_id": booking_id,
            "latitude": str(location.get("lat", "")),
            "longitude": str(location.get("lon", "")),
            "message": message
        }

        return await self.send_notification(user_id, title, body, data)

    async def send_broadcast(self, topic: str, title: str, body: str, data: dict = None) -> bool:
        """Send broadcast notification to a topic."""
        if not self.messaging:
            return False

        try:
            message = self.messaging.Message(
                notification=self.messaging.Notification(
                    title=title,
                    body=body
                ),
                data=data or {},
                topic=topic
            )
            response = self.messaging.send(message, app=self.firebase_app)
            print(f"Broadcast sent: {response}")
            return True
        except Exception as e:
            print(f"Broadcast error: {e}")
            return False


# Global instance
notification_service = NotificationService()