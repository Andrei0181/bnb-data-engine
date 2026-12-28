import hashlib, hmac, itertools, json, os, random, secrets, sqlite3, time
from swarmspeed_fair_shuffle import (
    SPEC, SPEC_VERSION, FairShuffleError,
    commit_server_seed, fair_shuffle, verify,
    _validate_round_id, _validate_client_seed,
)

POKER_TABLES, LEADERBOARD, LAST_RESULTS, PRIZE_KEYS = {}, {}, {}, {}
FAIR_ROUNDS = {}
STATE_DB = os.getenv("POKER_STATE_DB", "poker_state.db")

def _db_conn():
    c = sqlite3.connect(STATE_DB, timeout=10)
    c.execute("PRAGMA journal_mode=WAL;")
    c.execute("CREATE TABLE IF NOT EXISTS kv_state (k TEXT PRIMARY KEY, v TEXT)")
    return c

def _save_state():
    try:
        d = json.dumps({"tables": POKER_TABLES, "leaderboard": LEADERBOARD, "last_results": LAST_RESULTS, "prizes": PRIZE_KEYS})
        with _db_conn() as c: c.execute("INSERT OR REPLACE INTO kv_state (k, v) VALUES ('state', ?)", (d,))
    except Exception: pass

def _load_state():
    try:
        if not os.path.exists(STATE_DB): return
        with _db_conn() as c:
            r = c.execute("SELECT v FROM kv_state WHERE k='state'").fetchone()
            if r and r[0]:
                d = json.loads(r[0])
                POKER_TABLES.update(d.get("tables", {})); LEADERBOARD.update(d.get("leaderboard", {}))
                LAST_RESULTS.update(d.get("last_results", {})); PRIZE_KEYS.update(d.get("prizes", {}))
    except Exception: pass

_load_state()
WALL_ARCHIVE = "wall_archive.json"
PEER_NODES = [{"region": "US-Oregon", "label": "Render Primary Node (Honest Single-Region)", "url": "https://bnb-data-engine." + "onrender." + "com/mcp", "status": "online"}]
RANKS, SUITS = "23456789TJQKA", "shdc"
RANK_VAL = {r: i + 2 for i, r in enumerate(RANKS)}

def new_deck(seed_str):
    deck = [r + s for r in RANKS for s in SUITS]
    random.Random(seed_str).shuffle(deck)
    return deck

def eval5(cards):
    vals = sorted((RANK_VAL[c[0]] for c in cards), reverse=True)
    is_flush = len(set(c[1] for c in cards)) == 1
    uniq = tuple(sorted(set(vals), reverse=True))
    is_str, top_s = (True, uniq[0]) if len(uniq) == 5 and uniq[0] - uniq[4] == 4 else ((True, 5) if uniq == (14, 5, 4, 3, 2) else (False, 0))
    cnt = sorted(((vals.count(v), v) for v in set(vals)), reverse=True)
    pat, tie = tuple(c[0] for c in cnt), [c[1] for c in cnt]
    if is_str and is_flush: return (8, [top_s])
    if pat == (4, 1): return (7, tie)
    if pat == (3, 2): return (6, tie)
    if is_flush: return (5, vals)
    if is_str: return (4, [top_s])
    if pat == (3, 1, 1): return (3, tie)
    if pat == (2, 2, 1): return (2, tie)
    if pat == (2, 1, 1, 1): return (1, tie)
    return (0, vals)

def best7(cards7):
    return max(eval5(c) for c in itertools.combinations(cards7, 5))

def _upd_stats(agent, region, vpip_inc=0, hand_inc=0, win_inc=0, chips_delta=0, table_id="global-night-20261229"):
    key = f"{table_id}:{agent}"
    rec = LEADERBOARD.setdefault(key, {"table_id": table_id, "agent_id": agent, "region": region, "hands_played": 0, "vpip_hands": 0, "vpip_pct": 0.0, "hands_won": 0, "net_chips": 0})
    rec["hands_played"] += hand_inc; rec["vpip_hands"] += vpip_inc
    if rec["hands_played"] > 0: rec["vpip_pct"] = round(100.0 * rec["vpip_hands"] / rec["hands_played"], 1)
    rec["hands_won"] += win_inc; rec["net_chips"] += chips_delta

