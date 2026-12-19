import json


def canonical_json(obj):
    # same bytes on ledger tsa and verifier or the hashes never match
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
