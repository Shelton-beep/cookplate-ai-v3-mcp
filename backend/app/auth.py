"""Passkeys, revocable opaque sessions and kitchen membership checks."""

import hashlib
import json
import os
import secrets
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field
from webauthn import (
    generate_registration_options,
    generate_authentication_options,
    verify_registration_response,
    verify_authentication_response,
    options_to_json,
)
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)
from webauthn.helpers.exceptions import WebAuthnException

router = APIRouter(prefix="/auth")
ORIGIN = os.getenv("COOKPLATE_ORIGIN", "http://localhost:3000")
parsed = urlsplit(ORIGIN)
if (
    not parsed.hostname
    or parsed.username
    or parsed.password
    or parsed.path
    or parsed.query
    or parsed.fragment
    or (
        parsed.scheme != "https"
        and not (parsed.scheme == "http" and parsed.hostname == "localhost")
    )
):
    raise RuntimeError(
        "Set COOKPLATE_ORIGIN to an exact HTTPS origin or http://localhost:3000"
    )
SECURE = parsed.scheme == "https"
SESSION = "__Host-cp_session" if SECURE else "cp_session"
CHALLENGE = "__Host-cp_challenge" if SECURE else "cp_challenge"
COOKIE = dict(httponly=True, secure=SECURE, samesite="strict", path="/")
UV = UserVerificationRequirement.REQUIRED


def digest(value):
    return hashlib.sha256(value.encode()).digest()


async def one(c, sql, args=()):
    return await (await c.execute(sql, args)).fetchone()


async def limit(db, bucket, maximum, seconds=60):
    rows = await db.rows(
        """INSERT INTO cp_limits VALUES (%s,1,now()+make_interval(secs=>%s))
        ON CONFLICT(bucket) DO UPDATE SET
          hits=CASE WHEN cp_limits.expires<=now() THEN 1 ELSE cp_limits.hits+1 END,
          expires=CASE WHEN cp_limits.expires<=now() THEN excluded.expires ELSE cp_limits.expires END
        RETURNING hits""",
        (bucket, seconds),
    )
    if rows[0]["hits"] > maximum:
        raise HTTPException(429, "Please try again later.")


async def identity(request, touch=False):
    token = request.cookies.get(SESSION)
    if not token:
        raise HTTPException(401)
    db = request.app.state.db
    rows = await db.rows(
        """SELECT u.id,u.handle,s.created_at>now()-interval '10 minutes' AS recent
        FROM cp_sessions s JOIN cp_users u ON u.id=s.account
        WHERE s.token=%s AND s.touched>now()-interval '30 minutes'
        AND s.created_at>now()-interval '12 hours'""",
        (digest(token),),
    )
    if not rows:
        raise HTTPException(401)
    if touch:
        await db.execute(
            "UPDATE cp_sessions SET touched=now() WHERE token=%s AND touched<now()-interval '1 minute'",
            (digest(token),),
        )
    return rows[0]


async def member(request, touch=False):
    user = await identity(request, touch)
    try:
        space = UUID(request.query_params.get("space", ""))
    except ValueError:
        raise HTTPException(403)
    rows = await request.app.state.db.rows(
        "SELECT role FROM cp_members WHERE space=%s AND account=%s", (space, user["id"])
    )
    if not rows or (request.method != "GET" and rows[0]["role"] == "viewer"):
        raise HTTPException(403)
    return space, user["id"]


class Begin(BaseModel):
    action: Literal["register", "login", "backup"]
    handle: str = Field(default="", max_length=32, pattern=r"^[A-Za-z0-9_-]*$")


@router.post("/begin")
async def begin(body: Begin, request: Request, response: Response):
    db = request.app.state.db
    await limit(db, "begin", 90)
    account, handle = None, None
    if body.action == "login":
        opts = generate_authentication_options(
            rp_id=parsed.hostname, user_verification=UV
        )
    else:
        if body.action == "backup":
            user = await identity(request)
            if not user["recent"]:
                raise HTTPException(403)
            account, handle = user["id"], user["handle"]
        else:
            if len(body.handle) < 3:
                raise HTTPException(422)
            account, handle = uuid4(), body.handle.lower()
        opts = generate_registration_options(
            rp_id=parsed.hostname,
            rp_name="CookPlate",
            user_id=account.bytes,
            user_name=handle,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                require_resident_key=True,
                user_verification=UV,
            ),
        )
    token = secrets.token_urlsafe(32)
    async with db.pool.connection() as c:
        await c.execute("DELETE FROM cp_challenges WHERE expires<=now()")
        await c.execute(
            "DELETE FROM cp_sessions WHERE touched<=now()-interval '30 minutes' OR created_at<=now()-interval '12 hours'"
        )
        await c.execute(
            "INSERT INTO cp_challenges(token,challenge,action,account,handle) VALUES (%s,%s,%s,%s,%s)",
            (digest(token), opts.challenge, body.action, account, handle),
        )
    response.set_cookie(CHALLENGE, token, max_age=180, **COOKIE)
    return json.loads(options_to_json(opts))


