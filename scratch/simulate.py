#!/usr/bin/env python3
import json, urllib.request, urllib.error
from eth import rpc, selector, enc_addr, enc_uint, keccak, get_storage, eth_call, es_get, RPCS, UA

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"
POOL = "0xa877733c5496f6a5a423fd855e635463c59ae210"
FACTORY = "0x02a84c1b3bbd7401a5f7fa98a384ebc70bb5749e"
ROUTER = "0x8cfe327cec66d1c090dd72bd0ff11d690c33a2eb"
USDT = "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"
RANDO = "0x1111111111111111111111111111111111111111"  # arbitrary unprivileged EOA
BOT   = "0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0"

ERRS = {
 selector("PoolBurnCooldownActive(uint256)"):"PoolBurnCooldownActive(uint256)",
 selector("PoolBurnSupplyTooLow(uint256)"):"PoolBurnSupplyTooLow(uint256)",
 selector("PoolBurnAmountZero()"):"PoolBurnAmountZero()",
 selector("NotTradeOpener(address)"):"NotTradeOpener(address)",
 selector("TradingAlreadyOpen()"):"TradingAlreadyOpen()",
 selector("BuyPaused()"):"BuyPaused()",
 selector("OwnableUnauthorizedAccount(address)"):"OwnableUnauthorizedAccount(address)",
 selector("InvalidAddress()"):"InvalidAddress()",
 "0x08c379a0":"Error(string)",
 "0x4e487b71":"Panic(uint256)",
}
def decode_err(hexdata):
    if not hexdata or hexdata=="0x": return "(no data / plain revert)"
    sel = hexdata[:10]
    name = ERRS.get(sel, f"unknown({sel})")
    rest = hexdata[10:]
    args=[]
    while len(rest)>=64:
        chunk=rest[:64]; rest=rest[64:]
        args.append(int(chunk,16))
    if name=="Error(string)":
        try:
            b=bytes.fromhex(hexdata[10:]); off=int.from_bytes(b[:32],'big'); ln=int.from_bytes(b[off:off+32],'big')
            return f'Error("{b[off+32:off+32+ln].decode()}" )'
        except: pass
    return f"{name} args={args}"

def raw_call(frm, to, data, override=None, block="latest"):
    """eth_call capturing revert data. Returns (ok, result_or_errhex)."""
    params=[{"from":frm,"to":to,"data":data}, block]
    if override is not None:
        params.append(override)
    payload=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":params}).encode()
    def parse(d):
        if "error" in d:
            err=d["error"]
            edata = err.get("data")
            if isinstance(edata,dict): edata=edata.get("data") or edata.get("message")
            if isinstance(edata,str) and edata.startswith("0x"):
                return (False, edata)
            msg=err.get("message","")
            if "unauthor" in msg.lower() or "usage limit" in msg.lower() or "api key" in msg.lower():
                return (None, msg)   # skip this endpoint
            return (False, json.dumps(err)[:200])
        return (True, d.get("result"))
    for ep in RPCS:
        try:
            req=urllib.request.Request(ep, data=payload, headers={"Content-Type":"application/json","User-Agent":UA})
            d=json.loads(urllib.request.urlopen(req,timeout=40).read())
        except urllib.error.HTTPError as e:
            try: d=json.loads(e.read())
            except Exception: continue
        except Exception:
            continue
        res=parse(d)
        if res[0] is None:   # endpoint auth/limit error -> next endpoint
            continue
        return res
    return (None, "all endpoints failed")

print("## Storage layout confirmation")
for slot,label,expect in [(5,"_owner(Ownable)",None),(26,"poolBurnCooldown",6900),(27,"lastPoolBurnTime",1786888801)]:
    v=get_storage(AGCC, hex(slot)); iv=int(v,16)
    print(f"  slot {slot} {label}: {iv}  (0x{iv:x})", "MATCH" if expect and iv==expect else ("owner="+('0x'+v[2:][-40:]) if slot==5 else ""))

print("\n## CREATE2 pair integrity: does the canonical factory recognize POOL?")
gp = eth_call(FACTORY, selector("getPair(address,address)")+enc_addr(AGCC)+enc_addr(USDT))
gp = "0x"+gp[2:][-40:] if gp not in (None,"0x") else gp
print(f"  factory.getPair(AGCC,USDT) = {gp}  ==POOL? {gp.lower()==POOL.lower()}")
# INIT_CODE_PAIR_HASH
try:
    h=eth_call(FACTORY, selector("INIT_CODE_PAIR_HASH()")); print("  factory.INIT_CODE_PAIR_HASH =", h)
