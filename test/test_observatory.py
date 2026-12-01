"""Observatory ownership, legacy fallback, and privacy tests using an in-memory SQLite database."""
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
    chat = Column(JSON)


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
    files = Column(JSON)
    context_summary = Column(Text)


class Memory(Base):
    __tablename__ = 'memory'
    id = Column(String, primary_key=True)
    user_id = Column(String)
    type = Column(String)
    path = Column(Text)
    content = Column(Text)
    updated_at = Column(BigInteger)


class Knowledge(Base):
    __tablename__ = 'knowledge'
    id = Column(Text, primary_key=True)
    user_id = Column(Text)
    name = Column(Text)
    updated_at = Column(BigInteger)


class KnowledgeFile(Base):
    __tablename__ = 'knowledge_file'
    id = Column(Text, primary_key=True)
    knowledge_id = Column(Text)
    file_id = Column(Text)
    user_id = Column(Text)


class File(Base):
    __tablename__ = 'file'
    id = Column(String, primary_key=True)
    user_id = Column(String)
    filename = Column(Text)


_CONFIG_VALUES = {
    'memories.enable': True,
    'chat.context_compaction.enable': True,
    'chat.context_compaction.token_threshold': 80000,
    'rag.embedding_engine': 'openai',
    'rag.chunk_size': 1000,
    'rag.chunk_overlap': 100,
    'rag.top_k': 4,
    'rag.enable_hybrid_search': True,
    'web.search.enable': True,
    'web.search.engine': 'duckduckgo',
    'council.enable': True,
    'council.models': 'model-a, model-b, model-c',
    'council.chairman_model': 'model-b',
    'user.permissions': {
        'features': {'web_search': True, 'code_interpreter': True, 'memories': True, 'image_generation': False},
        'workspace': {'models': True, 'knowledge': True, 'tools': False},
        'chat': {'file_upload': True, 'temporary': True},
    },
}


class FakeConfig:
    @staticmethod
    async def get_many(*keys):
        return {k: _CONFIG_VALUES[k] for k in keys if k in _CONFIG_VALUES}


async def fake_get_permissions(user_id, default_permissions, db=None):
    return default_permissions


