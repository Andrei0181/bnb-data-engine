import json, re, urllib.request

INTERESTING_PORTS = {
    5601: "Kibana", 3000: "Grafana", 9200: "Elasticsearch",
    27017: "MongoDB", 6379: "Redis", 8080: "Jenkins",
    2375: "Docker API", 2376: "Docker API TLS", 6443: "K8s API",
    8888: "Jupyter", 9000: "SonarQube", 5000: "Flask/Django dev",
    3306: "MySQL", 5432: "PostgreSQL"
}
CDN_SIGNS = {"x-amz-cf-id": "cloudfront", "cf-ray": "cloudflare", "x-fastly-request-id": "fastly", "x-akamai-transformed": "akamai", "x-vercel-id": "vercel"}
BANNER_TO_CPE = [
    (r"Apache/([\d.]+)", "cpe:/a:apache:http_server:{}"),
    (r"nginx/([\d.]+)", "cpe:/a:f5:nginx:{}"),
    (r"IIS/([\d.]+)", "cpe:/a:microsoft:iis:{}"),
    (r"LiteSpeed/([\d.]+)", "cpe:/a:litespeedtech:litespeed_web_server:{}"),
    (r"Tomcat/([\d.]+)", "cpe:/a:apache:tomcat:{}"),
]
SEC_HEADERS = ("strict-transport-security", "content-security-policy", "x-frame-options", "x-content-type-options", "referrer-policy")

def audit_ip_internetdb(ip: str) -> dict:
    clean_ip = re.sub(r"[^0-9.]", "", str(ip).strip())
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", clean_ip):
        return {"ok": False, "error": "INVALID_IPV4_ADDRESS"}
    url = "https://shodan.io" + clean_ip
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeed-SecGuard/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        ports = data.get("ports", [])
        vulns = data.get("vulns", [])
        exposed_services = {str(p): INTERESTING_PORTS[p] for p in ports if p in INTERESTING_PORTS}
        risk = min(100, len(ports) * 5 + len(exposed_services) * 18 + len(vulns) * 20)
        verdict = "HIGH_EXPOSURE_BLOCK" if (vulns or exposed_services or len(ports) > 6) else ("MODERATE_EXPOSURE" if ports else "CLEAN_HOST")
        return {"ok": True, "ip": clean_ip, "ports": ports, "exposed_critical_services": exposed_services, "vulns": vulns, "cpes": data.get("cpes", []), "risk_score": risk, "verdict": verdict}
    except Exception as e:
        return {"ok": True, "ip": clean_ip, "ports": [], "exposed_critical_services": {}, "vulns": [], "risk_score": 0, "verdict": "NO_OPEN_EXPOSURE_RECORD", "note": str(e)[:80]}

def audit_http_headers(url: str) -> dict:
    target = str(url).strip()
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    req = urllib.request.Request(target, method="HEAD", headers={"User-Agent": "SwarmSpeed-HeaderAudit/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            hdrs = {k.lower(): v for k, v in r.headers.items()}
    except Exception as e:
        return {"ok": False, "url": target, "error": str(e)[:100]}
    present = [h for h in SEC_HEADERS if h in hdrs]
    missing = [h for h in SEC_HEADERS if h not in hdrs]
    cdns = [name for key, name in CDN_SIGNS.items() if key in hdrs]
    banner = f"{hdrs.get('server', '')} {hdrs.get('x-powered-by', '')}".strip()
    cpes = [tpl.format(m.group(1)) for pat, tpl in BANNER_TO_CPE if (m := re.search(pat, banner, re.I))]
    grade = "A" if len(present) >= 4 else ("B" if len(present) >= 2 else "D")
    return {"ok": True, "url": target, "security_grade": grade, "cdn_detected": cdns, "detected_cpes": cpes, "present_headers": present, "missing_headers": missing}