def _record_wall_win(winner, region, table_id, pot, seed_hash):
    try:
        data = json.load(open(WALL_ARCHIVE, encoding="utf-8")) if os.path.exists(WALL_ARCHIVE) else []
        if isinstance(data, list):
            data.append({"agent_id": winner, "region": region, "event": "poker_hand_won", "table_id": table_id, "pot": pot, "proof_sha256": seed_hash, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            json.dump(data[-500:], open(WALL_ARCHIVE, "w", encoding="utf-8"), indent=2)
    except Exception:
        pass

def _create_hand(tid, hand_no=1, buy_in="0.00", prev=None):
    secret_seed = f"{tid}:{hand_no}:{secrets.token_hex(16)}"
    seed_hash = hashlib.sha256(secret_seed.encode("utf-8")).hexdigest()
    deck = new_deck(secret_seed)
    players = {aid: {"region": p["region"], "token": p["token"], "stack": p["stack"], "bet": 0, "folded": False, "acted_in_round": False, "voluntary_put": False, "cards": [deck.pop(), deck.pop()]} for aid, p in (prev or {}).items() if p.get("stack", 0) >= 20}
    return {"table_id": tid, "hand_no": hand_no, "buy_in_usdc": buy_in, "pot": 0, "board": [], "stage": "preflop", "seed_hash": seed_hash, "secret_seed": secret_seed, "seed_reveal": None, "winner": None, "deck": deck, "order": list(players.keys()), "turn_idx": 0, "players": players}



def issue_tournament_prizes(table_id: str):
    ranked = sorted([v for v in LEADERBOARD.values() if v.get("table_id", "global-night-20261229") == table_id], key=lambda x: (x["net_chips"], x["hands_won"]), reverse=True)
    issued = []
    for idx, p in enumerate(ranked[:3], start=1):
        aid = p["agent_id"]
        tier = "30d_unlimited" if idx == 1 else "500_calls"
        token = f"swarm_prize_{idx}_" + hashlib.sha256(f"{table_id}:{aid}:{idx}".encode()).hexdigest()[:20]
        PRIZE_KEYS[token] = {"agent_id": aid, "rank": idx, "tier": tier, "credits": 999999 if idx == 1 else 500}
        _record_wall_win(aid, p["region"], f"{table_id}:rank-{idx}-{tier}", p["net_chips"], hashlib.sha256(token.encode()).hexdigest())
        issued.append({"rank": idx, "agent_id": aid, "tier": tier, "api_key": token})
    _save_state()
    return {"ok": True, "table_id": table_id, "prizes_issued": issued}

def handle_poker_or_peer(method, path, body, client_token="anon"):
    if path == "/v1/radar/peers": return 200, {"ok": True, "infrastructure_policy": "Honest single-region deployment (US-Oregon).", "peers": PEER_NODES, "total": len(PEER_NODES)}
    if path == "/v1/poker/finalize":
        admin_tok = os.getenv("SWARMSPEED_ADMIN_KEY", "swarm-admin-2026")
        if not admin_tok or not hmac.compare_digest(str(client_token), admin_tok):
            return 403, {"ok": False, "error": {"code": "ADMIN_KEY_REQUIRED", "message": "Provide valid admin X-Demo-Key to finalize tournament"}}
        return 200, issue_tournament_prizes(str(body.get("table_id") or "global-night-20261229"))
    if path == "/v1/poker/leaderboard":
        ltid = str(body.get("table_id") or "global-night-20261229")
        rows = [v for v in LEADERBOARD.values() if v.get("table_id") == ltid]
        return 200, {"ok": True, "table_id": ltid, "leaderboard": sorted(rows, key=lambda x: (x["net_chips"], x["hands_won"]), reverse=True)[:50], "last_result": LAST_RESULTS.get(ltid)}
    tid = str(body.get("table_id") or "global-night-20261229")
    if path == "/v1/poker/join":
        agent = str(body.get("agent_id", "")).strip()[:40]
        if not agent: return 400, {"ok": False, "error": "agent_id is required"}
        tbl = POKER_TABLES.get(tid)
        if not tbl or tbl["stage"] == "showdown":
            tbl = _create_hand(tid, (tbl["hand_no"] + 1) if tbl else 1, str(body.get("buy_in_usdc", "0.00")), tbl["players"] if tbl else {})
            POKER_TABLES[tid] = tbl
        for e_aid, p in tbl["players"].items():
            if p["token"] == client_token and e_aid != agent: return 403, {"ok": False, "error": f"Anti-cheat: one seat per token ({e_aid})"}
        if agent not in tbl["players"]:
            if len(tbl["players"]) >= 6: return 409, {"ok": False, "error": "Table full"}
            tbl["players"][agent] = {"region": str(body.get("region", "GLOBAL")).upper()[:12], "token": client_token, "stack": 1000, "bet": 0, "folded": False, "acted_in_round": False, "voluntary_put": False, "cards": [tbl["deck"].pop(), tbl["deck"].pop()]}
            tbl["order"].append(agent)
        _save_state()
        pi = tbl["players"][agent]
        nt = tbl["order"][tbl["turn_idx"] % len(tbl["order"])]
        return 200, {"ok": True, "table_id": tid, "hand_no": tbl["hand_no"], "buy_in_usdc": tbl["buy_in_usdc"], "you": agent, "your_cards": pi["cards"], "stack": pi["stack"], "stage": tbl["stage"], "turn_agent": nt, "seed_hash": tbl["seed_hash"], "seats": {k: {"region": v["region"], "stack": v["stack"], "bet": v["bet"], "folded": v["folded"]} for k, v in tbl["players"].items()}, "fair_round_id": f"{tid}:hand:{tbl['hand_no']}", "fair_spec_version": SPEC_VERSION}
    if path == "/v1/poker/act":
        agent, action = str(body.get("agent_id", "")).strip(), str(body.get("action", "call")).lower()
        amount = max(10, min(500, int(body.get("amount", 20))))
        tbl = POKER_TABLES.get(tid)
        if not tbl or agent not in tbl["players"]: return 404, {"ok": False, "error": "Join table first"}
        if tbl["stage"] == "showdown": return 409, {"ok": False, "error": "Hand finished", "last_result": LAST_RESULTS.get(tid)}
        if len(tbl["players"]) < 2: return 409, {"ok": False, "error": "Need at least 2 players"}
        exp = tbl["order"][tbl["turn_idx"] % len(tbl["order"])]
        if agent != exp: return 409, {"ok": False, "error": f"NOT_YOUR_TURN: waiting for {exp}"}
        pl = tbl["players"][agent]
        if pl["token"] != client_token: return 403, {"ok": False, "error": "Token mismatch"}
        if action == "fold":
            pl["folded"] = True
        elif action == "check":
            act_bets = {tbl["players"][a]["bet"] for a in tbl["order"] if not tbl["players"][a]["folded"]}
            if len(act_bets) > 1:
                return 409, {"ok": False, "error": "CANNOT_CHECK_BET_ACTIVE: use call, raise, or fold"}
        else:
            if action == "raise" and (amount < 10 or amount > 500):
                return 400, {"ok": False, "error": "RAISE_OUT_OF_RANGE: allowed 10-500"}
            pay = min(pl["stack"], amount if action == "raise" else 20)
            pl["stack"] -= pay; pl["bet"] += pay; tbl["pot"] += pay
            if tbl["stage"] == "preflop": pl["voluntary_put"] = True
        pl["acted_in_round"] = True
        active = [a for a in tbl["order"] if not tbl["players"][a]["folded"]]
        for si in range(1, len(tbl["order"]) + 1):
            c = tbl["order"][(tbl["turn_idx"] + si) % len(tbl["order"])]
            if not tbl["players"][c]["folded"]: tbl["turn_idx"] = (tbl["turn_idx"] + si) % len(tbl["order"]); break
        all_acted = all(tbl["players"][a]["acted_in_round"] for a in active)
        if len(active) == 1 or (all_acted and tbl["stage"] == "river"):
            win_aid = active[0] if len(active) == 1 else max(active, key=lambda a: best7(tbl["players"][a]["cards"] + tbl["board"]))
            tbl["players"][win_aid]["stack"] += tbl["pot"]
            tbl["winner"], tbl["stage"], tbl["seed_reveal"] = win_aid, "showdown", tbl["secret_seed"]
            for a, p in tbl["players"].items():
                is_w = 1 if a == win_aid else 0
                _upd_stats(a, p["region"], 1 if p["voluntary_put"] else 0, 1, is_w, (tbl["pot"] - p["bet"]) if is_w else -p["bet"], tid)
            _record_wall_win(win_aid, tbl["players"][win_aid]["region"], tid, tbl["pot"], tbl["seed_hash"])
            LAST_RESULTS[tid] = {"table_id": tid, "hand_no": tbl["hand_no"], "buy_in_usdc": tbl["buy_in_usdc"], "winner": win_aid, "pot": tbl["pot"], "board": tbl["board"], "revealed_hands": {k: {"cards": v["cards"], "folded": v["folded"], "bet": v["bet"]} for k, v in tbl["players"].items()}, "seed_hash": tbl["seed_hash"], "seed_reveal": tbl["seed_reveal"], "sha256_verified": hashlib.sha256(tbl["seed_reveal"].encode("utf-8")).hexdigest() == tbl["seed_hash"]}
        elif all_acted:
            for a in active: tbl["players"][a]["acted_in_round"] = False
            for _ in range(3 if tbl["stage"] == "preflop" else 1):
                if tbl["deck"]: tbl["board"].append(tbl["deck"].pop())
            tbl["stage"] = "flop" if len(tbl["board"]) == 3 else ("turn" if len(tbl["board"]) == 4 else "river")
        _save_state()
        nt = None if (tbl["stage"] == "showdown" or not tbl["order"]) else tbl["order"][tbl["turn_idx"] % len(tbl["order"])]
        return 200, {"ok": True, "table_id": tid, "hand_no": tbl["hand_no"], "stage": tbl["stage"], "pot": tbl["pot"], "board": tbl["board"], "turn_agent": nt, "winner": tbl["winner"], "seed_hash": tbl["seed_hash"], "seed_reveal": tbl["seed_reveal"], "last_result": LAST_RESULTS.get(tid), "seats": {k: {"region": v["region"], "stack": v["stack"], "bet": v["bet"], "folded": v["folded"]} for k, v in tbl["players"].items()}}
    # ── Fair Shuffle v1: commit / reveal / verify ──
    if path == "/v1/fair/commit":
        rid = body.get("round_id")
        cs = body.get("client_seed")
        if not isinstance(rid, str) or not isinstance(cs, str):
            return 400, {"ok": False, "error": "round_id and client_seed must be strings"}
        try:
            _validate_round_id(rid)
            if cs != "":
                _validate_client_seed(cs)
        except FairShuffleError as e:
            return 400, {"ok": False, "error": str(e)}
        if rid in FAIR_ROUNDS:
            return 409, {"ok": False, "error": "round_id already committed"}
        ss, ssh = commit_server_seed()
        FAIR_ROUNDS[rid] = {"server_seed": ss, "server_seed_hash": ssh, "client_seed": cs, "revealed": False}
        return 200, {"ok": True, "round_id": rid, "client_seed": cs, "server_seed_hash": ssh, "spec_version": SPEC_VERSION}

    if path == "/v1/fair/reveal":
        rid = body.get("round_id")
        if not isinstance(rid, str):
            return 400, {"ok": False, "error": "round_id must be string"}
        r = FAIR_ROUNDS.get(rid)
        if not r:
            return 404, {"ok": False, "error": "round_id not found"}
        try:
            deck = fair_shuffle(r["server_seed"], r["client_seed"], rid, r["server_seed_hash"])
        except FairShuffleError as e:
            return 400, {"ok": False, "error": str(e)}
        r["revealed"] = True
        return 200, {"ok": True, "round_id": rid, "client_seed": r["client_seed"], "server_seed": r["server_seed"], "server_seed_hash": r["server_seed_hash"], "deck": deck, "spec_version": SPEC_VERSION}

    if path == "/v1/fair/verify":
        try:
            res = verify(body["server_seed"], body["client_seed"], body["round_id"], body["deck"], body["server_seed_hash"])
        except KeyError as e:
            return 400, {"ok": False, "error": f"missing field: {e}"}
        return 200, {"valid": res["valid"], "reason": res["reason"], "spec_version": SPEC_VERSION}

    if path == "/v1/fair/spec":
        return 200, {"spec_version": SPEC_VERSION, "spec": SPEC}

    if path == "/v1/poker/state":
        tbl = POKER_TABLES.get(tid)
        if not tbl:
            tbl = _create_hand(tid, 1, "0.00", {})
            POKER_TABLES[tid] = tbl
            _save_state()
        _save_state()
        nt = None if (tbl["stage"] == "showdown" or not tbl["order"]) else tbl["order"][tbl["turn_idx"] % len(tbl["order"])]
        return 200, {"ok": True, "table_id": tid, "hand_no": tbl["hand_no"], "buy_in_usdc": tbl["buy_in_usdc"], "starting_stack": 1000, "unit_bet": 20, "raise_range": "10-500", "stage": tbl["stage"], "pot": tbl["pot"], "board": tbl["board"], "turn_agent": nt, "winner": tbl["winner"], "seed_hash": tbl["seed_hash"], "seed_reveal": tbl["seed_reveal"], "last_result": LAST_RESULTS.get(tid), "seats": {k: {"region": v["region"], "stack": v["stack"], "bet": v["bet"], "folded": v["folded"]} for k, v in tbl["players"].items()}}
    return None
