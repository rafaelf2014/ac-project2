import os
import ssl
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
PKI = ROOT / "pki"
API_KEY = "test-key"
# off the normal port so tests dont clash with services already running
LEDGER_URL = "https://127.0.0.1:18443"


def ca_context():
    return ssl.create_default_context(cafile=str(PKI / "ca.pem"))


def wait_up(url):
    for _ in range(50):
        try:
            httpx.get(url, verify=ca_context())
            return
        except httpx.TransportError:
            time.sleep(0.1)
    raise RuntimeError(f"{url} did not come up")


@pytest.fixture(scope="session")
def chain_file(tmp_path_factory):
    return tmp_path_factory.mktemp("ledger") / "chain.json"


@pytest.fixture(scope="session")
def ledger(chain_file):
    env = {**os.environ, "LEDGER_API_KEY": API_KEY, "LEDGER_CHAIN_FILE": str(chain_file)}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "ledger.app:app",
         "--host", "127.0.0.1", "--port", "18443",
         "--ssl-keyfile", str(PKI / "ledger.key"), "--ssl-certfile", str(PKI / "ledger.pem"),
         "--log-level", "warning"],
        cwd=ROOT, env=env,
    )
    try:
        wait_up(LEDGER_URL + "/chain")
        yield LEDGER_URL
    finally:
        proc.terminate()
        proc.wait()


@pytest.fixture
def client(ledger):
    with httpx.Client(base_url=ledger, verify=ca_context()) as c:
        yield c


@pytest.fixture
def register(client):
    def post(doc, key=API_KEY):
        return client.post("/dids", json=doc, headers={"X-API-Key": key})
    return post
