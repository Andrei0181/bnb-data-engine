"""SwarmSpeed Fair Shuffle v1 — provably fair commit-reveal deck."""
from __future__ import annotations
import hashlib, hmac, re, secrets
from typing import Iterable

SPEC_VERSION = "swarmspeed-deck/v1"
DECK_ORDER = "23456789TJQKA" "shdc"

SPEC = {
    "version": SPEC_VERSION,
    "hash": "sha256",
    "key_format": "swarmspeed-deck/v1|{round_id}|{client_seed}|{server_seed}",
    "key_encoding": "utf-8",
    "hmac_message": "str(i) for i in range(51, 0, -1)",
    "take_bytes": 8,
    "endian": "big",
    "deck_order": DECK_ORDER,
}

_ROUND_ID_RE = re.compile(r"^[A-Za-z0-9_:-]{8,64}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

class FairShuffleError(ValueError):
    pass

def _validate_round_id(round_id: str) -> None:
    if not isinstance(round_id, str) or not _ROUND_ID_RE.match(round_id):
        raise FairShuffleError("round_id must match ^[A-Za-z0-9_:-]{8,64}$")

def _validate_client_seed(client_seed: str) -> None:
    if not isinstance(client_seed, str):
        raise FairShuffleError("client_seed must be a string")
    if len(client_seed) < 16:
        raise FairShuffleError("client_seed must be >= 16 chars")
    if len(client_seed) > 256:
        raise FairShuffleError("client_seed too long")

def _validate_server_seed(server_seed: str) -> None:
    if not isinstance(server_seed, str) or not _HEX64_RE.match(server_seed):
        raise FairShuffleError("server_seed must be 64 lowercase hex chars")

def commit_server_seed() -> tuple[str, str]:
    server_seed = secrets.token_hex(32)
    return server_seed, hashlib.sha256(server_seed.encode("utf-8")).hexdigest()

def _derive_key(round_id: str, client_seed: str, server_seed: str) -> bytes:
    return f"swarmspeed-deck/v1|{round_id}|{client_seed}|{server_seed}".encode("utf-8")

def fair_shuffle(server_seed: str, client_seed: str, round_id: str, published_hash: str) -> list[str]:
    _validate_round_id(round_id)
    if client_seed != "":
        _validate_client_seed(client_seed)
    _validate_server_seed(server_seed)
    expected = hashlib.sha256(server_seed.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(expected, published_hash):
        raise FairShuffleError("seed reveal does not match commitment")
    deck = [r+s for r in "23456789TJQKA" for s in "shdc"]
    key = _derive_key(round_id, client_seed, server_seed)
    for i in range(len(deck)-1, 0, -1):
        d = hmac.new(key, str(i).encode("utf-8"), hashlib.sha256).digest()
        j = int.from_bytes(d[:8], "big") % (i+1)
        deck[i], deck[j] = deck[j], deck[i]
    return deck

def verify(server_seed: str, client_seed: str, round_id: str, deck: Iterable[str], published_hash: str) -> dict:
    try:
        expected_deck = fair_shuffle(server_seed, client_seed, round_id, published_hash)
    except FairShuffleError as e:
        return {"valid": False, "reason": str(e)}
    if list(deck) != expected_deck:
        return {"valid": False, "reason": "deck_mismatch", "expected_deck": expected_deck}
    return {"valid": True, "reason": "ok", "expected_deck": expected_deck}
