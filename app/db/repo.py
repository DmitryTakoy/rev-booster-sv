from __future__ import annotations

from typing import Any

from sqlalchemy import and_, delete, select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Controller,
    ReportLog,
    Sale,
    SmartvendAuth,
    User,
    UserController,
    UserSettings,
)


class Repo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Users ───────────────────────────────────────────────────────────

    async def get_or_create_user(self, telegram_id: int) -> User:
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            user = User(telegram_id=telegram_id)
            self.session.add(user)
            await self.session.flush()
        return user

    # ── Auth ────────────────────────────────────────────────────────────

    async def save_auth(self, user_id: int, org_key: str) -> SmartvendAuth:
        stmt = select(SmartvendAuth).where(SmartvendAuth.user_id == user_id)
        result = await self.session.execute(stmt)
        auth = result.scalar_one_or_none()
        if auth is None:
            auth = SmartvendAuth(user_id=user_id, organization_key=org_key)
            self.session.add(auth)
        else:
            auth.organization_key = org_key
        await self.session.flush()
        return auth

    async def get_auth(self, user_id: int) -> SmartvendAuth | None:
        stmt = select(SmartvendAuth).where(SmartvendAuth.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # ── Controllers ─────────────────────────────────────────────────────

    async def upsert_controllers(self, controllers: list[dict[str, Any]]) -> None:
        for c in controllers:
            existing = await self.session.get(Controller, c["id"])
            if existing is None:
                ctrl = Controller(
                    id=c["id"],
                    serial_number=c.get("serialNumber", ""),
                    human_name=c.get("humanName", ""),
                    timezone=c.get("controllerTimezone", "Europe/Moscow"),
                )
                self.session.add(ctrl)
            else:
                existing.serial_number = c.get("serialNumber", existing.serial_number)
                existing.human_name = c.get("humanName", existing.human_name)
                tz = c.get("controllerTimezone")
                if tz:
                    existing.timezone = tz
        await self.session.flush()

    async def get_controller(self, controller_id: str) -> Controller | None:
        return await self.session.get(Controller, controller_id)

    # ── User Controllers ───────────────────────────────────────────────

    async def set_active_controller(self, user_id: int, controller_id: str) -> None:
        stmt = (
            update(UserController)
            .where(UserController.user_id == user_id)
            .values(is_active=False)
        )
        await self.session.execute(stmt)

        stmt2 = select(UserController).where(
            and_(
                UserController.user_id == user_id,
                UserController.controller_id == controller_id,
            )
        )
        result = await self.session.execute(stmt2)
        uc = result.scalar_one_or_none()
        if uc is None:
            uc = UserController(
                user_id=user_id, controller_id=controller_id, is_active=True
            )
            self.session.add(uc)
        else:
            uc.is_active = True
        await self.session.flush()

    async def get_active_controller(
        self, user_id: int
    ) -> tuple[UserController, Controller] | None:
        stmt = (
            select(UserController, Controller)
            .join(Controller, UserController.controller_id == Controller.id)
            .where(
                and_(
                    UserController.user_id == user_id,
                    UserController.is_active.is_(True),
                )
            )
        )
        result = await self.session.execute(stmt)
        row = result.first()
        if row is None:
            return None
        return row.tuple()

    # ── Settings ────────────────────────────────────────────────────────

    async def get_or_create_settings(self, user_id: int) -> UserSettings:
        stmt = select(UserSettings).where(UserSettings.user_id == user_id)
        result = await self.session.execute(stmt)
        s = result.scalar_one_or_none()
        if s is None:
            s = UserSettings(user_id=user_id)
            self.session.add(s)
            await self.session.flush()
        return s

    async def update_settings(self, user_id: int, **kwargs: Any) -> UserSettings:
        s = await self.get_or_create_settings(user_id)
        for k, v in kwargs.items():
            if hasattr(s, k):
                setattr(s, k, v)
        await self.session.flush()
        return s

    # ── Sales ───────────────────────────────────────────────────────────

    async def upsert_sales(self, sales: list[dict[str, Any]]) -> int:
        if not sales:
            return 0
        batch_size = 500
        total = 0
        for i in range(0, len(sales), batch_size):
            batch = sales[i : i + batch_size]
            stmt = sqlite_insert(Sale).values(batch)
            update_cols = {
                c.name: getattr(stmt.excluded, c.name)
                for c in Sale.__table__.columns
                if c.name != "sale_id"
            }
            stmt = stmt.on_conflict_do_update(
                index_elements=["sale_id"], set_=update_cols
            )
            await self.session.execute(stmt)
            total += len(batch)
        await self.session.flush()
        return total

    async def get_sales(
        self, controller_id: str, from_ts: int, to_ts: int
    ) -> list[Sale]:
        stmt = (
            select(Sale)
            .where(
                and_(
                    Sale.controller_id == controller_id,
                    Sale.created_at >= from_ts,
                    Sale.created_at <= to_ts,
                )
            )
            .order_by(Sale.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ── Reports ─────────────────────────────────────────────────────────

    async def save_report(self, **kwargs: Any) -> ReportLog:
        report = ReportLog(**kwargs)
        self.session.add(report)
        await self.session.flush()
        return report

    async def get_report(self, report_id: int) -> ReportLog | None:
        return await self.session.get(ReportLog, report_id)

    async def get_latest_report(
        self, user_id: int, controller_id: str, report_type: str
    ) -> ReportLog | None:
        stmt = (
            select(ReportLog)
            .where(
                and_(
                    ReportLog.user_id == user_id,
                    ReportLog.controller_id == controller_id,
                    ReportLog.type == report_type,
                )
            )
            .order_by(ReportLog.sent_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_report_feedback(
        self, report_id: int, feedback: str, text: str | None = None
    ) -> None:
        stmt = (
            update(ReportLog)
            .where(ReportLog.id == report_id)
            .values(feedback=feedback, feedback_text=text)
        )
        await self.session.execute(stmt)
        await self.session.flush()

    # ── Scheduler queries ───────────────────────────────────────────────

    async def get_users_for_daily(
        self,
    ) -> list[tuple[User, UserController, Controller, SmartvendAuth, UserSettings | None]]:
        stmt = (
            select(User, UserController, Controller, SmartvendAuth, UserSettings)
            .join(UserController, User.id == UserController.user_id)
            .join(Controller, UserController.controller_id == Controller.id)
            .join(SmartvendAuth, User.id == SmartvendAuth.user_id)
            .outerjoin(UserSettings, User.id == UserSettings.user_id)
            .where(UserController.is_active.is_(True))
        )
        result = await self.session.execute(stmt)
        return [row.tuple() for row in result.all()]

    # ── Delete user data ───────────────────────────────────────────────

    async def delete_user_data(self, user_id: int) -> None:
        await self.session.execute(
            delete(ReportLog).where(ReportLog.user_id == user_id)
        )
        await self.session.execute(
            delete(UserSettings).where(UserSettings.user_id == user_id)
        )
        await self.session.execute(
            delete(UserController).where(UserController.user_id == user_id)
        )
        await self.session.execute(
            delete(SmartvendAuth).where(SmartvendAuth.user_id == user_id)
        )
        await self.session.execute(
            delete(User).where(User.id == user_id)
        )
        await self.session.flush()
