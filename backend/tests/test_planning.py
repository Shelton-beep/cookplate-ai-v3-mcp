import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.main import plan, status
from app.schemas.inventory import Request


def test_duplicate_and_refresh_share_one_run(monkeypatch):
    monkeypatch.setattr("app.main.auth.member", AsyncMock())
    async def check():
        release = asyncio.Event()
        started = asyncio.Event()
        class Graph:
            async def astream(self, inputs, config, stream_mode):
                assert stream_mode == 'updates'
                yield {'retrieval_agent': {}}
                started.set()
                await release.wait()
                yield {'review_agent': {'revision': 2}}
                meal = dict(slot='Breakfast', name='Oats', minutes=4, status='draft',
                            ingredients=['oats'], steps=['Cook thoroughly.'],
                            appliance='Microwave', safety='Allow to cool.')
                yield {'grocery_agent': {'plan': dict(days=[dict(day='Monday', meals=[meal])])}}

        db = SimpleNamespace(space="test", replace_inventory=AsyncMock(return_value=[dict(available=True)]),
                             save=AsyncMock())
        state = SimpleNamespace(db=db, graph=Graph(), job=None)
        request = SimpleNamespace(state=SimpleNamespace(kitchen=state))
        body = Request(servings=1, foods=[dict(name='Oats', quantity='1')])
        first = json.loads((await plan(body, request, True)).body)
        await asyncio.wait_for(started.wait(), 2)
        assert first == json.loads((await plan(body, request, True)).body)
        different = body.model_copy(update={'restrictions': 'no oats'})
        assert not json.loads((await plan(different, request, True)).body)['matches']
        assert (await status(request))['phase'] == 'recipes'
        stream = state.job.events()
        assert 'recipes' in await anext(stream)
        await stream.aclose()
        assert not state.job.task.done()
        waiting = asyncio.create_task(plan(body, request))
        await asyncio.sleep(0)
        release.set()
        result = await waiting
        assert result['id'] == first['job']
        assert (await status(request))['phase'] == 'idle'
        assert (await status(request, first['job']))['result'] == result
        assert 'done' in await anext(state.job.events())
        db.save.assert_awaited_once()
        db.replace_inventory.assert_awaited_once()
    asyncio.run(check())


def test_failure_releases_job_without_exposing_details():
    async def check():
        db = SimpleNamespace(space="test", replace_inventory=AsyncMock(side_effect=RuntimeError('private')))
        state = SimpleNamespace(db=db, job=None)
        request = SimpleNamespace(state=SimpleNamespace(kitchen=state))
        body = Request(servings=1, foods=[dict(name='Oats', quantity='1')])
        for _ in range(2):
            await plan(body, request, True)
            await state.job.task
            assert state.job.phase == 'failed'
            assert 'private' not in await anext(state.job.events())
        assert db.replace_inventory.await_count == 2
    asyncio.run(check())
