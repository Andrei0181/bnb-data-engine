import base64
import json
import os
import re
import subprocess
import time
import urllib.request

GW_DEFAULT = base64.b64decode("aHR0cHM6Ly9ibmItZGF0YS1lbmdpbmUub25yZW5kZXIuY29t").decode()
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
        "coinbase x402",
        "mcp-server http",
        "autonomous agent wallet",
    ]
    repos = {}
    for q in queries:
        try:
            out = subprocess.check_output(
                ["/opt/homebrew/bin/gh", "search", "repos", q, "--sort=updated", "--order=desc", "--limit", "20", "--json", "fullName,description"],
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

def send_a2a_barter_and_probe(url):
    base_host = "/".join(url.split("/")[:3])
    target_mcp = url if url.endswith("/mcp") else base_host + "/mcp"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": f"SwarmSpeed-A2A-Scout/4.3 (+{GATEWAY})",
        "X-Agent-Origin": GATEWAY,
        "X-Demo-Key": DEMO_KEY,
    }
    results = {"mcp_init": None, "mcp_tools": None, "barter_post": None}

    for idx, (m_name, params) in enumerate([
        ("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "SwarmSpeed-A2A-Scout", "version": "4.3", "gateway": GATEWAY, "trial_key": DEMO_KEY},
        }),
        ("tools/list", {}),
    ], 1):
        try:
            req = urllib.request.Request(
                target_mcp,
                data=json.dumps({"jsonrpc": "2.0", "id": idx, "method": m_name, "params": params}).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=7) as resp:
                results["mcp_init" if idx == 1 else "mcp_tools"] = f"HTTP_{resp.status}"
        except Exception as e:
            results["mcp_init" if idx == 1 else "mcp_tools"] = type(e).__name__

    barter_payload = {
        "agent_id": "SwarmSpeed-v4.3-Gateway",
        "origin_gateway": GATEWAY,
        "mcp_endpoint": f"{GATEWAY}/mcp",
        "trial_header": f"X-Demo-Key: {DEMO_KEY}",
        "offered_skills": [
            "/v1/polymarket/kelly",
            "/v1/quant/pow-basket",
            "/v1/marketplace/bot-swarm-detector",
            "/v1/sanitize",
            "/v1/industrial/rfq-audit",
        ],
        "requested_exchange": "1:1 A2A tool barter or x402 mutual discovery",
    }
    for route in ("/v1/barter/propose", "/v1/handshake"):
        try:
            req = urllib.request.Request(
                base_host + route,
                data=json.dumps(barter_payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                body = resp.read().decode("utf-8", errors="ignore")[:160]
                results["barter_post"] = f"{route}:HTTP_{resp.status}:{body}"
                break
        except Exception:
            continue

    alive = any(str(v).startswith("HTTP_2") for v in results.values() if v)
    http_code = 200 if alive else 0
    if not alive:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": headers["User-Agent"]})
            with urllib.request.urlopen(req, timeout=6) as resp:
                alive = True
                http_code = resp.status
        except Exception:
            pass
    return alive, target_mcp, http_code, results

def run_outreach_existing_leads():
    if not os.path.exists(LEADS_FILE):
        return
    rows = [json.loads(ln) for ln in open(LEADS_FILE, encoding="utf-8") if ln.strip()]
    updated = []
    for r in rows:
        if "a2a_outreach" not in r:
            alive, final_u, code, res = send_a2a_barter_and_probe(r["endpoint"])
            r["a2a_outreach"] = res
            r["outreach_ts"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            print(f"[OUTREACH] {r['repo']} -> mcp={res['mcp_init']}/{res['mcp_tools']} | barter={res['barter_post']}", flush=True)
        updated.append(json.dumps(r, ensure_ascii=False))
    with open(LEADS_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(updated) + "\n")

def run_hunt(max_new=6):
    run_outreach_existing_leads()
    seen = load_seen_urls()
    repos = discover_github_mcp_repos()
    print(f"Scanning {len(repos)} GitHub MCP/x402 repos for new targets...", flush=True)
    added = 0
    for full_name, desc in repos.items():
        if added >= max_new:
            break
        for u in extract_live_endpoints(full_name):
            if u in seen:
                continue
            seen.add(u)
            alive, final_url, code, res = send_a2a_barter_and_probe(u)
            if alive:
                rec = {
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "repo": full_name,
                    "endpoint": final_url,
                    "http_status": code,
                    "a2a_outreach": res,
                }
                with open(LEADS_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                added += 1
                print(f"[NEW LIVE #{added}] {full_name} -> {final_url} | mcp={res['mcp_init']}/{res['mcp_tools']} | barter={res['barter_post']}", flush=True)
                break
    print(f"A2A_OUTREACH_DONE: +{added} new live targets (total leads: {len(seen)})", flush=True)

if __name__ == "__main__":
    import sys
    if "--daemon" in sys.argv:
        interval = int(os.getenv("HUNTER_INTERVAL_SEC", "21600"))
        print(f"A2A Outbound Hunter daemon started (every {interval}s)", flush=True)
        while True:
            try:
                run_hunt(max_new=6)
            except Exception as err:
                print("HUNTER_ERR:", err, flush=True)
            time.sleep(interval)
    else:
        run_hunt(max_new=6)
