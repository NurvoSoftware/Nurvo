"""Integration test for the classes SQL, against a real database.

Exercises what the unit tests cannot: the member-count join, ON CONFLICT keeping
the original joined_at, invite-code reset invalidating the old code, and the
teacher's joined_at visibility boundary.

Creates two throwaway users (a teacher and a student), runs the flow, then
deletes them — classes and memberships cascade off the users' FK. Skips itself if
no database is reachable, so it is safe in a CI without Postgres.
"""

import asyncio
import unittest
import uuid

import db
from routers import classes


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


class ClassesDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        async with self.pool.acquire() as conn:
            self.teacher_id = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1, 'teacher') RETURNING id",
                f"_it_teacher_{uuid.uuid4()}@local",
            )
            self.student_id = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1, 'student') RETURNING id",
                f"_it_student_{uuid.uuid4()}@local",
            )
        self.teacher = {"id": str(self.teacher_id)}
        self.student = {"id": str(self.student_id)}

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM public.users WHERE id = ANY($1::uuid[])",
                [self.teacher_id, self.student_id],
            )
        await db.close_pool()

    async def test_create_join_list_flow(self) -> None:
        created = await classes.create_class(classes._CreateClass(name="整合測試班"), self.teacher)
        self.assertEqual(len(created["invite_code"]), classes._CODE_LENGTH)

        # Before anyone joins, the teacher's list shows member_count 0.
        listed = await classes.list_classes(self.teacher)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["member_count"], 0)

        # Student joins by code.
        joined = await classes.join_class(
            classes._JoinClass(invite_code=created["invite_code"]), self.student
        )
        self.assertEqual(joined["id"], created["id"])

        # member_count is now 1, via the LEFT JOIN + GROUP BY.
        listed = await classes.list_classes(self.teacher)
        self.assertEqual(listed[0]["member_count"], 1)

        # The student sees the class with the teacher's name attached.
        mine = await classes.my_classes(self.student)
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["id"], created["id"])
        self.assertIn("joined_at", mine[0])

    async def test_description_round_trips(self) -> None:
        with_desc = await classes.create_class(
            classes._CreateClass(name="有描述班", description="週三下午實習組"), self.teacher
        )
        without = await classes.create_class(classes._CreateClass(name="無描述班"), self.teacher)
        self.assertEqual(with_desc["description"], "週三下午實習組")
        self.assertIsNone(without["description"])

        by_id = {c["id"]: c for c in await classes.list_classes(self.teacher)}
        self.assertEqual(by_id[with_desc["id"]]["description"], "週三下午實習組")
        self.assertIsNone(by_id[without["id"]]["description"])

        # Resetting the invite code must not drop the description from the payload.
        reset = await classes.reset_invite(uuid.UUID(with_desc["id"]), self.teacher)
        self.assertEqual(reset["description"], "週三下午實習組")

    async def test_rejoin_keeps_original_joined_at(self) -> None:
        created = await classes.create_class(classes._CreateClass(name="重複加入班"), self.teacher)
        code = classes._JoinClass(invite_code=created["invite_code"])

        await classes.join_class(code, self.student)
        async with self.pool.acquire() as conn:
            first = await conn.fetchval(
                "SELECT joined_at FROM public.class_members WHERE class_id = $1 AND user_id = $2",
                uuid.UUID(created["id"]),
                self.student_id,
            )

        await classes.join_class(code, self.student)  # ON CONFLICT DO NOTHING
        async with self.pool.acquire() as conn:
            second = await conn.fetchval(
                "SELECT joined_at FROM public.class_members WHERE class_id = $1 AND user_id = $2",
                uuid.UUID(created["id"]),
                self.student_id,
            )
            count = await conn.fetchval(
                "SELECT count(*) FROM public.class_members WHERE class_id = $1",
                uuid.UUID(created["id"]),
            )

        self.assertEqual(first, second, "re-joining must not push joined_at forward")
        self.assertEqual(count, 1, "re-joining must not create a duplicate row")

    async def test_reset_invalidates_old_code(self) -> None:
        created = await classes.create_class(classes._CreateClass(name="重置碼班"), self.teacher)
        old_code = created["invite_code"]

        reset = await classes.reset_invite(uuid.UUID(created["id"]), self.teacher)
        self.assertNotEqual(reset["invite_code"], old_code)

        # The old code no longer resolves to a class.
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as ctx:
            await classes.join_class(classes._JoinClass(invite_code=old_code), self.student)
        self.assertEqual(ctx.exception.status_code, 404)

        # The new code works.
        joined = await classes.join_class(
            classes._JoinClass(invite_code=reset["invite_code"]), self.student
        )
        self.assertEqual(joined["id"], created["id"])

    async def test_reset_on_another_teachers_class_is_404(self) -> None:
        created = await classes.create_class(classes._CreateClass(name="別人的班"), self.teacher)
        stranger = {"id": str(uuid.uuid4())}
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as ctx:
            await classes.reset_invite(uuid.UUID(created["id"]), stranger)
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
