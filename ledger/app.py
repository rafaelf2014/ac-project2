import hmac
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException

from common.chain import GENESIS_PREV, block_hash
from common.did import did_identifier, make_did

# crash at startup instead of running a ledger anyone can write to
API_KEY = os.environ["LEDGER_API_KEY"]
CHAIN_FILE = Path(os.environ.get("LEDGER_CHAIN_FILE", Path(__file__).parent / "data" / "chain.json"))

app = FastAPI(title="project ledger")
# endpoints run in a threadpool and appends are read modify write
lock = threading.Lock()


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_block(index, prev_hash, record):
    block = {"index": index, "timestamp": utc_now(), "prevHash": prev_hash, "record": record}
    block["hash"] = block_hash(block)
    return block


def save_chain(chain):
    CHAIN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CHAIN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(chain, indent=2))
    # atomic swap so a crash never leaves half a chain on disk
    os.replace(tmp, CHAIN_FILE)


def load_chain():
    if not CHAIN_FILE.exists():
        save_chain([new_block(0, GENESIS_PREV, None)])
    # read every time so edits on disk show up and tamper tests are real
    return json.loads(CHAIN_FILE.read_text())


def find_block(chain, did):
    return next((b for b in chain[1:] if b["record"]["id"] == did), None)


with lock:
    load_chain()


@app.post("/dids", status_code=201)
def register(doc: dict, x_api_key: str = Header(default="")):
    # constant time compare so timing doesnt leak the key
    if not hmac.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "bad api key")
    # id comes from the content so the caller doesnt get to pick it
    if "id" in doc:
        raise HTTPException(400, "document must not carry an id")
    identifier = did_identifier(doc)
    did = make_did(identifier)
    with lock:
        chain = load_chain()
        if find_block(chain, did):
            raise HTTPException(409, "already registered")
        last = chain[-1]
        chain.append(new_block(last["index"] + 1, last["hash"], {**doc, "id": did}))
        save_chain(chain)
    return {"identifier": identifier}


@app.get("/dids/{identifier}")
def resolve(identifier: str):
    with lock:
        chain = load_chain()
    block = find_block(chain, make_did(identifier))
    if block is None:
        raise HTTPException(404, "unknown did")
    return {
        "document": block["record"],
        "registeredAt": block["timestamp"],
        "blockIndex": block["index"],
        "blockHash": block["hash"],
    }


@app.get("/chain")
def get_chain():
    # raw blocks so the verifier checks the chain itself instead of trusting us
    with lock:
        return load_chain()
