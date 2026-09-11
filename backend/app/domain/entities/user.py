"""
Domain Entity: User
"""

import uuid
from datetime import datetime, timezone

from app.domain.value_objects.email import Email


class User:
    """Merepresentasikan seorang pengguna terdaftar di sistem QuantEdge."""

    def __init__(
        self,
        id: uuid.UUID,
        email: Email,
        hashed_password: str,
        full_name: str,
        is_active: bool,
        created_at: datetime,
    ) -> None:
        self.id = id
        self.email = email
        self.hashed_password = hashed_password
        self.full_name = full_name
        self.is_active = is_active
        self.created_at = created_at

    @staticmethod
    def create_new(email: Email, hashed_password: str, full_name: str) -> "User":
        return User(
            id=uuid.uuid4(),
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )

    def deactivate(self) -> None:
        self.is_active = False
