"""One shared in-flight plan for the single-kitchen server."""
import asyncio
import json
import logging
import uuid
import time

from fastapi import HTTPException
from psycopg import OperationalError

from app.agents.graph import after_review
from app.services.caregiver import caregiver_plan, prepare_plan

log = logging.getLogger(__name__)


class PlanningJob:
    def __init__(self, state, req):
        self.key = str(uuid.uuid4())
        self.req = req
        self.phase = 'inventory'
        self.result = None
        self.error = None
        self.changed = asyncio.Event()
        self.task = asyncio.create_task(self.run(state))

    def update(self, phase):
        self.phase = phase
        self.changed.set()
        self.changed = asyncio.Event()

    def snapshot(self):
        return dict(job=self.key, phase=self.phase, result=self.result, error=self.error)

    async def events(self):
        while True:
            changed = self.changed
            data = self.snapshot()
            yield 'data: ' + json.dumps(data) + '\n\n'
            if data['phase'] in ('done', 'failed'):
                return
            try:
                await asyncio.wait_for(changed.wait(), 12)
            except TimeoutError:
                # Repeat the snapshot as a heartbeat, including while a model is busy.
                pass

    async def run(self, state):
        try:
            await asyncio.wait_for(self.generate(state), timeout=480)
        except HTTPException as exc:
            self.error = exc.status_code
        except TimeoutError:
            self.error = 504
        except OperationalError:
            self.error = 503
        except Exception as exc:
            log.error('Planning failed: %s', type(exc).__name__)
            self.error = 502
        finally:
            self.req = None
            if self.error:
                log.warning('Planning job %s ended with %s', self.key, self.error)
            self.update('done' if self.result else 'failed')

    async def generate(self, state):
        deadline = time.monotonic() + 480
        stock = [row for row in await state.db.replace_inventory(self.req.foods) if row['available']]
        if not stock:
            raise HTTPException(422)
        self.update('search')
        inputs = dict(workspace=str(state.db.space), deadline=deadline, stock=stock, servings=self.req.servings, restrictions=self.req.restrictions)
        config = {'configurable': {'thread_id': self.key}}
        candidates = []
        plan = None
        async for changes in state.graph.astream(inputs, config, stream_mode='updates'):
            for node, values in changes.items():
                if node == 'retrieval_agent':
                    candidates = values.get('candidates', [])
                    self.update('recipes')
                elif node == 'recipe_agent':
                    self.update('review')
                elif node == 'review_agent':
                    next_node = after_review({**values, 'candidates': candidates})
                    self.update('refine' if next_node == 'recipe_agent' else 'schedule')
                elif node == 'weekly_optimizer':
                    self.update('schedule')
                elif node == 'inventory_coverage':
                    self.update('refine' if values['coverage_keys'] else 'groceries')
                elif node == 'grocery_agent':
                    plan = values['plan']
        plan = prepare_plan(plan)
        view = caregiver_plan(plan, self.key)
        if view['status'] != 'failed':
            self.update('save')
            await state.db.save(self.key, stock, plan)
        self.result = view
