"""SwarmSpeed Fair Shuffle v1 — commit-reveal provably fair deck (покер/игровые тулы)."""
import hashlib, hmac, secrets


def commit_server_seed() -> tuple[str, str]:
    """До раздачи: генерируем секрет, публикуем только его SHA-256."""
    server_seed = secrets.token_hex(32)
    seed_hash = hashlib.sha256(server_seed.encode("utf-8")).hexdigest()
    return server_seed, seed_hash


def fair_shuffle(server_seed: str, client_seed: str, round_id: str, published_hash: str) -> list[str]:
    """Проверка reveal (timing-safe) + воспроизводимая тасовка Fisher-Yates на HMAC-SHA256.

    Двусторонний сид: колода зависит и от серверного seed, и от client_seed +
    round_id, поэтому оператор не может подобрать порядок заранее, а раскрытый
    seed нельзя переиспользовать в другом раунде. Алгоритм не зависит от версии
    Python (в отличие от random.Random) — воспроизводится на любом языке.
    """
    expected = hashlib.sha256(server_seed.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(expected, published_hash):
        raise ValueError("seed reveal does not match commitment")
    deck = [r + s for r in "23456789TJQKA" for s in "shdc"]
    key = f"swarmspeed-deck/v1|{round_id}|{client_seed}|{server_seed}".encode("utf-8")
    for i in range(len(deck) - 1, 0, -1):
        j = int.from_bytes(
            hmac.new(key, str(i).encode("utf-8"), hashlib.sha256).digest()[:8], "big"
        ) % (i + 1)
        deck[i], deck[j] = deck[j], deck[i]
    return deck