@router.post("/finish")
async def finish(body: dict, request: Request, response: Response):
    db = request.app.state.db
    await limit(db, "finish", 90)
    # Consume before verification, even when authentication fails.
    rows = await db.rows(
        "DELETE FROM cp_challenges WHERE token=%s AND expires>now() RETURNING *",
        (digest(request.cookies.get(CHALLENGE, "")),),
    )
    if not rows:
        raise HTTPException(401)
    ch = rows[0]
    args = dict(
        credential=body,
        expected_challenge=ch["challenge"],
        expected_origin=ORIGIN,
        expected_rp_id=parsed.hostname,
        require_user_verification=True,
    )
    account = ch["account"]
    token = secrets.token_urlsafe(32)
    if ch["action"] == "backup":
        user = await identity(request)
        if not user["recent"] or user["id"] != account:
            raise HTTPException(403)
    try:
        async with db.pool.connection() as c:
            if ch["action"] == "login":
                key = await one(
                    c,
                    "SELECT * FROM cp_keys WHERE credential=%s FOR UPDATE",
                    (base64url_to_bytes(body["rawId"]),),
                )
                if not key:
                    raise HTTPException(401)
                verified = verify_authentication_response(
                    **args,
                    credential_public_key=key["public_key"],
                    credential_current_sign_count=key["counter"],
                )
                account = key["account"]
                handle = body["response"].get("userHandle")
                if (
                    verified.credential_id != key["credential"]
                    or not handle
                    or base64url_to_bytes(handle) != account.bytes
                ):
                    raise HTTPException(401)
                await c.execute(
                    "UPDATE cp_keys SET counter=%s WHERE credential=%s",
                    (verified.new_sign_count, key["credential"]),
                )
            else:
                verified = verify_registration_response(**args)
                if ch["action"] == "register":
                    space = uuid4()
                    await c.execute(
                        "INSERT INTO cp_users(id,handle) VALUES (%s,%s)",
                        (account, ch["handle"]),
                    )
                    await c.execute(
                        "INSERT INTO cp_spaces VALUES (%s,'Personal kitchen',true)",
                        (space,),
                    )
                    await c.execute(
                        "INSERT INTO cp_members VALUES (%s,%s,'owner')",
                        (space, account),
                    )
                await c.execute(
                    "INSERT INTO cp_keys(credential,account,public_key,counter) VALUES (%s,%s,%s,%s)",
                    (
                        verified.credential_id,
                        account,
                        verified.credential_public_key,
                        verified.sign_count,
                    ),
                )
            await c.execute(
                "DELETE FROM cp_sessions WHERE token=%s",
                (digest(request.cookies.get(SESSION, "")),),
            )
            await c.execute(
                "INSERT INTO cp_sessions(token,account) VALUES (%s,%s)",
                (digest(token), account),
            )
            await c.execute(
                "INSERT INTO cp_audit(actor,action) VALUES (%s,%s)",
                (account, ch["action"]),
            )
    except UniqueViolation:
        raise HTTPException(409, "That handle or passkey is already registered.")
    except (
        WebAuthnException,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        raise HTTPException(401)
    response.delete_cookie(CHALLENGE, **COOKIE)
    response.set_cookie(SESSION, token, max_age=43200, **COOKIE)
    return {"ok": True}


@router.post("/logout")
async def logout(request: Request, response: Response, everywhere: bool = False):
    db = request.app.state.db
    if everywhere:
        user = await identity(request)
        await db.execute("DELETE FROM cp_sessions WHERE account=%s", (user["id"],))
    else:
        await db.execute(
            "DELETE FROM cp_sessions WHERE token=%s",
            (digest(request.cookies.get(SESSION, "")),),
        )
    response.delete_cookie(SESSION, **COOKIE)
    response.delete_cookie(CHALLENGE, **COOKIE)
    return {"ok": True}
