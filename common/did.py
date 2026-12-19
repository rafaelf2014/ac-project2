import hashlib

from common.canon import canonical_json

METHOD = "project_ledger"


def did_identifier(doc):
    # id left out since it is derived from this hash
    body = {k: v for k, v in doc.items() if k != "id"}
    return hashlib.sha256(canonical_json(body)).hexdigest()


def make_did(identifier):
    return f"did:{METHOD}:{identifier}"


def parse_did(did):
    parts = did.split(":")
    if len(parts) != 3 or parts[0] != "did":
        raise ValueError(f"not a did: {did}")
    return parts[1], parts[2]
