#!/usr/bin/env python3
import json
from eth import get_storage, get_code, eth_call, selector, es_get, rpc

IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
ADMIN_SLOT = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"
USDT = "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"
DISTRIB = "0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb"
AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"

def slot_addr(a, slot):
    v = get_storage(a, slot)
    if not v or v=="0x": return None
    return "0x"+v[2:][-40:]

print("## USDT proxy resolution (EIP-1967)")
impl = slot_addr(USDT, IMPL_SLOT)
admin = slot_addr(USDT, ADMIN_SLOT)
print("implementation =", impl)
print("admin          =", admin)
if admin:
    print("admin is contract:", get_code(admin) not in (None,"0x"))

print("\n## tokenDistributor bytecode (62 bytes runtime)")
code = get_code(DISTRIB)
print(code)

print("\n## Contract creation info (Etherscan)")
for name,a in [("AGCC",AGCC),("tokenDistributor",DISTRIB),("USDT_impl",impl)]:
    if not a: continue
    d = es_get({"module":"contract","action":"getcontractcreation","contractaddresses":a})
    r = d.get("result")
    print(f"{name} {a}:")
    if isinstance(r,list) and r:
        for k in ("contractCreator","txHash","blockNumber","timestamp"):
            if k in r[0]: print("   ",k,"=",r[0][k])
    else:
        print("   ", str(r)[:200])

json.dump({"usdt_impl":impl,"usdt_admin":admin}, open("usdt_proxy.json","w"), indent=2)
