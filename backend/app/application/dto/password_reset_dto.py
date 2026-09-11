"""
Application DTOs untuk Password Reset Use Cases
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RequestPasswordResetInput:
    """Input untuk RequestPasswordResetUseCase."""

    email: str


@dataclass(frozen=True)
class ResetPasswordInput:
    """Input untuk ResetPasswordUseCase."""

    reset_token: str
    new_password: str
