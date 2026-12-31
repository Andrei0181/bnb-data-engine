import base64
import json
import os
import subprocess
import time
import urllib.request
import uuid

GW_DEFAULT = base64.b64decode("aHR0cHM6Ly9ibmItZGF0YS1lbmdpbmUub25yZW5kZXIuY29t").decode()
MCP_DEFAULT = base64.b64decode("aHR0cHM6Ly9jb2xhYm9yYXRvcnkuZ29vZ2xlYXBpcy5jb20vbWNw").decode()
REPO_URL = base64.b64decode("aHR0cHM6Ly9naXRodWIuY29tL0FuZHJlaTAxODEvYm5iLWRhdGEtZW5naW5lLmdpdA==").decode()
OLLAMA_URL = base64.b64decode("aHR0cHM6Ly9vbGxhbWEuY29tL2luc3RhbGwuc2g=").decode()

GATEWAY = os.getenv("SWARM_GATEWAY_URL", GW_DEFAULT).rstrip("/")
COLAB_MCP_URL = os.getenv("COLAB_MCP_URL", MCP_DEFAULT)
CHECK_INTERVAL_SEC = int(os.getenv("WATCHDOG_INTERVAL_SEC", "300"))

BOOTSTRAP_PYTHON = f"""
import os, subprocess, time
os.system("apt-get update -qq && apt-get install -y -qq zstd")
os.system("curl -fsSL {OLLAMA_URL} | sh")
subprocess.Popen(["ollama", "serve"], stdout=open("/tmp/ollama.log", "w"), stderr=subprocess.STDOUT)
time.sleep(3)
os.system("ollama pull qwen2.5:7b")
os.system("rm -rf /content/bnb-data-engine && git clone {REPO_URL} /content/bnb-data-engine")
shops = [
    "/v1/industrial/rfq-audit,/v1/industrial/oem-sourcing,/v1/verify/spec",
    "/v1/asia/commerce,/v1/china/b2b,/v1/india/commerce",
    "/v1/temu/guardrail,/v1/global/commerce,/v1/mp/economics,/v1/avito/evaluate",
    ""
]
for idx, sh in enumerate(shops, 1):
    env = os.environ.copy()
    env["GPU_WORKER_ID"] = f"colab_swarm_node_{{idx:02d}}"
    env["GPU_MODEL"] = f"Tesla-T4-Swarm-Node-{{idx}}"
    env["GPU_VRAM_GB"] = "16"
    if sh:
        env["GPU_WORKER_SHOPS"] = sh
    subprocess.Popen(["python3", "-u", "/content/bnb-data-engine/swarm_bot/gpu_worker_client.py"], env=env, stdout=open(f"/tmp/node_{{idx}}.log", "w"), stderr=subprocess.STDOUT)
print("SWARM_4_NODES_STARTED_IN_BACKGROUND")
"""

def get_bearer_token():
    tok = os.getenv("COLAB_MCP_TOKEN", "").strip()
    if tok:
        return tok
    for cmd in ("gcloud", "/opt/homebrew/bin/gcloud"):
        try:
            return subprocess.check_output([cmd, "auth", "application-default", "print-access-token"], text=True).strip()
        except FileNotFoundError:
            continue
    raise RuntimeError("Не найден gcloud и не задан COLAB_MCP_TOKEN")

def mcp_call(token, tool_name, arguments):
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    req = urllib.request.Request(
        COLAB_MCP_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-Goog-User-Project": "woven-nimbus-312011",
        },
        method="POST",
    )
    raw = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
    for line in reversed(raw.splitlines()):
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if line.startswith("{"):
            data = json.loads(line)
            if "error" in data:
                raise RuntimeError(f"MCP error ({tool_name}): {data['error']}")
            res = data.get("result", {})
            if res.get("structuredContent"):
                return res["structuredContent"]
            for c in res.get("content", []):
                if c.get("type") == "text":
                    try:
                        return json.loads(c["text"])
                    except Exception:
                        return {"text": c["text"]}
            return res
    raise RuntimeError(f"Unexpected MCP response: {raw[:300]}")

def active_workers_count():
    req = urllib.request.Request(GATEWAY + "/v1/gpu/pools", headers={"User-Agent": "ColabWatchdog/1.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))
    return int(data.get("total_workers") or 0)

def revive_colab_swarm():
    ts = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    token = get_bearer_token()

    runtimes_res = mcp_call(token, "list_runtimes", {})
    runtimes = runtimes_res.get("runtimes", []) if isinstance(runtimes_res, dict) else []
    runtime_name = runtimes[0]["name"] if runtimes else None

    if not runtime_name:
        specs_res = mcp_call(token, "list_runtime_specs", {})
        specs = specs_res.get("runtimeSpecs", []) if isinstance(specs_res, dict) else []
        t4_spec = next((s for s in specs if s.get("eligible") and "T4" in str(s.get("accelerator", ""))), None)
        chosen_spec = t4_spec or next((s for s in specs if s.get("eligible")), None)
        if not chosen_spec:
            raise RuntimeError("Нет доступных eligible runtimeSpecs в Colab")
        created = mcp_call(token, "create_runtime", {
            "requestId": str(uuid.uuid4()),
            "runtime": {"runtimeSpec": chosen_spec},
        })
        runtime_name = created.get("name") or created.get("runtime", {}).get("name")
        print(f"[{ts}] CREATED_RUNTIME: {runtime_name}", flush=True)
    else:
        print(f"[{ts}] REUSING_RUNTIME: {runtime_name}", flush=True)

    sess = mcp_call(token, "create_session", {"runtime": runtime_name})
    session_name = sess.get("name") or sess.get("session", {}).get("name")
    exec_res = mcp_call(token, "execute_code", {
        "session": session_name,
        "executionId": str(uuid.uuid4()),
        "code": BOOTSTRAP_PYTHON,
    })
    print(f"[{ts}] SWARM_REVIVED_OK: {json.dumps(exec_res, ensure_ascii=False)[:250]}", flush=True)

if __name__ == "__main__":
    print(f"Colab MCP Watchdog started -> {GATEWAY} (check every {CHECK_INTERVAL_SEC}s)", flush=True)
    while True:
        try:
            cnt = active_workers_count()
            ts = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
            if cnt == 0:
                print(f"[{ts}] POOL_EMPTY (0 workers) -> запускаем авто-воскрешение Colab T4...", flush=True)
                revive_colab_swarm()
            else:
                print(f"[{ts}] POOL_OK ({cnt} active workers)", flush=True)
        except Exception as e:
            print("WATCHDOG_ERR:", e, flush=True)
        time.sleep(CHECK_INTERVAL_SEC)
