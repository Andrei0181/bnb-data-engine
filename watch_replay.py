import hashlib, json, random, time, urllib.request

URL = "https://bnb-data-engine.onrender.com/v1/poker/state"
HEADERS = {"X-Demo-Key": "swarm-trial-2026"}
LOG = "replay_log.jsonl"

def get_state():
    req = urllib.request.Request(URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def verify(state):
    sh, sr = state.get("seed_hash"), state.get("seed_reveal")
    if not sh or not sr:
        return {"ok": False, "reason": "awaiting_reveal", "seed_hash": sh}
    h = hashlib.sha256(sr.encode()).hexdigest()
    deck = [r+s for r in "23456789TJQKA" for s in "shdc"]
    random.Random(sr).shuffle(deck)
    return {"ok": h == sh, "seed_hash": sh, "seed_reveal": sr,
            "sha256_ok": h == sh, "deck_top5": deck[:5]}

if __name__ == "__main__":
    st = get_state()
    rec = {"ts": time.time(), "table_id": st.get("table_id"),
           "hand_no": st.get("hand_no"), "stage": st.get("stage"),
           "verify": verify(st)}
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False, indent=2))
