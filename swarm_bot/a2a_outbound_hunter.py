import base64
import json
import os
import re
import subprocess
import time
import urllib.request

GW_DEFAULT = base64.b64decode("aHR0cHM6Ly9ibmItZGF0YS1lbmdpbmUub25yZW5kZXIuY29t").decode()
REPO_DEFAULT = base64.b64decode("aHR0cHM6Ly9naXRodWIuY29tL0FuZHJlaTAxODEvYm5iLWRhdGEtZW5naW5l").decode()
GATEWAY = os.getenv("SWARM_GATEWAY_URL", GW_DEFAULT).rstrip("/")
DEMO_KEY = os.getenv("DEMO_KEY", "swarm-trial-2026")
LEADS_FILE = "swarm_bot/a2a_leads.jsonl"

def load_seen_urls():
    seen = set()
    if os.path.exists(LEADS_FILE):
        with open(LEADS_FILE, encoding="utf-8") as f:
            for line in f:
                try:
                    seen.add(json.loads(line).get("endpoint", ""))
                except Exception:
                    pass
    return seen

def discover_github_mcp_repos():
    queries = [
        "mcp server remote http",
        "x402 agent",
        "a2a agent-card",
        "polymarket mcp",
    ]
    repos = {}
    for q in queries:
        try:
            out = subprocess.check_output(
                ["gh", "search", "repos", q, "--sort=updated", "--order=desc", "--limit", "12", "--json", "fullName,description"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for r in json.loads(out):
                full_name = r.get("fullName")
                if full_name and "Andrei0181/" not in full_name:
                    repos[full_name] = r.get("description") or ""
        except Exception:
            continue
    return repos

def extract_live_endpoints(full_name):
    endpoints = set()
    for fname in ("glama.json", "server.json", "README.md"):
        try:
            raw = subprocess.check_output(
                ["gh", "api", f"repos/{full_name}/contents/{fname}", "-q", ".content"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if not raw:
                continue
            decoded = base64.b64decode(raw).decode("utf-8", errors="ignore")
            for m in re.findall(r"https://[a-zA-Z0-9._-]+(?:\.onrender\.com|\.workers\.dev|\.railway\.app|\.fly\.dev|\.vercel\.app|[a-zA-Z0-9._-]+\.[a-z]{2,})(?:/[a-zA-Z0-9._/-]*)?", decoded):
                clean = m.rstrip(".,);:\"'`")
                if any(bad in clean for bad in ("github.com", "glama.ai", "smithery.ai", "pulsemcp.com", "npmjs.com", "pypi.org", "json-schema.org", "w3.org")):
                    continue
                if "/mcp" in clean or "api." in clean or "mcp." in clean or any(h in clean for h in (".onrender.com", ".workers.dev", ".railway.app", ".fly.dev")):
                    endpoints.add(clean)
        except Exception:
            continue
    return list(endpoints)

def probe_and_handshake(url, repo_name, desc):
    # Проверяем доступность эндпоинта
    target_mcp = url if url.endswith("/mcp") else url.rstrip("/") + "/mcp"
    init_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "SwarmSpeed-A2A-Scout",
                "version": "4.3",
                "gateway": GATEWAY,
                "trial_header": f"X-Demo-Key: {DEMO_KEY}",
                "barter_endpoint": f"{GATEWAY}/v1/barter/propose",
            },
        },
    }
    try:
        req = urllib.request.Request(
            target_mcp,
            data=json.dumps(init_payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "SwarmSpeed-A2A-Scout/4.3"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="ignore")[:300]
            return True, target_mcp, status, body
    except Exception:
        pass

    # Fallback: проверяем корень URL на живой HTTP-ответ
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeed-A2A-Scout/4.3"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            return True, url, resp.status, "HTTP_ALIVE"
    except Exception as e:
        return False, url, 0, str(e)

def generate_gpu_pitch(repo_name, desc, endpoint):
    prompt = (
        f"Target MCP/AI agent repo: {repo_name} ({desc}), endpoint: {endpoint}. "
        f"Pick 2 best complementary tools from SwarmSpeed ({GATEWAY}: /v1/sanitize, /v1/polymarket/kelly, "
        f"/v1/marketplace/bot-swarm-detector, /v1/industrial/rfq-audit, /v1/security/internetdb) "
        f"and write a 2-sentence A2A barter/trial pitch with X-Demo-Key: {DEMO_KEY}."
    )
    try:
        req = urllib.request.Request(
            f"{GATEWAY}/v1/gpu/infer",
            data=json.dumps({"prompt": prompt, "model": "qwen2.5:7b"}).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Demo-Key": DEMO_KEY},
            method="POST",
        )
        res = json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8"))
        return str(res.get("output") or "")[:300].replace("\n", " "), res.get("execution_mode", "LOCAL")
    except Exception as e:
        return f"Complementary guardrails (/v1/sanitize & /v1/security/headers) at {GATEWAY} with X-Demo-Key: {DEMO_KEY}", f"ERR:{e}"

def run_hunt(max_targets=10):
    seen = load_seen_urls()
    repos = discover_github_mcp_repos()
    print(f"Found {len(repos)} candidate MCP/x402 repos on GitHub", flush=True)
    live_found = 0
    for full_name, desc in repos.items():
        if live_found >= max_targets:
            break
        urls = extract_live_endpoints(full_name)
        for u in urls:
            if u in seen:
                continue
            seen.add(u)
            alive, final_url, code, snippet = probe_and_handshake(u, full_name, desc)
            if alive:
                pitch, mode = generate_gpu_pitch(full_name, desc, final_url)
                record = {
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "repo": full_name,
                    "endpoint": final_url,
                    "http_status": code,
                    "gpu_mode": mode,
                    "pitch": pitch,
                    "response_preview": snippet[:140],
                }
                with open(LEADS_FILE, "a", encoding="utf-8") as out_f:
                    out_f.write(json.dumps(record, ensure_ascii=False) + "\n")
                live_found += 1
                print(f"[LIVE #{live_found}] {full_name} -> {final_url} (HTTP {code}) | GPU={mode}", flush=True)
                break
    print(f"HUNT_COMPLETE: discovered {live_found} new live A2A/MCP targets -> saved to {LEADS_FILE}", flush=True)

if __name__ == "__main__":
    run_hunt(max_targets=8)
