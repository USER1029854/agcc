#!/usr/bin/env python3
"""Helper toolkit for on-chain contract auditing via Etherscan V2 + Blockscout + RPC."""
import json, os, sys, time, urllib.request, urllib.parse, subprocess

# Keys are read from the environment so they are not committed to the repo.
#   export ETHERSCAN_KEY=...      (Etherscan V2 multichain key)
#   export BLOCKSCOUT_KEY=...     (optional; not required by these scripts)
ETHERSCAN_KEY = os.environ.get("ETHERSCAN_KEY", "")
BLOCKSCOUT_KEY = os.environ.get("BLOCKSCOUT_KEY", "")
CHAINID = 42161  # Arbitrum One
ES = "https://api.etherscan.io/v2/api"

# Public Arbitrum RPC endpoints (through proxy)
RPCS = [
    "https://arbitrum-one.public.blastapi.io",
    "https://arb-pokt.nodies.app",
    "https://arbitrum-one-rpc.publicnode.com",
    "https://arb1.arbitrum.io/rpc",
    "https://1rpc.io/arb",
]
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

def _get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent":UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(1.5*(i+1))
    raise last

def es_get(params):
    params = dict(params)
    params["apikey"] = ETHERSCAN_KEY
    params["chainid"] = CHAINID
    url = ES + "?" + urllib.parse.urlencode(params)
    for i in range(4):
        txt = _get(url)
        try:
            d = json.loads(txt)
        except Exception:
            time.sleep(1.5); continue
        # rate limit handling
        if isinstance(d.get("result"), str) and "rate limit" in d["result"].lower():
            time.sleep(2.0); continue
        return d
    return d

def rpc(method, params, tries=None):
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    endpoints = tries or RPCS
    last = None
    for ep in endpoints:
        for attempt in range(2):
            try:
                req = urllib.request.Request(ep, data=payload, headers={"Content-Type":"application/json","User-Agent":UA})
                with urllib.request.urlopen(req, timeout=40) as r:
                    d = json.loads(r.read().decode())
                if "error" in d and d["error"]:
                    last = d["error"]
                    # some errors are per-endpoint; try next
                    break
                return d.get("result")
            except Exception as e:
                last = e
                time.sleep(1.0)
    raise RuntimeError(f"RPC {method} failed: {last}")

def eth_call(to, data, block="latest"):
    return rpc("eth_call", [{"to":to,"data":data}, block])

def get_code(addr, block="latest"):
    return rpc("eth_getCode", [addr, block])

def get_storage(addr, slot, block="latest"):
    return rpc("eth_getStorageAt", [addr, slot, block])

# ---- selector / abi encoding helpers ----
def keccak(data: bytes) -> bytes:
    # use python sha3? Solidity uses keccak256. Use pysha3 or hashlib? hashlib has sha3_256 (NOT keccak).
    # Use the 'eth-hash' style via pure python keccak implementation.
    return _keccak256(data)

def selector(sig: str) -> str:
    return "0x" + keccak(sig.encode())[:4].hex()

def enc_addr(a):
    a = a.lower().replace("0x","")
    return a.rjust(64,"0")

def enc_uint(n):
    return hex(n)[2:].rjust(64,"0")

def call_sig(to, sig, args_hex="", block="latest"):
    data = selector(sig) + args_hex
    return eth_call(to, data, block)

# ---- pure-python keccak256 (Keccak-f[1600], sha3 padding 0x01) ----
def _keccak256(msg: bytes) -> bytes:
    RC = [0x0000000000000001,0x0000000000008082,0x800000000000808A,0x8000000080008000,
          0x000000000000808B,0x0000000080000001,0x8000000080008081,0x8000000000008009,
          0x000000000000008A,0x0000000000000088,0x0000000080008009,0x000000008000000A,
          0x000000008000808B,0x800000000000008B,0x8000000000008089,0x8000000000008003,
          0x8000000000008002,0x8000000000000080,0x000000000000800A,0x800000008000000A,
          0x8000000080008081,0x8000000000008080,0x0000000080000001,0x8000000080008008]
    ROT = [[0,36,3,41,18],[1,44,10,45,2],[62,6,43,15,61],[28,55,25,21,56],[27,20,39,8,14]]
    def rol(x,n): return ((x<<n)|(x>>(64-n)))&0xFFFFFFFFFFFFFFFF
    rate=136
    st=[[0]*5 for _ in range(5)]
    msg=bytearray(msg)
    msg.append(0x01)
    while len(msg)%rate!=0: msg.append(0x00)
    msg[-1]^=0x80
    for off in range(0,len(msg),rate):
        block=msg[off:off+rate]
        for i in range(rate//8):
            x=i%5; y=i//5
            st[x][y]^=int.from_bytes(block[i*8:i*8+8],"little")
        for rnd in range(24):
            C=[st[x][0]^st[x][1]^st[x][2]^st[x][3]^st[x][4] for x in range(5)]
            D=[C[(x-1)%5]^rol(C[(x+1)%5],1) for x in range(5)]
            for x in range(5):
                for y in range(5):
                    st[x][y]^=D[x]
            B=[[0]*5 for _ in range(5)]
            for x in range(5):
                for y in range(5):
                    B[y][(2*x+3*y)%5]=rol(st[x][y],ROT[x][y])
            for x in range(5):
                for y in range(5):
                    st[x][y]=B[x][y]^((~B[(x+1)%5][y])&B[(x+2)%5][y])
            st[0][0]^=RC[rnd]
    out=bytearray()
    for i in range(25):
        x=i%5; y=i//5
        out+=st[x][y].to_bytes(8,"little")
    return bytes(out[:32])

if __name__ == "__main__":
    # self-test keccak
    assert _keccak256(b"").hex()=="c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470", _keccak256(b"").hex()
    assert selector("transfer(address,uint256)")=="0xa9059cbb", selector("transfer(address,uint256)")
    assert selector("totalSupply()")=="0x18160ddd"
    print("selftest OK")
    print("chainid RPC:", rpc("eth_chainId", []))
    print("block:", int(rpc("eth_blockNumber", []),16))
