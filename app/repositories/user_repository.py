import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_google_id(self, google_id: str) -> User | None:
        result = await self.db.execute(select(User).where(User.google_id == google_id))
        return result.scalar_one_or_none()

    async def create(
        self,
        email: str,
        google_id: str | None = None,
        name: str | None = None,
        picture_url: str | None = None,
    ) -> User:
        user = User(
            email=email,
            google_id=google_id,
            name=name,
            picture_url=picture_url,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def upsert_from_google(
        self,
        google_id: str,
        email: str,
        name: str | None,
        picture_url: str | None,
    ) -> User:
        """Create or update user on Google OAuth login."""
        user = await self.get_by_google_id(google_id)
        if user is None:
            user = await self.get_by_email(email)
        if user is None:
            user = await self.create(
                email=email,
                google_id=google_id,
                name=name,
                picture_url=picture_url,
            )
        else:
            user.google_id = google_id
            user.name = name
            user.picture_url = picture_url
        await self.db.flush()
        return user

    async def list_all(self, offset: int = 0, limit: int = 50) -> list[User]:
        result = await self.db.execute(select(User).offset(offset).limit(limit))
        return list(result.scalars().all())
