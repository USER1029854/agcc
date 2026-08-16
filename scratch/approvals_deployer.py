#!/usr/bin/env python3
import json
from eth import eth_call, selector, enc_addr, es_get, get_code

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"
USDT = "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"
DISTRIB = "0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb"
ROUTER = "0x8cfe327cec66d1c090dd72bd0ff11d690c33a2eb"
OWNER = "0x66a7ab7888df59d64f26f3c75c86d6f66cfac837"
POOL = "0xa877733c5496f6a5a423fd855e635463c59ae210"
USDT_ADMIN = "0x553ec478a66be27ba25a6bc5db20aec2ed6a1b4a"

def allowance(token, o, s):
    r = eth_call(token, selector("allowance(address,address)")+enc_addr(o)+enc_addr(s))
    return int(r,16) if r not in (None,"0x") else None

print("## Standing approvals")
a = allowance(USDT, DISTRIB, AGCC)
print(f"USDT.allowance(distributor -> AGCC) = {a}  (max={a==(2**256-1)})")
print(f"AGCC.allowance(AGCC -> router)      = {allowance(AGCC, AGCC, ROUTER)}")
print(f"USDT.allowance(AGCC -> router)      = {allowance(USDT, AGCC, ROUTER)}")
print(f"AGCC.allowance(owner -> router)     = {allowance(AGCC, OWNER, ROUTER)}")
print(f"AGCC.allowance(pool -> router)      = {allowance(AGCC, POOL, ROUTER)}")

print("\n## USDT ProxyAdmin owner")
try:
    r = eth_call(USDT_ADMIN, selector("owner()"))
    print("proxyAdmin.owner() =", "0x"+r[2:][-40:] if r not in (None,"0x") else r)
except Exception as e:
    print("owner() err:", e)

print("\n## AGCC constructor args (from creation tx input decode)")
d = es_get({"module":"contract","action":"getsourcecode","address":AGCC})
cargs = d["result"][0].get("ConstructorArguments","")
print("raw constructor args:", cargs)
if cargs:
    ca = cargs.replace("0x","")
    # constructor(uint256 initialSupply_, address initialOwner_, address pairToken_)
    if len(ca) >= 192:
        print("  initialSupply_ =", int(ca[0:64],16))
        print("  initialOwner_  = 0x"+ca[64:128][-40:])
        print("  pairToken_     = 0x"+ca[128:192][-40:])

print("\n## Deployer serial deployments (txlist, contract creations)")
d = es_get({"module":"account","action":"txlist","address":OWNER,"startblock":0,"endblock":99999999,"sort":"asc","page":1,"offset":100})
r = d.get("result")
if isinstance(r, list):
    print(f"total txs listed: {len(r)}")
    creations = [t for t in r if (t.get("to") in ("", None)) or t.get("contractAddress")]
    for t in r:
        ca = t.get("contractAddress","")
        to = t.get("to","")
        if ca and ca != "":
            print(f"  CREATE block {t['blockNumber']} ts {t['timeStamp']} -> {ca}  (method to={to or 'CREATE'})")
    print(f"\n  #contract-creation txs: {sum(1 for t in r if t.get('contractAddress'))}")
    # also show method ids / to targets summary
else:
    print("  txlist result:", str(r)[:300])
