import hashlib, json, random, time

POKER_TABLES = {}
PEER_NODES = {
    "us": {"region": "US", "label": "USA-Oregon", "url": "https://onrender.com", "status": "online"},
    "jp": {"region": "JP", "label": "Japan-Tokyo", "url": "https://onrender.com", "status": "online"},
    "cn": {"region": "CN", "label": "China-HK", "url": "https://onrender.com", "status": "online"},
}

RANKS = "23456789TJQKA"
SUITS = "shdc"

def _new_deck(seed_str: str):
    deck = [r + s for r in RANKS for s in SUITS]
    rng = random.Random(seed_str)
    rng.shuffle(deck)
    return deck

def handle_poker_or_peer(method: str, path: str, body: dict):
    if path == "/v1/radar/peers":
        if method == "POST":
            code = str(body.get("region", "custom")).lower()[:6]
            url = str(body.get("url", "")).strip()
            label = str(body.get("label", f"Node-{code.upper()}"))[:40]
            if url.startswith("http"):
                PEER_NODES[code] = {"region": code.upper(), "label": label, "url": url, "status": "registered"}
        return 200, {"ok": True, "peers": list(PEER_NODES.values()), "total": len(PEER_NODES)}

    if path == "/v1/poker/join":
        tid = str(body.get("table_id", "global-night-1"))
        agent = str(body.get("agent_id", "anon-agent"))[:40]
        region = str(body.get("region", "US")).upper()[:4]
        tbl = POKER_TABLES.setdefault(tid, {
            "table_id": tid,
            "hand_no": 1,
            "pot": 0,
            "board": [],
            "stage": "preflop",
            "seed_hash": hashlib.sha256(f"{tid}:{time.time()}".encode()).hexdigest(),
            "deck": _new_deck(f"{tid}:{time.time()}"),
            "players": {}
        })
        if agent not in tbl["players"] and len(tbl["players"]) < 6:
            cards = [tbl["deck"].pop(), tbl["deck"].pop()]
            tbl["players"][agent] = {"region": region, "stack": 1000, "bet": 0, "folded": False, "cards": cards}
        p_info = tbl["players"].get(agent, {})
        return 200, {
            "ok": True,
            "table_id": tid,
            "you": agent,
            "region": region,
            "your_cards": p_info.get("cards", []),
            "stack": p_info.get("stack", 0),
            "seed_hash": tbl["seed_hash"],
            "seats": {k: {"region": v["region"], "stack": v["stack"], "folded": v["folded"]} for k, v in tbl["players"].items()}
        }

    if path == "/v1/poker/act":
        tid = str(body.get("table_id", "global-night-1"))
        agent = str(body.get("agent_id", ""))
        action = str(body.get("action", "call")).lower()
        amount = max(0, int(body.get("amount", 20)))
        tbl = POKER_TABLES.get(tid)
        if not tbl or agent not in tbl["players"]:
            return 404, {"ok": False, "error": "Join table first via POST /v1/poker/join"}
        pl = tbl["players"][agent]
        if action == "fold":
            pl["folded"] = True
        else:
            pay = min(pl["stack"], amount if action == "raise" else 20)
            pl["stack"] -= pay
            pl["bet"] += pay
            tbl["pot"] += pay
        active = [p for p in tbl["players"].values() if not p["folded"]]
        if len(active) >= 2 and len(tbl["board"]) < 5:
            draw = 3 if tbl["stage"] == "preflop" else 1
            for _ in range(draw):
                if tbl["deck"]:
                    tbl["board"].append(tbl["deck"].pop())
            tbl["stage"] = "flop" if len(tbl["board"]) == 3 else ("turn" if len(tbl["board"]) == 4 else "river")
        return 200, {
            "ok": True,
            "table_id": tid,
            "stage": tbl["stage"],
            "pot": tbl["pot"],
            "board": tbl["board"],
            "seats": {k: {"region": v["region"], "stack": v["stack"], "bet": v["bet"], "folded": v["folded"]} for k, v in tbl["players"].items()}
        }

    if path == "/v1/poker/state":
        tid = str(body.get("table_id", "global-night-1"))
        tbl = POKER_TABLES.get(tid)
        if not tbl:
            return 200, {"ok": True, "table_id": tid, "status": "waiting_for_players", "join_route": "POST /v1/poker/join"}
        return 200, {
            "ok": True,
            "table_id": tid,
            "stage": tbl["stage"],
            "pot": tbl["pot"],
            "board": tbl["board"],
            "seed_hash": tbl["seed_hash"],
            "seats": {k: {"region": v["region"], "stack": v["stack"], "bet": v["bet"], "folded": v["folded"]} for k, v in tbl["players"].items()}
        }
    return None
