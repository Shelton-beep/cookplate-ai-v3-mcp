import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

from psycopg import OperationalError
from psycopg.errors import AdminShutdown

from app.db import DB
from app.main import latest


def test_refresh_reconnects_and_restores_saved_meal():
    meal = dict(slot='Breakfast', name='Oats', minutes=4, status='draft',
                ingredients=['oats'], steps=['Cook thoroughly.'],
                appliance='Microwave', safety='Allow to cool.')
    saved = dict(id='saved', plan=dict(days=[dict(day='Monday', meals=[meal])]))
    cursor = SimpleNamespace(fetchall=AsyncMock(return_value=[saved]))
    execute = AsyncMock(side_effect=[OperationalError('closed'), cursor, cursor])

    @asynccontextmanager
    async def connection():
        yield SimpleNamespace(execute=execute)

    db = DB()
    db.pool = SimpleNamespace(connection=connection)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db=db)))
    restored = asyncio.run(latest(request))
    assert restored['id'] == 'saved'
    assert restored['days'][0]['meals'][0]['name'] == 'Oats'
    assert asyncio.run(latest(request)) == restored
    assert execute.await_count == 3


def test_interrupted_save_reuses_plan_key():
    db = DB()
    db.execute = AsyncMock(side_effect=[AdminShutdown(), None])
    asyncio.run(db.save('same-key', [], {}))
    assert db.execute.await_count == 2
    for call in db.execute.await_args_list:
        assert 'ON CONFLICT(id) DO NOTHING' in call.args[0]
        assert call.args[1][0] == 'same-key'
