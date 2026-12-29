"""HTTP authorization tests. The integration test only uses an explicit local test database."""

import asyncio
import os
from psycopg import connect
from app.assign_legacy import assign
from uuid import uuid4

import httpx
import pytest
from psycopg.conninfo import conninfo_to_dict

from app import auth
from app.db import ACCESS_SCHEMA, DB, SCHEMA, checked_pool
from app.main import app


def test_protected_routes_fail_closed_and_cross_origin_is_denied():
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=auth.ORIGIN
        ) as client:
            for path in [
                "/inventory",
                "/plans/latest",
                "/plan/status",
                "/plan/events",
                "/auth/team",
                "/auth/me",
            ]:
                assert (await client.get(path)).status_code == 401
            for path in [
                "/scan",
                "/plan",
                "/feedback",
                "/auth/team",
                "/auth/organization",
            ]:
                assert (
                    await client.post(
                        path,
                        json={},
                        headers={"Origin": "https://other.invalid", "X-CookPlate": "1"},
                    )
                ).status_code == 403
                assert (
                    await client.post(
                        path,
                        json={},
                        headers={"Origin": auth.ORIGIN, "X-CookPlate": "1"},
                    )
                ).status_code == 401
            assert (
                await client.post("/auth/begin", json={"action": "login"})
            ).status_code == 403

    asyncio.run(check())


@pytest.mark.skipif(
    not os.getenv("COOKPLATE_TEST_DSN"), reason="Requires disposable local PostgreSQL"
)
def test_organization_boundaries(monkeypatch):
    async def check():
        dsn = os.environ["COOKPLATE_TEST_DSN"]
        host = conninfo_to_dict(dsn).get("host", "")
        assert host in ("127.0.0.1", "localhost") or host.startswith(
            "/private/tmp/cp-pg."
        )
        namespace = "test_" + uuid4().hex
        async with checked_pool(dsn) as pool:
            async with pool.connection() as c:
                await c.execute("CREATE SCHEMA " + namespace)
            try:
                # Separate search path, no vector dependency or external calls.
                from psycopg.conninfo import make_conninfo

                async with checked_pool(
                    make_conninfo(dsn, options="-c search_path=" + namespace)
                ) as testpool:
                    db = DB(pool=testpool)
                    await db.execute(
                        SCHEMA.replace(
                            "CREATE EXTENSION IF NOT EXISTS vector;", ""
                        ).replace("vector(1536)", "text")
                        + ACCESS_SCHEMA
                    )
                    monkeypatch.setattr(app.state, "db", db, raising=False)
                    monkeypatch.setattr(app.state, "kitchens", {}, raising=False)
                    monkeypatch.setattr(app.state, "graph", None, raising=False)
                    ids = [uuid4() for _ in range(3)]
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app),
                        base_url=auth.ORIGIN,
                        headers={"Origin": auth.ORIGIN, "X-CookPlate": "1"},
                    ) as client:
                        for i, uid in enumerate(ids):
                            await db.execute(
                                "INSERT INTO cp_users(id,handle) VALUES(%s,%s)",
                                (uid, "person" + str(i)),
                            )
                            await db.execute(
                                "INSERT INTO cp_sessions(token,account) VALUES(%s,%s)",
                                (auth.digest(str(uid)), uid),
                            )

                        def login(index):
                            client.cookies.clear()
                            client.cookies.set(auth.SESSION, str(ids[index]))

                        login(0)
                        org = (
                            await client.post(
                                "/auth/organization", json={"name": "Team A"}
                            )
                        ).json()["id"]
                        personal = uuid4()
                        await db.execute(
                            "INSERT INTO cp_spaces VALUES(%s,'Personal',true)",
                            (personal,),
                        )
                        await db.execute(
                            "INSERT INTO cp_members VALUES(%s,%s,'owner')",
                            (personal, ids[0]),
                        )
                        await db.execute(
                            "INSERT INTO cp_inventory(id,name,quantity) VALUES('old','Corn','1')"
                        )
                        await db.execute(
                            "INSERT INTO cp_plans(id,inventory,plan) VALUES('old','[]','{}')"
                        )
                        await db.execute(
                            "INSERT INTO cp_feedback VALUES('old','Corn soup',true)"
                        )
                        kitchen = DB(personal, testpool)
                        with connect(
                            make_conninfo(dsn, options="-c search_path=" + namespace)
                        ) as conn:
                            with pytest.raises(ValueError):
                                assign(conn, ids[0], "person1", True)
                            assert assign(conn, ids[0], "person0") == (1, 1)
                            assert (
                                await kitchen.inventory()
                                == await kitchen.memory()
                                == []
                            )
                            assert assign(conn, ids[0], "person0", True) == (1, 1)
                            with pytest.raises(ValueError):
                                assign(conn, ids[0], "person0", True)
                        assert (await kitchen.inventory())[0]["name"] == "Corn"
                        assert (await kitchen.memory())[0]["meal_name"] == "Corn soup"
                        assert await DB(org, testpool).memory() == []
                        inv = "/inventory?space=" + org
                        assert (await client.get(inv)).json() == []
                        assert (
                            await client.put(
                                inv, json={"foods": [{"name": "Rice", "quantity": "1"}]}
                            )
                        ).status_code == 200
                        payload = dict(
                            action="invite",
                            space=org,
                            account=str(ids[1]),
                            role="viewer",
                        )
                        assert (
                            await client.post("/auth/team", json=payload)
                        ).status_code == 200
                        login(1)
                        invitation = (await client.get("/auth/me")).json()["invites"][
                            0
                        ]["id"]
                        reply = "/auth/respond?accept=true&invite=" + invitation
                        login(2)
                        assert (await client.post(reply, json={})).status_code == 404
                        assert (await client.get(inv)).status_code == 403
                        login(1)
                        assert (await client.post(reply, json={})).status_code == 200
                        assert (await client.post(reply, json={})).status_code == 404
                        assert (await client.get(inv)).json()[0]["name"] == "Rice"
                        assert (
                            await client.put(inv, json={"foods": []})
                        ).status_code == 403
                        assert (
                            await client.post(
                                "/auth/team",
                                json=dict(payload, action="role", role="admin"),
                            )
                        ).status_code == 403
                        login(0)
                        assert (
                            await client.post(
                                "/auth/team", json=dict(payload, action="remove")
                            )
                        ).status_code == 200
                        login(1)
                        assert (await client.get(inv)).status_code == 403
                        await client.post("/auth/logout", json={})
                        login(1)
                        assert (await client.get("/auth/me")).status_code == 401
            finally:
                async with pool.connection() as c:
                    await c.execute("DROP SCHEMA " + namespace + " CASCADE")

    asyncio.run(check())
