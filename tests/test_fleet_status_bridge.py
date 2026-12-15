"""The existing registry publishes only signed, matching Telegram observations."""

import hashlib
import hmac
import json
import time

from fastapi.testclient import TestClient

from crm.app import create_app
from crm.config import Settings
from crm.db import Base
from crm.models import Bot, BotFleetInstance, BotSwarm, BotSwarmMember

SECRET = 'a' * 32
BOT_ID = 123456789
PATH = '/api/v1/bots/food_porn/fleet-status'


def headers(path='', body=None, *, read=False, age=0):
    stamp = str(int(time.time()) - age)
    key = hmac.new(SECRET.encode(), b'omnifactory/fleet-read/v1:food_porn', hashlib.sha256).hexdigest() if read else SECRET
    signed = f'{stamp}.GET.{path}'.encode() if body is None else stamp.encode() + b'.' + body
    return {'X-Bot-Key': 'food_porn', 'X-Timestamp': stamp,
            'X-Signature': hmac.new(key.encode(), signed, hashlib.sha256).hexdigest()}


def send(client, data, *, event_id='a' * 32, kind='bot.fleet_heartbeat', read=False):
    raw = json.dumps({'type': kind, 'event_id': event_id, 'data': data}).encode()
    return client.post('/api/v1/events', content=raw, headers=headers(body=raw, read=read))


def test_fleet_bridge_is_opt_in_scoped_and_identity_checked(tmp_path):
    cfg = Settings(database_url='sqlite:///' + str(tmp_path / 'fleet.db'),
                   session_secret='s' * 40, cookie_secure=False,
                   ingest_secrets={'food_porn': SECRET, 'other': 'b' * 32})
    app = create_app(cfg)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as db:
        bot = Bot(key='food_porn', name='Food_Porn')
        swarm = BotSwarm(key='kitchen', name='Kitchen')
        db.add_all([bot, Bot(key='other', name='Other'), swarm])
        db.flush()
        db.add(BotFleetInstance(bot_id=bot.id, telegram_bot_id=BOT_ID))
        db.add(BotSwarmMember(bot_id=bot.id, swarm_id=swarm.id))
        db.commit()
    client = TestClient(app)
    assert client.get(PATH).status_code == 401
    assert client.get(PATH, headers=headers(PATH)).status_code == 401
    assert client.get(PATH, headers=headers(PATH, read=True, age=301)).status_code == 401
    other = PATH.replace('food_porn', 'other')
    assert client.get(other, headers=headers(other, read=True)).status_code == 404
    settings = PATH.replace('fleet-status', 'settings')
    assert client.get(settings, headers=headers(settings, read=True)).status_code == 401
    assert send(client, {}, kind='bot.heartbeat', event_id='legacy').status_code == 200
    assert client.get(PATH, headers=headers(PATH, read=True)).json()['last_heartbeat_at'] is None
    identified = {'telegram_bot_id': BOT_ID, 'telegram_username': 'FoodExample_bot'}
    assert send(client, {**identified, 'telegram_bot_id': BOT_ID + 1}).status_code == 409
    assert send(client, identified, read=True).status_code == 401
    assert send(client, identified).json() == {'ok': True, 'duplicate': False}
    assert send(client, identified).json() == {'ok': True, 'duplicate': True}
    readout = client.get(PATH, headers=headers(PATH, read=True))
    assert readout.headers['cache-control'] == 'no-store'
    assert set(readout.json()) == {'bot_key', 'telegram_bot_id', 'telegram_username', 'last_heartbeat_at', 'swarm_name'}
    assert readout.json()['telegram_bot_id'] == BOT_ID
    assert readout.json()['telegram_username'] == 'foodexample_bot'
    assert readout.json()['last_heartbeat_at']
    assert readout.json()['swarm_name'] == 'Kitchen'
    with app.state.session_factory() as db:
        db.query(BotFleetInstance).one().telegram_bot_id = BOT_ID + 1
        db.commit()
    assert client.get(PATH, headers=headers(PATH, read=True)).json()['last_heartbeat_at'] is None
    app.state.engine.dispose()
