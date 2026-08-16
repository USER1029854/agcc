#!/usr/bin/env python3
import json, sys, urllib.request
from eth import get_code, es_get, eth_call, selector, enc_addr, rpc
import evmole

TARGETS = {
  "Whitelisted_076bcc": "0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d",
  "BurnKeeper_f0c26e":  "0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0",
}

# local 4byte cache via api.openchain.xyz or 4byte
def resolve_selectors(sels):
    out={}
    # try 4byte.directory
    for s in sels:
        try:
            url=f"https://www.4byte.directory/api/v1/signatures/?hex_signature={s}"
            req=urllib.request.Request(url, headers={"User-Agent":"audit/1.0"})
            d=json.loads(urllib.request.urlopen(req,timeout=20).read())
            results=d.get("results",[])
            if results:
                # pick the one with lowest id (usually the canonical/earliest)
                names=[r["text_signature"] for r in sorted(results,key=lambda x:x["id"])]
                out[s]=names
        except Exception as e:
            out[s]=[f"ERR:{e}"]
    return out

for name,addr in TARGETS.items():
    print("="*70)
    print(f"{name}  {addr}")
    code = get_code(addr)
    codelen=(len(code)-2)//2
    print(f"runtime codesize: {codelen} bytes")
    # creation info
    d=es_get({"module":"contract","action":"getcontractcreation","contractaddresses":addr})
    r=d.get("result")
    if isinstance(r,list) and r:
        print("creator:", r[0].get("contractCreator"), "tx:", r[0].get("txHash"))
    # evmole analysis
    try:
        info = evmole.contract_info(code, selectors=True, arguments=True, state_mutability=True)
        fns = info.functions or []
        print(f"\n{len(fns)} function selector(s) recovered:")
        sels=[]
        for f in fns:
            sel = f.selector if isinstance(f.selector,str) else f.selector
            sel = sel if sel.startswith("0x") else "0x"+sel
            sels.append(sel)
            print(f"   {sel}  args=({f.arguments})  mutability={f.state_mutability}")
        # resolve names
        print("\nresolving names via 4byte...")
        names = resolve_selectors(sels)
        for s in sels:
            print(f"   {s} -> {names.get(s)}")
        json.dump({"address":addr,"codesize":codelen,
                   "functions":[{"selector":(f.selector if f.selector.startswith('0x') else '0x'+f.selector),
                                 "arguments":f.arguments,"mutability":f.state_mutability} for f in fns],
                   "names":names},
                  open(f"recover_{name}.json","w"), indent=2)
    except Exception as e:
        print("evmole err:", e)
    print()
