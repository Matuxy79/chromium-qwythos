"""Observatory ownership and privacy tests using a small in-memory database."""
import asyncio
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import JSON, BigInteger, Boolean, Column, String, Text, create_engine, insert
from sqlalchemy.orm import declarative_base

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
Base = declarative_base()


class Chat(Base):
    __tablename__ = 'chat'
    id = Column(String, primary_key=True)
    user_id = Column(String)
    title = Column(Text)


class ChatMessage(Base):
    __tablename__ = 'chat_message'
    id = Column(Text, primary_key=True)
    chat_id = Column(Text)
    user_id = Column(Text)
    role = Column(Text)
    parent_id = Column(Text)
    model_id = Column(Text)
    created_at = Column(BigInteger)
    done = Column(Boolean)
    error = Column(JSON)
    usage = Column(JSON)
    status_history = Column(JSON)
    output = Column(JSON)
    sources = Column(JSON)


def load_router():
    db_module = types.ModuleType('qwythos.internal.db')
    db_module.get_async_session = lambda: None
    chat_module = types.ModuleType('qwythos.models.chats')
    chat_module.Chat = Chat
    message_module = types.ModuleType('qwythos.models.chat_messages')
    message_module.ChatMessage = ChatMessage
    auth_module = types.ModuleType('qwythos.utils.auth')
    auth_module.get_verified_user = lambda: None
    path = ROOT / 'backend/qwythos/routers/observatory.py'
    spec = importlib.util.spec_from_file_location('observatory_router_test', path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        'qwythos.internal.db': db_module, 'qwythos.models.chats': chat_module,
        'qwythos.models.chat_messages': message_module, 'qwythos.utils.auth': auth_module,
    }):
        spec.loader.exec_module(module)
    return module


router = load_router()


class FakeAsyncSession:
    def __init__(self, connection):
        self.connection = connection
        self.queries = []

    async def execute(self, statement):
        self.queries.append(statement)
        return self.connection.execute(statement)


class TestObservatoryOwnership(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        Base.metadata.create_all(self.engine)
        self.conn = self.engine.connect()
        self.db = FakeAsyncSession(self.conn)
        self.conn.execute(insert(Chat), [
            {'id':'chat-a', 'user_id':'alice', 'title':'Alice chat'},
            {'id':'chat-b', 'user_id':'bob', 'title':'Bob private chat'},
        ])
        messages = [
            {'id':'chat-a-input', 'chat_id':'chat-a', 'user_id':'alice', 'role':'user'},
            {'id':'chat-a-answer', 'chat_id':'chat-a', 'user_id':'alice', 'role':'assistant', 'parent_id':'input',
             'model_id':'model-a', 'created_at':1234, 'done':True,
             'usage':{'input_tokens':4, 'output_tokens':5, 'secret':'SECRET_USAGE'},
             'status_history':[{'action':'web_search','done':True,'query':'SECRET_QUERY', 'urls':['https://secret.test']}],
             'output':[{'type':'function_call','name':'search_web','arguments':'SECRET_ARGUMENT'},
                       {'type':'function_call_output','output':'SECRET_OUTPUT'}],
             'sources':[{'source':{'url':'https://secret.test'},'document':['SECRET_DOCUMENT']}]},
            {'id':'chat-b-answer', 'chat_id':'chat-b', 'user_id':'bob', 'role':'assistant',
             'model_id':'secret-model', 'created_at':1235, 'done':True},
            # Message user and chat owner must both match; mismatched records stay private.
            {'id':'chat-b-cross', 'chat_id':'chat-b', 'user_id':'alice', 'role':'assistant',
             'model_id':'cross-owner', 'created_at':1236, 'done':True},
            {'id':'chat-a-cross', 'chat_id':'chat-a', 'user_id':'bob', 'role':'assistant',
             'model_id':'cross-message', 'created_at':1237, 'done':True},
        ]
        # Separate inserts allow SQLAlchemy to respect distinct optional field sets.
        for message in messages:
            self.conn.execute(insert(ChatMessage).values(**message))

    def tearDown(self):
        self.conn.close()
        self.engine.dispose()

    def test_list_is_user_scoped_and_bounded(self):
        result = asyncio.run(router.list_runs(limit=1, offset=0, user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual([run['model_id'] for run in result['runs']], ['model-a'])
        self.assertFalse(result['has_more'])
        self.assertEqual(result['runs'][0]['message_id'], 'answer')
        self.assertNotIn('SECRET_USAGE', json.dumps(result))
        query = str(self.db.queries[0]).lower()
        self.assertIn('limit', query)
        self.assertNotIn('status_history', query)
        self.assertNotIn('chat_message.output', query)

    def test_detail_denies_other_users_and_mismatched_ownership(self):
        for chat_id, message_id in [('chat-b','answer'),('chat-b','cross'),('chat-a','cross')]:
            with self.subTest(chat_id=chat_id,message_id=message_id), self.assertRaises(HTTPException) as failure:
                asyncio.run(router.get_run(chat_id, message_id, user=types.SimpleNamespace(id='alice'), db=self.db))
            self.assertEqual(failure.exception.status_code, 404)

    def test_unfinished_record_is_not_reported_as_live_running(self):
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-a-answer').values(done=False))
        result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual(result['run']['status'], 'not_completed')
        self.assertEqual(result['events'][-1]['status'], 'not_completed')

    def test_malformed_status_fields_do_not_break_the_response(self):
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-a-answer').values(
            status_history=[{'action': ['untrusted'], 'done': True},
                            {'action': 'web_search', 'timestamp': float('inf'), 'done': True}]
        ))
        result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        event = next(e for e in result['events'] if e['type'] == 'web_search')
        self.assertIsNone(event['timestamp'])
        json.dumps(result, allow_nan=False)

    def test_detail_exposes_only_safe_recorded_summaries(self):
        result = asyncio.run(router.get_run('chat-a','answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual(result['provenance']['ordering'], 'grouped_by_record_source')
        self.assertFalse(result['provenance']['live'])
        self.assertEqual([item['type'] for item in result['events']], ['input','web_search','tool','model','retrieval','response'])
        serialized = json.dumps(result)
        for secret in ('SECRET_QUERY','SECRET_ARGUMENT','SECRET_OUTPUT','SECRET_DOCUMENT','SECRET_USAGE','https://secret.test'):
            self.assertNotIn(secret, serialized)
        self.assertEqual(result['run']['usage'], {'input_tokens':4, 'output_tokens':5})


if __name__ == '__main__':
    unittest.main()
