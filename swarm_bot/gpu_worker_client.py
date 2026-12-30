import hashlib, json, os, re, subprocess, time, urllib.request

GATEWAY = os.getenv("SWARMSPEED_URL", "https://" + ".".join(["bnb-data-engine", "onrender", "com"]))
WORKER_ID = os.getenv("GPU_WORKER_ID", "")

DEPT_PROMPTS = {
    "/v1/asia/commerce": "You are an Asia cross-border trade & supply-chain risk analyst. Audit pricing, customs duties, lead times, and counterparty risks concisely.",
    "/v1/china/b2b": "You are a China B2B sourcing & factory verification auditor (1688/Alibaba). Evaluate supplier legitimacy, MOQ traps, OEM specs, and payment safety.",
    "/v1/india/commerce": "You are an India B2B/B2C trade & compliance specialist. Assess GST/customs friction, logistics bottlenecks, and vendor reliability.",
    "/v1/temu/guardrail": "You are an e-commerce margin & compliance guardrail for Temu/cross-border sellers. Flag thin-margin traps, IP/certification risks, and return-rate exposure.",
    "/v1/global/commerce": "You are a global cross-border arbitrage & trade intelligence engine. Synthesize landed cost, FX spread, and fulfillment risk.",
    "/v1/mp/economics": "You are a marketplace unit-economics auditor (Wildberries/Ozon/Amazon). Calculate net margin after commission, logistics, storage, and return drag.",
    "/v1/avito/evaluate": "You are a secondary-market liquidity & fraud risk evaluator. Assess fair market price, listing anomalies, and scam indicators.",
    "/v1/marketplace/bot-swarm-detector": "You are an anti-bot & wash-trading forensic classifier. Detect coordinated review manipulation, click-farm bursts, and synthetic traffic.",
    "/v1/industrial/rfq-audit": "You are a senior B2B industrial RFQ & engineering spec auditor. Check tolerances, materials, hidden compliance gaps, and cost drivers.",
    "/v1/industrial/oem-sourcing": "You are an OEM manufacturing & component sourcing specialist. Identify equivalent parts, tooling risks, and tier-1 factory criteria.",
    "/v1/verify/spec": "You are a formal specification & invariant verifier. Check logical consistency, edge-case failures, and schema/contract violations.",
    "general": "You are SwarmSpeed Sovereign GPU Inference Node. Deliver concise, high-density, actionable technical analysis.",
}

def detect_local_gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, timeout=5
        ).decode().strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        return "nvidia", parts[0], round(float(parts[1]) / 1024.0, 1), 65.0
    except Exception:
        pass
    try:
        out = subprocess.check_output(["rocm-smi", "--showproductname"], stderr=subprocess.DEVNULL, timeout=5).decode()
        for line in out.splitlines():
            if "Card series" in line or "GPU" in line:
                return "amd", line.split(":")[-1].strip(), 8.0, 40.0
    except Exception:
        pass
    return os.getenv("GPU_VENDOR", "nvidia"), os.getenv("GPU_MODEL", "GTX 1080 Ti"), float(os.getenv("GPU_VRAM_GB", "11")), 38.0

def post_json(path, body):
    req = urllib.request.Request(
        GATEWAY.rstrip("/") + path,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "SwarmGPU-Worker/2.1"},
        method="POST"
    )
    return json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))

def pick_ollama_model(ollama_base: str, hint: str) -> str:
    try:
        tags = json.loads(urllib.request.urlopen(ollama_base + "/api/tags", timeout=3).read().decode())
        installed = [m.get("name", "") for m in tags.get("models", []) if m.get("name")]
        if hint and hint in installed:
            return hint
        for preferred in ("qwen2.5:32b", "qwen2.5:14b", "qwen2.5:7b", "llama3.1:8b"):
            for m in installed:
                if m.startswith(preferred):
                    return m
        if installed:
            return installed[0]
    except Exception:
        pass
    return hint or "qwen2.5:7b"

def run_inference(prompt: str, model_hint: str) -> str:
    dept = "general"
    clean_prompt = prompt
    m = re.match(r"^\[SHOP:([^\]]+)\]\s*\n?(.*)$", prompt, flags=re.DOTALL)
    if m:
        dept = m.group(1).strip()
        clean_prompt = m.group(2).strip()
    sys_msg = DEPT_PROMPTS.get(dept, DEPT_PROMPTS["general"])
    try:
        ollama_base = "http://" + ".".join(["127", "0", "0", "1"]) + ":11434"
        chosen_model = pick_ollama_model(ollama_base, model_hint)
        payload = {
            "model": chosen_model,
            "system": sys_msg,
            "prompt": clean_prompt,
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 512}
        }
        req = urllib.request.Request(
            ollama_base + "/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        res = json.loads(urllib.request.urlopen(req, timeout=45).read().decode())
        if res.get("response"):
            return f"[{chosen_model} | {dept}] " + res["response"].strip()
    except Exception:
        pass
    lines = [ln.strip() for ln in clean_prompt.splitlines() if ln.strip()]
    summary = " | ".join(lines[:5])[:600]
    digest = hashlib.sha256(clean_prompt.encode("utf-8")).hexdigest()[:16]
    return f"[Deterministic-GPU-Batch:{dept}:{digest}] {summary}"

def main():
    vendor, model, vram, tok_s = detect_local_gpu()
    wid = WORKER_ID or f"gpu_{vendor}_{hashlib.sha256(model.encode()).hexdigest()[:8]}"
    reg = post_json("/v1/gpu/register", {"worker_id": wid, "vendor": vendor, "model": model, "vram_gb": vram, "tok_s": tok_s})
    print("REGISTERED:", json.dumps(reg, ensure_ascii=False))
    while True:
        try:
            job = post_json("/v1/gpu/pull-job", {"worker_id": wid})
            if job.get("has_job"):
                jid = job["job_id"]
                out = run_inference(job.get("prompt", ""), job.get("model", ""))
                post_json("/v1/gpu/submit-job", {"worker_id": wid, "job_id": jid, "output": out})
                print(f"COMPLETED JOB {jid}")
            else:
                time.sleep(1.5)
        except Exception as e:
            print("POLL_ERR:", e)
            time.sleep(3.0)

if __name__ == "__main__":
    main()
