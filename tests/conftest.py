import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bfp import create_app  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db"), "SECRET_KEY": "test", "DEMO_MODE": True})


class Client:
    def __init__(self, app):
        self.c = app.test_client()
        self.app = app

    def login_as(self, user_id):
        with self.c.session_transaction() as s:
            s["uid"], s["_csrf"] = user_id, "tok"
        return self

    def get(self, *a, **k):
        return self.c.get(*a, **k)

    def post(self, url, data=None, **k):
        data = dict(data or {}, csrf_token="tok")
        return self.c.post(url, data=data, **k)

    def api(self, url, payload):
        return self.c.post(url, json=payload, headers={"X-CSRF-Token": "tok"})


@pytest.fixture()
def client(app):
    return Client(app)


@pytest.fixture()
def commander(client):
    return client.login_as(1)        # Maria Santos, Station Commander


@pytest.fixture()
def encoder(client):
    return client.login_as(5)        # Liza Bautista, Report Encoder


def csrf_from(html):
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


REPORT = {"alarm_at": (datetime.now() - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"), "municipality": "Pili", "barangay": "Anayan", "address": "12 Rizal St.", "type": "Structure Fire", "risk": "High Risk",
          "cause": "Cooking / LPG", "injured": "1", "fatalities": "0", "damage_php": "250000", "notes": "Test report"}
