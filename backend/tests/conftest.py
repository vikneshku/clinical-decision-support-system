"""Shared fixtures for the Clinical DSS backend test suite.

The environment override for the SQLite path is applied *before* any app
import so the tests never touch the development database.
"""
import os
import sys
import tempfile

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ["CLINICAL_DSS_DB"] = os.path.join(
    tempfile.gettempdir(), "clinical_dss_tests.db"
)

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def app():
    from app import create_app
    from app.database import init_db

    if os.path.exists(os.environ["CLINICAL_DSS_DB"]):
        os.remove(os.environ["CLINICAL_DSS_DB"])
    application = create_app()
    application.config.update(TESTING=True)
    init_db(application)
    return application


@pytest.fixture()
def client(app):
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture()
def conversation():
    """A fresh conversation session with a helper to drive it."""
    from app.services import conversation_manager as cm

    class Driver:
        def __init__(self):
            self.state = cm.start_session()
            self.session_id = self.state["session_id"]
            self.replies = []

        def say(self, message):
            payload = cm.handle_message(self.session_id, message)
            self.replies.append(payload)
            return payload

        @property
        def questions(self):
            return [p["reply"] for p in self.replies]

        def state_now(self):
            return cm.get_session(self.session_id)

    driver = Driver()
    yield driver
    cm.delete_session(driver.session_id)