except Exception as e:
    print("  INIT_CODE_PAIR_HASH: n/a", e)
# compute CREATE2
t0=min(AGCC.lower(),USDT.lower()); t1=max(AGCC.lower(),USDT.lower())
salt=keccak(bytes.fromhex(t0[2:])+bytes.fromhex(t1[2:]))
try:
    ich=bytes.fromhex(h[2:])
    pre=b'\xff'+bytes.fromhex(FACTORY[2:])+salt+ich
    addr="0x"+keccak(pre).hex()[-40:]
    print(f"  computed CREATE2 pair = {addr}  ==POOL? {addr.lower()==POOL.lower()}")
except Exception as e:
    print("  CREATE2 compute skipped:", e)

print("\n## Simulate state-changing fns from arbitrary unprivileged EOA (%s)"%RANDO)
sims=[
 ("burnFromLiquidityPool()", AGCC, selector("burnFromLiquidityPool()")),
 ("openTrading()", AGCC, selector("openTrading()")),
 ("setWhitelist(RANDO,true)", AGCC, selector("setWhitelist(address,bool)")+enc_addr(RANDO)+enc_uint(1)),
 ("setRepurchaseWallet(RANDO)", AGCC, selector("setRepurchaseWallet(address)")+enc_addr(RANDO)),
 ("setPoolBurnCooldown(0)", AGCC, selector("setPoolBurnCooldown(uint256)")+enc_uint(0)),
]
for name,to,data in sims:
    ok,res=raw_call(RANDO,to,data)
    print(f"  {name:34s} -> ok={ok} {'' if ok else decode_err(res) if isinstance(res,str) and res.startswith('0x') else res}")

print("\n## Same burnFromLiquidityPool() from the whitelisted BOT (to show whitelist gives no burn advantage)")
ok,res=raw_call(BOT,AGCC,selector("burnFromLiquidityPool()"))
print(f"  from BOT -> ok={ok} {'' if ok else decode_err(res)}")

print("\n## Prove post-cooldown burn SUCCEEDS from arbitrary EOA via state override (zero lastPoolBurnTime slot 27)")
override={AGCC:{"stateDiff":{"0x"+format(27,'064x'):"0x"+"0"*64}}}
ok,res=raw_call(RANDO,AGCC,selector("burnFromLiquidityPool()"),override=override)
print(f"  with lastPoolBurnTime:=0 override -> ok={ok} res={res if ok else decode_err(res)}")
# try alternate override key format
if ok is None or (not ok):
    override2={AGCC:{"stateDiff":{format(27,'#066x'):("0x"+"0"*64)}}}
    ok2,res2=raw_call(RANDO,AGCC,selector("burnFromLiquidityPool()"),override=override2)
    print(f"  retry override fmt -> ok={ok2} res={res2 if ok2 else decode_err(res2)}")

print("\n## Deployer's 5 other deployments — identify")
for a in ["0x67033eb5c319fec8fd85d362ffe84df4d98ca1cf","0x2407a59a1761faa5f46d2115a86e36395db3e59f",
          "0x8d1961dd0ff9548f55169d256ab33f4f50e0f847","0x6641aaf6d86fb24eb168f195937e297a67c502e6",
          "0xde8648249df02e87a75e1ba8e1c366f1e0d51e16"]:
    d=es_get({"module":"contract","action":"getsourcecode","address":a})
    it=d["result"][0]; nm=it.get("ContractName"); ver=bool(it.get("SourceCode","").strip())
    code=get_storage(a,"0x0")  # cheap existence probe not needed
    print(f"  {a}  name={nm!r} verified={ver}")

print("\n## Classify large holders")
for name,a in [("holder_20M","0xa35857c9eac90fd5f17bec8ff4bb3c9673a0d3aa"),
               ("holder_544","0x60ea27f964b48a771e67e976b053d40fda6b8e46")]:
    c=rpc("eth_getCode",[a,"latest"]); isc=c not in (None,"0x")
    print(f"  {name} {a} contract={isc} code={c[:30]}")
