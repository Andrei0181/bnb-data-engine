import hashlib, json, random, urllib.request

URL = "https://bnb-data-engine.onrender.com/v1/poker/state"
HEADERS = {"X-Demo-Key": "swarm-trial-2026"}

def get_state():
    req = urllib.request.Request(URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def verify(state):
    seed_hash   = state.get("seed_hash")
    seed_reveal = state.get("seed_reveal")
    if not seed_hash or not seed_reveal:
        return {"ok": False, "reason": "seed_hash or seed_reveal not published yet",
                "seed_hash": seed_hash, "seed_reveal": seed_reveal}
    h = hashlib.sha256(seed_reveal.encode()).hexdigest()
    commit_ok = (h == seed_hash)
    deck = [r+s for r in "23456789TJQKA" for s in "shdc"]
    random.Random(seed_reveal).shuffle(deck)
    return {"ok": commit_ok, "seed_hash": seed_hash, "seed_reveal": seed_reveal,
            "sha256_ok": commit_ok, "deck_top5": deck[:5], "deck_len": len(deck)}

if __name__ == "__main__":
    st = get_state()
    print("table_id:", st.get("table_id"), "stage:", st.get("stage"),
          "hand_no:", st.get("hand_no"))
    print(json.dumps(verify(st), ensure_ascii=False, indent=2))
