"""
Application DTO untuk Change Password Use Case
"""

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class ChangePasswordInput:
    """Input untuk ChangePasswordUseCase."""

    user_id: uuid.UUID
    current_password: str
    new_password: str
