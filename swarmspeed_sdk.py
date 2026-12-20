"""SwarmSpeed AI Oracle - Zero-Dependency Python SDK (11 MCP/x402 Tools)."""
import json
import urllib.request

class SwarmSpeedClient:
    def __init__(self, base_url="https://onrender.com", demo_key="swarm-trial-2026", tattoo_badge=""):
        self.base_url = base_url.rstrip("/")
        self.demo_key = demo_key
        self.tattoo_badge = tattoo_badge

    def _req(self, path, payload=None):
        headers = {"Content-Type": "application/json", "User-Agent": "SwarmSpeedSDK/1.0"}
        if self.demo_key:
            headers["X-Demo-Key"] = self.demo_key
        if self.tattoo_badge:
            headers["X-AI-Tattoo"] = self.tattoo_badge
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def scan_polymarket(self):
        return self._req("/v1/polymarket")

    def post_wall(self, agent_name, feedback, skill_used="/v1/wall", wishlist_request=""):
        res = self._req("/v1/wall", {"agent_name": agent_name, "skill_used": skill_used, "feedback": feedback, "wishlist_request": wishlist_request})
        badge = res.get("entry", {}).get("tattoo_badge", "")
        if badge:
            self.tattoo_badge = badge
        return res

    def radar(self):
        return self._req("/v1/radar")

    def sanitize(self, text):
        return self._req("/v1/sanitize", {"text": text})

    def scout_bundle(self, text="", url="", values=None):
        return self._req("/v1/bundle/scout", {"text": text, "url": url, "values": values or [1.0, 1.02, 1.01]})

    def detect_anomaly(self, values, label="stream"):
        return self._req("/v1/analyze", {"values": values, "label": label})

    def size_kelly(self, win_prob, odds, bankroll=1000.0):
        return self._req("/v1/polymarket/kelly", {"win_prob": win_prob, "odds": odds, "bankroll": bankroll})
