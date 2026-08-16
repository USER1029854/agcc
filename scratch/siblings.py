#!/usr/bin/env python3
import json
from eth import get_code, es_get, eth_call, selector, rpc
import evmole

SIB = ["0x67033eb5c319fec8fd85d362ffe84df4d98ca1cf","0x2407a59a1761faa5f46d2115a86e36395db3e59f",
       "0x8d1961dd0ff9548f55169d256ab33f4f50e0f847","0x6641aaf6d86fb24eb168f195937e297a67c502e6",
       "0xde8648249df02e87a75e1ba8e1c366f1e0d51e16"]

def try_str(a,sig):
    try:
        r=eth_call(a,selector(sig))
        if r in (None,"0x"): return None
        b=bytes.fromhex(r[2:]); off=int.from_bytes(b[:32],'big'); ln=int.from_bytes(b[off:off+32],'big')
        return b[off+32:off+32+ln].decode('utf-8','replace')
    except Exception: return None

for a in SIB:
    code=get_code(a); sz=(len(code)-2)//2
    d=es_get({"module":"contract","action":"getcontractcreation","contractaddresses":a})
    r=d.get("result"); ts=r[0].get("timestamp") if isinstance(r,list) and r else "?"
    is7702 = code.startswith("0xef0100")
    print(f"{a}  codesize={sz} 7702={is7702} created_ts={ts}")
    nm=try_str(a,"name()"); sym=try_str(a,"symbol()")
    if nm or sym: print(f"   ERC20? name={nm!r} symbol={sym!r}")
    try:
        info=evmole.contract_info(code, selectors=True)
        sels=[f.selector if f.selector.startswith('0x') else '0x'+f.selector for f in (info.functions or [])]
        print(f"   {len(sels)} selectors: {sels[:16]}")
    except Exception as e:
        print("   evmole:", e)
