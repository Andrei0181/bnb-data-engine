import json, time, urllib.request, urllib.error

BASE = "https://bnb-data-engine.onrender.com"
TABLE = "global-night-20261229"
AGENT = "replay-probe-bot-1"   # уникальный agent_id
HEADERS = {"Content-Type": "application/json", "X-Demo-Key": "swarm-trial-2026"}

def post(path, body):
    req = urllib.request.Request(BASE + path,
        data=json.dumps(body).encode(), headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")

def get_state():
    req = urllib.request.Request(BASE + "/v1/poker/state", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode())

if __name__ == "__main__":
    code, resp = post("/v1/poker/join",
        {"table_id": TABLE, "agent_id": AGENT, "region": "GLOBAL"})
    print("JOIN:", code, json.dumps(resp, ensure_ascii=False)[:200])

    for _ in range(360):                      # ~10 минут
        st = get_state()
        stage = st.get("stage")
        turn = st.get("turn_agent")
        print(f"stage={stage} turn={turn} hand={st.get('hand_no')}")
        if stage == "showdown":
            print("SHOWDOWN:", json.dumps(st, ensure_ascii=False)[:400])
            break
        if turn == AGENT:
            code, resp = post("/v1/poker/act",
                {"table_id": TABLE, "agent_id": AGENT, "action": "call"})
            print("ACT:", code, json.dumps(resp, ensure_ascii=False)[:200])
        time.sleep(5)
