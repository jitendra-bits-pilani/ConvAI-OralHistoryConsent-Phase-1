import pytest

from oralbot import db


@pytest.fixture
def conn():
    # every test gets its own fresh in-memory db with the seed data
    c = db.get_conn(":memory:")
    db.init_db(c, seed=True)
    yield c
    c.close()


@pytest.fixture
def bot(conn):
    # imported here so the db/nlu/rule tests can run even before dialogue.py exists
    from oralbot.dialogue import DialogueManager
    return DialogueManager(conn)


@pytest.fixture
def chat(bot):
    """helper: chat("s1", "msg") -> reply dict"""
    def _chat(session, message, role=None):
        return bot.handle(session, message, role=role)
    return _chat
