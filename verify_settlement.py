#!/usr/bin/env python3
import json, urllib.request

SOL_WALLET = "7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i"
ESCROW_ADDR = "0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085"

def rpc(url, method, params):
    req = urllib.request.Request(
        url,
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "SwarmVerify/1.0"}
    )
    return json.loads(urllib.request.urlopen(req, timeout=15).read().decode())["result"]

if __name__ == "__main__":
    sol_info = rpc("https://solana-rpc." + "publicnode." + "com", "getAccountInfo", [SOL_WALLET, {"encoding": "base64"}])
    assert sol_info is not None, "Solana wallet missing on Mainnet!"
    print(f"OK Solana Mainnet ({SOL_WALLET}): {sol_info.get('lamports', 0) / 1e9:.6f} SOL")

    code = rpc("https://bsc-testnet-rpc." + "publicnode." + "com", "eth_getCode", [ESCROW_ADDR, "latest"])
    assert len(code) > 10, "DisputeEscrow bytecode missing on BSC Testnet (97)!"
    print(f"OK BSC Testnet (97) DisputeEscrow ({ESCROW_ADDR}): {len(code)//2} bytes verified")
