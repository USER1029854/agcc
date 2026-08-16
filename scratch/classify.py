#!/usr/bin/env python3
import json
from eth import eth_call, selector, rpc, get_code, enc_addr

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"
POOL = "0xa877733c5496f6a5a423fd855e635463c59ae210"
ROUTER = "0x8cfe327cec66d1c090dd72bd0ff11d690c33a2eb"
USDT = "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"
DISTRIB = "0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb"
OWNER = "0x66a7ab7888df59d64f26f3c75c86d6f66cfac837"
REPUR = "0xdc9d8690c52937bd6cbbc45febd38dca50ef4f34"

def is_contract(a):
    c = get_code(a)
    return (c not in (None,"0x")), (len(c)-2)//2 if c and c!="0x" else 0

def call(to, sig, decode="addr", args=""):
    try:
        r = eth_call(to, selector(sig)+args)
    except Exception as e:
        return f"ERR:{e}"
    if r in (None,"0x"): return None
    h=r[2:]
    if decode=="addr": return "0x"+h[-40:]
    if decode=="uint": return int(h[:64],16)
    if decode=="reserves":
        return (int(h[0:64],16), int(h[64:128],16), int(h[128:192],16))
    return r

print("## Code presence (contract vs EOA)")
for name,a in [("AGCC",AGCC),("POOL",POOL),("ROUTER",ROUTER),("USDT",USDT),
               ("tokenDistributor",DISTRIB),("owner",OWNER),("repurchaseWallet",REPUR)]:
    isc, sz = is_contract(a)
    print(f"{name:18s} {a}  contract={isc} codesize={sz}")

print("\n## Pool internals")
t0 = call(POOL,"token0()","addr")
t1 = call(POOL,"token1()","addr")
fac = call(POOL,"factory()","addr")
ts = call(POOL,"totalSupply()","uint")
res = call(POOL,"getReserves()","reserves")
print("token0   =",t0)
print("token1   =",t1)
print("factory  =",fac)
print("LP totalSupply =",ts)
print("reserves =",res)

print("\n## Router factory")
rfac = call(ROUTER,"factory()","addr")
rweth = call(ROUTER,"WETH()","addr")
print("router.factory =",rfac)
print("router.WETH    =",rweth)

print("\n## Pool token balances (actual)")
def bal(token, holder):
    return call(token,"balanceOf(address)","uint",enc_addr(holder))
agcc_in_pool = bal(AGCC, POOL)
usdt_in_pool = bal(USDT, POOL)
print("AGCC balanceOf(pool) =",agcc_in_pool)
print("USDT balanceOf(pool) =",usdt_in_pool)
print("USDT balanceOf(distributor) =", bal(USDT, DISTRIB))
print("AGCC balanceOf(distributor) =", bal(AGCC, DISTRIB))
print("AGCC balanceOf(owner) =", bal(AGCC, OWNER))
print("AGCC balanceOf(AGCC contract) =", bal(AGCC, AGCC))
print("USDT balanceOf(AGCC contract) =", bal(USDT, AGCC))
print("AGCC balanceOf(0xdead) =", bal(AGCC, "0x000000000000000000000000000000000000dEaD"))

print("\n## USDT metadata")
print("USDT decimals =", call(USDT,"decimals()","uint"))
print("USDT totalSupply =", call(USDT,"totalSupply()","uint"))

out = {"token0":t0,"token1":t1,"pool_factory":fac,"lp_totalSupply":ts,"reserves":res,
       "router_factory":rfac,"router_WETH":rweth,"agcc_in_pool":agcc_in_pool,"usdt_in_pool":usdt_in_pool}
json.dump(out, open("pool_state.json","w"), indent=2)
print("\nsaved pool_state.json")
