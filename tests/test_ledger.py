import json
import uuid

import httpx
import pytest

from common.chain import block_hash, verify_chain
from common.did import did_identifier, make_did


def sample_doc():
    # fresh serial each time so tests dont collide on the content address
    return {"type": "TSASignatureEvidenceDIDDocument", "tsa": "AC Project TSA", "serialNumber": uuid.uuid4().hex}


def block_of(chain, identifier):
    return next(b["index"] for b in chain[1:] if b["record"]["id"] == make_did(identifier))


def test_register_and_resolve(client, register):
    doc = sample_doc()
    r = register(doc)
    assert r.status_code == 201
    identifier = r.json()["identifier"]
    assert identifier == did_identifier(doc)

    got = client.get(f"/dids/{identifier}").json()
    assert got["document"] == {**doc, "id": make_did(identifier)}
    assert got["registeredAt"].endswith("Z")
    assert client.get("/chain").json()[got["blockIndex"]]["hash"] == got["blockHash"]


def test_bad_or_missing_key(client, register):
    assert register(sample_doc(), key="nope").status_code == 401
    assert client.post("/dids", json=sample_doc()).status_code == 401


def test_caller_cant_pick_id(register):
    assert register({**sample_doc(), "id": "did:project_ledger:mine"}).status_code == 400


def test_duplicate(register):
    doc = sample_doc()
    assert register(doc).status_code == 201
    assert register(doc).status_code == 409


def test_unknown_did(client):
    assert client.get("/dids/" + "00" * 32).status_code == 404


def test_chain_valid(client, register):
    register(sample_doc())
    assert verify_chain(client.get("/chain").json()) is None


def test_edited_record(client, register, chain_file):
    identifier = register(sample_doc()).json()["identifier"]
    original = chain_file.read_text()
    try:
        chain = json.loads(original)
        idx = block_of(chain, identifier)
        chain[idx]["record"]["tsa"] = "Evil TSA"
        chain_file.write_text(json.dumps(chain))

        doc = client.get(f"/dids/{identifier}").json()["document"]
        assert did_identifier(doc) != identifier
        assert verify_chain(client.get("/chain").json()) == idx
    finally:
        chain_file.write_text(original)


def test_rehashed_record(client, register, chain_file):
    identifier = register(sample_doc()).json()["identifier"]
    register(sample_doc())
    original = chain_file.read_text()
    try:
        chain = json.loads(original)
        idx = block_of(chain, identifier)
        chain[idx]["record"]["tsa"] = "Evil TSA"
        chain[idx]["hash"] = block_hash(chain[idx])
        chain_file.write_text(json.dumps(chain))
        # fixing the edited block just moves the break to the next one
        assert verify_chain(client.get("/chain").json()) == idx + 1
    finally:
        chain_file.write_text(original)


def test_untrusted_ca(ledger):
    # system cas dont know our root so the connection must fail
    with pytest.raises(httpx.ConnectError):
        httpx.get(ledger + "/chain")
