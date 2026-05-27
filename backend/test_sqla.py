from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import JSON, String

class Base(DeclarativeBase):
    pass

class Parent(Base):
    __tablename__ = "parent"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    data: Mapped[list] = mapped_column(JSON, nullable=False)

print("Import successful")
