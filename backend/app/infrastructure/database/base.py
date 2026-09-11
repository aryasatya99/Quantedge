"""
SQLAlchemy Declarative Base

Semua ORM model (seperti UserModel nanti) akan inherit dari Base ini.
Dipisah ke file sendiri (bukan digabung di session.py) supaya Alembic
bisa meng-import Base tanpa perlu ikut meng-import engine/session
(menghindari circular import saat generate migration).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class untuk seluruh ORM model di aplikasi."""