def load_router():
    db_module = types.ModuleType('qwythos.internal.db')
    db_module.get_async_session = lambda: None
    config_const_module = types.ModuleType('qwythos.config')
    config_const_module.VECTOR_DB = 'chroma'
    config_const_module.DEFAULT_USER_PERMISSIONS = _CONFIG_VALUES['user.permissions']
    env_module = types.ModuleType('qwythos.env')
    env_module.AUDIT_LOG_LEVEL = 'METADATA'
    env_module.ENABLE_OTEL_TRACES = True
    env_module.ENABLE_OTEL_METRICS = False
    env_module.LANGFUSE_PUBLIC_KEY = 'pk-secret-never-return'
    env_module.LANGFUSE_SECRET_KEY = 'sk-secret-never-return'
    chat_module = types.ModuleType('qwythos.models.chats')
    chat_module.Chat = Chat
    message_module = types.ModuleType('qwythos.models.chat_messages')
    message_module.ChatMessage = ChatMessage
    config_model_module = types.ModuleType('qwythos.models.config')
    config_model_module.Config = FakeConfig
    memory_module = types.ModuleType('qwythos.models.memories')
    memory_module.Memory = Memory
    knowledge_module = types.ModuleType('qwythos.models.knowledge')
    knowledge_module.Knowledge = Knowledge
    knowledge_module.KnowledgeFile = KnowledgeFile
    file_module = types.ModuleType('qwythos.models.files')
    file_module.File = File
    access_module = types.ModuleType('qwythos.utils.access_control')
    access_module.get_permissions = fake_get_permissions
    auth_module = types.ModuleType('qwythos.utils.auth')
    auth_module.get_verified_user = lambda: None

    path = ROOT / 'backend/qwythos/routers/observatory.py'
    spec = importlib.util.spec_from_file_location('observatory_router_test', path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        'qwythos.internal.db': db_module,
        'qwythos.config': config_const_module,
        'qwythos.env': env_module,
        'qwythos.models.chats': chat_module,
        'qwythos.models.chat_messages': message_module,
        'qwythos.models.config': config_model_module,
        'qwythos.models.memories': memory_module,
        'qwythos.models.knowledge': knowledge_module,
        'qwythos.models.files': file_module,
        'qwythos.utils.access_control': access_module,
        'qwythos.utils.auth': auth_module,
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
            {'id': 'chat-a', 'user_id': 'alice', 'title': 'Alice chat', 'chat': None},
            {'id': 'chat-b', 'user_id': 'bob', 'title': 'Bob private chat', 'chat': None},
        ])
        messages = [
            {'id': 'chat-a-input', 'chat_id': 'chat-a', 'user_id': 'alice', 'role': 'user'},
            {'id': 'chat-a-answer', 'chat_id': 'chat-a', 'user_id': 'alice', 'role': 'assistant', 'parent_id': 'input',
             'model_id': 'model-a', 'created_at': 1234, 'done': True,
             'usage': {'input_tokens': 4, 'output_tokens': 5, 'secret': 'SECRET_USAGE'},
             'status_history': [{'action': 'web_search', 'done': True, 'query': 'SECRET_QUERY', 'urls': ['https://secret.test']}],
             'output': [{'type': 'function_call', 'name': 'search_web', 'arguments': 'SECRET_ARGUMENT'},
                        {'type': 'function_call_output', 'output': 'SECRET_OUTPUT'}],
             'sources': [{'source': {'url': 'https://secret.test'}, 'document': ['SECRET_DOCUMENT']}]},
            {'id': 'chat-b-answer', 'chat_id': 'chat-b', 'user_id': 'bob', 'role': 'assistant',
             'model_id': 'secret-model', 'created_at': 1235, 'done': True},
            # Message user and chat owner must both match; mismatched records stay private.
            {'id': 'chat-b-cross', 'chat_id': 'chat-b', 'user_id': 'alice', 'role': 'assistant',
             'model_id': 'cross-owner', 'created_at': 1236, 'done': True},
            {'id': 'chat-a-cross', 'chat_id': 'chat-a', 'user_id': 'bob', 'role': 'assistant',
             'model_id': 'cross-message', 'created_at': 1237, 'done': True},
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
        self.assertNotIn('chat.chat', query)

    def test_detail_denies_other_users_and_mismatched_ownership(self):
        for chat_id, message_id in [('chat-b', 'answer'), ('chat-b', 'cross'), ('chat-a', 'cross')]:
            with self.subTest(chat_id=chat_id, message_id=message_id), self.assertRaises(HTTPException) as failure:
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
        result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual(result['provenance']['ordering'], 'grouped_by_record_source')
        self.assertFalse(result['provenance']['live'])
        self.assertEqual([item['type'] for item in result['events']], ['input', 'web_search', 'tool', 'model', 'retrieval', 'response'])
        serialized = json.dumps(result)
        for secret in ('SECRET_QUERY', 'SECRET_ARGUMENT', 'SECRET_OUTPUT', 'SECRET_DOCUMENT', 'SECRET_USAGE', 'https://secret.test'):
            self.assertNotIn(secret, serialized)
        self.assertEqual(result['run']['usage'], {'input_tokens': 4, 'output_tokens': 5})

    def test_legacy_chat_status_history_fallback_and_deduplication(self):
        # Exact duplicate of normalized status_history plus one legacy-only web search event
        # and private message content that must never leak.
        legacy_chat = {
            'history': {
                'messages': {
                    'answer': {
                        'content': 'SECRET_CHAT_BODY',
                        'statusHistory': [
                            {'action': 'web_search', 'done': True, 'query': 'SECRET_QUERY', 'urls': ['https://secret.test']},
                            {'action': 'web_search_queries_generated', 'done': True, 'queries': ['SECRET_LEGACY_QUERY']},
                            {'action': 'knowledge_search', 'done': True, 'count': 3},
                        ],
                    }
                }
            }
        }
        self.conn.execute(Chat.__table__.update().where(Chat.id == 'chat-a').values(chat=legacy_chat))
        result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        web_events = [e for e in result['events'] if e['type'] == 'web_search']
        # Duplicate web_search is deduplicated; legacy-only web_search_queries_generated is included.
        self.assertEqual([e['label'] for e in web_events], ['Web search', 'Search queries'])
        retrieval_labels = [e['label'] for e in result['events'] if e['type'] == 'retrieval']
        self.assertIn('Knowledge search', retrieval_labels)
        serialized = json.dumps(result, allow_nan=False)
        for secret in ('SECRET_CHAT_BODY', 'SECRET_LEGACY_QUERY', 'SECRET_QUERY', 'https://secret.test'):
            self.assertNotIn(secret, serialized)

    def test_malformed_legacy_chat_snapshot_is_ignored_safely(self):
        for bad_chat in ('not-a-dict', {'history': 'bad'}, {'history': {'messages': ['bad']}}):
            self.conn.execute(Chat.__table__.update().where(Chat.id == 'chat-a').values(chat=bad_chat))
            result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
            self.assertEqual(result['run']['message_id'], 'answer')
            json.dumps(result, allow_nan=False)

    def test_context_summary_files_and_timing_usage_are_safely_summarized(self):
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-a-answer').values(
            context_summary='SECRET_COMPACTED_SUMMARY_TEXT',
            files=[{'name': 'SECRET_FILE.pdf', 'url': 'https://secret.file'}],
            usage={
                'input_tokens': 100,
                'output_tokens': 50,
                'total_tokens': 150,
                'total_duration': 2_840_000_000,
                'response_token/s': 42.37,
                'total_cost': 0.00123456,
            },
        ))
        result = asyncio.run(router.get_run('chat-a', 'answer', user=types.SimpleNamespace(id='alice'), db=self.db))
        event_ids = [e['id'] for e in result['events']]
        self.assertIn('context-summary', event_ids)
        self.assertIn('files', event_ids)
        self.assertEqual(result['run']['usage']['duration_ms'], 2840)
        self.assertEqual(result['run']['usage']['tokens_per_second'], 42.4)
        self.assertEqual(result['run']['usage']['total_cost'], 0.001235)
        serialized = json.dumps(result, allow_nan=False)
        for secret in ('SECRET_COMPACTED_SUMMARY_TEXT', 'SECRET_FILE.pdf', 'https://secret.file'):
            self.assertNotIn(secret, serialized)

    def test_memory_observatory_is_user_scoped_and_omits_content(self):
        self.conn.execute(insert(Memory), [
            {'id': 'm1', 'user_id': 'alice', 'type': 'user', 'path': 'preferences/style', 'content': 'SECRET_ALICE_MEMORY', 'updated_at': 2000},
            {'id': 'm2', 'user_id': 'alice', 'type': 'context', 'path': 'projects/qwythos', 'content': 'SECRET_ALICE_PROJECT', 'updated_at': 2001},
            {'id': 'm3', 'user_id': 'bob', 'type': 'user', 'path': 'bob/private', 'content': 'SECRET_BOB_MEMORY', 'updated_at': 2002},
        ])
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-a-answer').values(
            context_summary='SECRET_SUMMARY'
        ))
        result = asyncio.run(router.get_memory_observatory(user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual(result['totals']['total_memories'], 2)
        self.assertEqual(result['totals']['user_memories'], 1)
        self.assertEqual(result['totals']['context_memories'], 1)
        self.assertEqual(result['totals']['compacted_runs'], 1)
        self.assertEqual(len(result['recent_compactions']), 1)
        serialized = json.dumps(result, allow_nan=False)
        for secret in ('SECRET_ALICE_MEMORY', 'SECRET_ALICE_PROJECT', 'SECRET_BOB_MEMORY', 'bob/private', 'SECRET_SUMMARY'):
            self.assertNotIn(secret, serialized)

    def test_rag_observatory_is_user_scoped_and_omits_documents(self):
        self.conn.execute(insert(Knowledge), [
            {'id': 'kb-a', 'user_id': 'alice', 'name': 'Alice KB', 'updated_at': 3000},
            {'id': 'kb-b', 'user_id': 'bob', 'name': 'Bob Secret KB', 'updated_at': 3001},
        ])
        self.conn.execute(insert(KnowledgeFile), [
            {'id': 'kf-1', 'knowledge_id': 'kb-a', 'file_id': 'f-1', 'user_id': 'alice'},
            {'id': 'kf-2', 'knowledge_id': 'kb-b', 'file_id': 'f-2', 'user_id': 'bob'},
        ])
        self.conn.execute(insert(File), [
            {'id': 'f-1', 'user_id': 'alice', 'filename': 'SECRET_ALICE_FILENAME.pdf'},
            {'id': 'f-2', 'user_id': 'bob', 'filename': 'SECRET_BOB_FILENAME.pdf'},
        ])
        result = asyncio.run(router.get_rag_observatory(user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertEqual(result['totals']['knowledge_bases'], 1)
        self.assertEqual(result['totals']['indexed_files'], 1)
        self.assertEqual(result['totals']['uploaded_files'], 1)
        self.assertEqual(result['totals']['runs_with_sources'], 1)
        self.assertEqual(result['config']['vector_db'], 'chroma')
        serialized = json.dumps(result, allow_nan=False)
        for secret in ('Bob Secret KB', 'SECRET_ALICE_FILENAME.pdf', 'SECRET_BOB_FILENAME.pdf', 'SECRET_DOCUMENT', 'https://secret.test'):
            self.assertNotIn(secret, serialized)

    def test_consensus_observatory_shows_roster_and_owned_council_runs(self):
        self.conn.execute(insert(ChatMessage).values(
            id='chat-a-council', chat_id='chat-a', user_id='alice', role='assistant',
            model_id='llm-council', created_at=1300, done=True, usage={'input_tokens': 50, 'output_tokens': 25, 'total_tokens': 75}
        ))
        self.conn.execute(insert(ChatMessage).values(
            id='chat-b-council', chat_id='chat-b', user_id='bob', role='assistant',
            model_id='llm-council', created_at=1301, done=True
        ))
        result = asyncio.run(router.get_consensus_observatory(user=types.SimpleNamespace(id='alice'), db=self.db))
        self.assertTrue(result['council_configured'])
        self.assertEqual(result['chairman_model'], 'model-b')
        self.assertEqual(len(result['roster']), 3)
        self.assertEqual(result['totals']['council_runs'], 1)
        self.assertEqual(result['totals']['total_tokens'], 75)
        self.assertNotIn('Bob private chat', json.dumps(result))

    def test_security_observatory_omits_secrets_and_error_details(self):
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-a-answer').values(
            error={'content': 'SECRET_ERROR_TRACEBACK'}
        ))
        self.conn.execute(ChatMessage.__table__.update().where(ChatMessage.id == 'chat-b-answer').values(
            error={'content': 'SECRET_BOB_ERROR'}
        ))
        result = asyncio.run(router.get_security_observatory(user=types.SimpleNamespace(id='alice', role='user'), db=self.db))
        self.assertEqual(result['role'], 'user')
        self.assertTrue(result['telemetry']['langfuse_configured'])
        self.assertEqual(result['telemetry']['audit_log_level'], 'METADATA')
        self.assertEqual(result['activity']['error_runs'], 1)
        self.assertEqual(result['activity']['distinct_tools'], [{'name': 'search_web', 'count': 1}])
        serialized = json.dumps(result, allow_nan=False)
        for secret in ('pk-secret-never-return', 'sk-secret-never-return', 'SECRET_ERROR_TRACEBACK', 'SECRET_BOB_ERROR', 'SECRET_ARGUMENT'):
            self.assertNotIn(secret, serialized)


if __name__ == '__main__':
    unittest.main()
