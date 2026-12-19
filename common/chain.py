import hashlib

from common.canon import canonical_json

GENESIS_PREV = "0" * 64


def block_hash(block):
    body = {k: block[k] for k in ("index", "timestamp", "prevHash", "record")}
    return hashlib.sha256(canonical_json(body)).hexdigest()


def verify_chain(blocks):
    # returns the first bad index or None so the caller knows where tampering starts
    prev_hash, prev_time = GENESIS_PREV, ""
    for i, block in enumerate(blocks):
        try:
            if block["index"] != i or block["prevHash"] != prev_hash or block["hash"] != block_hash(block):
                return i
            # fixed format utc strings sort like the times they represent
            if block["timestamp"] < prev_time:
                return i
        except (KeyError, TypeError):
            return i
        prev_hash, prev_time = block["hash"], block["timestamp"]
    return None
