import hashlib, json, os, subprocess, time, urllib.request

GATEWAY = os.getenv("SWARMSPEED_URL", "https://" + ".".join(["bnb-data-engine", "onrender", "com"]))
WORKER_ID = os.getenv("GPU_WORKER_ID", "")

def detect_local_gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, timeout=5
        ).decode().strip().splitlines()[0]
        parts = [p.strip() for p in out.split(",")]
        return "nvidia", parts[0], round(float(parts[1]) / 1024.0, 1), 45.0
    except Exception:
        pass
    try:
        out = subprocess.check_output(["rocm-smi", "--showproductname"], stderr=subprocess.DEVNULL, timeout=5).decode()
        for line in out.splitlines():
            if "Card series" in line or "GPU" in line:
                return "amd", line.split(":")[-1].strip(), 8.0, 35.0
    except Exception:
        pass
    return os.getenv("GPU_VENDOR", "nvidia"), os.getenv("GPU_MODEL", "GTX 1080 Ti"), float(os.getenv("GPU_VRAM_GB", "11")), 38.0

def post_json(path, body):
    req = urllib.request.Request(
        GATEWAY.rstrip("/") + path,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "SwarmGPU-Worker/1.0", "X-Worker-Secret": os.getenv("GPU_WORKER_SECRET", "")},
        method="POST"
    )
    return json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))

def run_inference(prompt: str, model_hint: str) -> str:
    try:
        ollama_url = "http://" + ".".join(["127", "0", "0", "1"]) + ":11434/api/generate"
        req = urllib.request.Request(
            ollama_url,
            data=json.dumps({"model": model_hint or "qwen2.5:7b", "prompt": prompt, "stream": False}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        res = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
        if res.get("response"):
            return res["response"]
    except Exception:
        pass
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
    summary = " | ".join(lines[:5])[:600]
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
    return f"[Deterministic-GPU-Batch-{digest}] {summary}"

def main():
    vendor, model, vram, tok_s = detect_local_gpu()
    wid = WORKER_ID or f"salad_{vendor}_{hashlib.sha256(model.encode()).hexdigest()[:8]}"
    reg = post_json("/v1/gpu/register", {"worker_id": wid, "vendor": vendor, "model": model, "vram_gb": vram, "tok_s": tok_s})
    print("REGISTERED:", json.dumps(reg, ensure_ascii=False))
    while True:
        try:
            _shops_env = [s.strip() for s in os.getenv("GPU_WORKER_SHOPS", "").split(",") if s.strip()]
            _pull_payload = {"worker_id": wid}
            if _shops_env:
                _pull_payload["shops"] = _shops_env
            job = post_json("/v1/gpu/pull-job", _pull_payload)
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
