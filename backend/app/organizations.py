"""Account-bound invitations. Administrative decisions are serialized per space."""

from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.auth import identity, one, limit

router = APIRouter(prefix="/auth")


@router.get("/me")
async def me(request: Request):
    user = await identity(request)
    db = request.app.state.db
    spaces = await db.rows(
        """SELECT s.id,s.name,s.personal,m.role FROM cp_spaces s
        JOIN cp_members m ON m.space=s.id WHERE m.account=%s ORDER BY s.personal DESC,s.name""",
        (user["id"],),
    )
    invites = await db.rows(
        """SELECT i.id,s.name,i.role,u.handle FROM cp_invitations i
        JOIN cp_spaces s ON s.id=i.space JOIN cp_users u ON u.id=i.issuer
        WHERE i.recipient=%s AND i.expires>now()""",
        (user["id"],),
    )
    return {**user, "spaces": spaces, "invites": invites}


class Organization(BaseModel):
    name: str = Field(
        min_length=2, max_length=60, pattern=r"^[\p{L}\p{N}][\p{L}\p{N} .&'()-]+$"
    )


@router.post("/organization")
async def create(body: Organization, request: Request):
    user = await identity(request, True)
    db = request.app.state.db
    await limit(db, "create:" + str(user["id"]), 5, 3600)
    space = uuid4()
    async with db.pool.connection() as c:
        await c.execute(
            "INSERT INTO cp_spaces VALUES (%s,%s,false)", (space, body.name.strip())
        )
        await c.execute(
            "INSERT INTO cp_members VALUES (%s,%s,'owner')", (space, user["id"])
        )
        await c.execute(
            "INSERT INTO cp_audit(actor,space,action) VALUES (%s,%s,'create')",
            (user["id"], space),
        )
    return {"id": space}


async def manager(c, space, account):
    org = await one(
        c, "SELECT id FROM cp_spaces WHERE id=%s AND NOT personal FOR UPDATE", (space,)
    )
    member = await one(
        c, "SELECT role FROM cp_members WHERE space=%s AND account=%s", (space, account)
    )
    if not org or not member or member["role"] not in ("owner", "admin"):
        raise HTTPException(403)
    return member["role"]


@router.get("/team")
async def team(space: UUID, request: Request):
    user = await identity(request, True)
    async with request.app.state.db.pool.connection() as c:
        await manager(c, space, user["id"])
        return await (
            await c.execute(
                """SELECT u.id,u.handle,m.role,false AS pending FROM cp_members m
            JOIN cp_users u ON m.account=u.id WHERE m.space=%s
            UNION ALL SELECT u.id,u.handle,i.role,true FROM cp_invitations i JOIN cp_users u
            ON u.id=i.recipient WHERE i.space=%s AND i.expires>now() ORDER BY handle""",
                (space, space),
            )
        ).fetchall()


class Change(BaseModel):
    space: UUID
    account: UUID
    action: Literal["invite", "role", "remove", "cancel"]
    role: Literal["viewer", "caregiver", "admin"] = "viewer"


@router.post("/team")
async def change(body: Change, request: Request):
    user = await identity(request, True)
    actor, space, target = user["id"], body.space, body.account
    db = request.app.state.db
    await limit(db, "team:" + str(actor), 60, 3600)
    async with db.pool.connection() as c:
        role = await manager(c, space, actor)
        member = await one(
            c,
            "SELECT role FROM cp_members WHERE space=%s AND account=%s",
            (space, target),
        )
        invite = await one(
            c,
            "SELECT role FROM cp_invitations WHERE space=%s AND recipient=%s",
            (space, target),
        )
        current = (member or invite or {}).get("role")
        if (
            actor == target
            or current == "owner"
            or (role != "owner" and "admin" in (current, body.role))
        ):
            raise HTTPException(403)
        if body.action == "invite":
            if member or not await one(
                c, "SELECT id FROM cp_users WHERE id=%s", (target,)
            ):
                raise HTTPException(409)
            await c.execute(
                """INSERT INTO cp_invitations(id,space,issuer,recipient,role) VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT(space,recipient) DO UPDATE SET id=excluded.id,issuer=excluded.issuer,
                role=excluded.role,expires=excluded.expires""",
                (uuid4(), space, actor, target, body.role),
            )
        elif body.action == "cancel":
            await c.execute(
                "DELETE FROM cp_invitations WHERE space=%s AND recipient=%s",
                (space, target),
            )
        elif not member:
            raise HTTPException(404)
        else:
            # Outstanding invitations must not outlive the issuer's privileges.
            await c.execute(
                "DELETE FROM cp_invitations WHERE space=%s AND issuer=%s",
                (space, target),
            )
            if body.action == "remove":
                await c.execute(
                    "DELETE FROM cp_members WHERE space=%s AND account=%s",
                    (space, target),
                )
            else:
                await c.execute(
                    "UPDATE cp_members SET role=%s WHERE space=%s AND account=%s",
                    (body.role, space, target),
                )
        await c.execute(
            "INSERT INTO cp_audit(actor,space,action,subject) VALUES (%s,%s,%s,%s)",
            (actor, space, body.action + ":" + body.role, target),
        )
    return {"ok": True}


@router.post("/respond")
async def respond(invite: UUID, accept: bool, request: Request):
    user = await identity(request, True)
    async with request.app.state.db.pool.connection() as c:
        space = await one(
            c,
            """SELECT s.id FROM cp_spaces s JOIN cp_invitations i ON i.space=s.id
            WHERE i.id=%s AND i.recipient=%s AND NOT s.personal FOR UPDATE OF s""",
            (invite, user["id"]),
        )
        if not space:
            raise HTTPException(404)
        row = await one(
            c,
            """DELETE FROM cp_invitations WHERE id=%s AND recipient=%s
            AND expires>now() RETURNING *""",
            (invite, user["id"]),
        )
        if not row:
            raise HTTPException(404)
        if accept:
            role = await manager(c, row["space"], row["issuer"])
            if row["role"] == "admin" and role != "owner":
                raise HTTPException(403)
            await c.execute(
                "INSERT INTO cp_members VALUES (%s,%s,%s)",
                (row["space"], user["id"], row["role"]),
            )
        await c.execute(
            "INSERT INTO cp_audit(actor,space,action) VALUES (%s,%s,%s)",
            (user["id"], row["space"], "accept" if accept else "decline"),
        )
    return {"id": row["space"] if accept else None}
