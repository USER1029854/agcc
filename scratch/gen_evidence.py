#!/usr/bin/env python3
import sys, json; sys.path.insert(0,'.')
from eth import rpc, keccak

AGCC="0xdb2691883a495da8cec672ed3e3ff33687777777"
CREATE_BLOCK=493710526
def t0(s): return "0x"+keccak(s.encode()).hex()
BURN=t0("LiquidityPoolBurned(address,uint256,uint256)")
OPEN=t0("OpeningPriceUpdated(uint256,uint256)")

def getlogs(topic):
    latest=int(rpc("eth_blockNumber",[]),16); logs=[]; s=CREATE_BLOCK
    while s<=latest:
        e=min(s+99999,latest)
        logs+=rpc("eth_getLogs",[{"address":AGCC,"fromBlock":hex(s),"toBlock":hex(e),"topics":[topic]}]); s=e+1
    return logs

out=[]
out.append("# Evidence: pool-burn history, opening-price history, keeper activity\n")
out.append("Source: AGCC event logs on Arbitrum One, contract `0xdb26…777777`, from deploy block "
           f"{CREATE_BLOCK} to latest. Regenerate with `scratch/gen_evidence.py`.\n")

bl=getlogs(BURN)
out.append(f"\n## `LiquidityPoolBurned` — {len(bl)} events (every call to the permissionless `burnFromLiquidityPool()`)\n")
out.append("| block | timestamp | caller | AGCC burned from pool |")
out.append("|---|---|---|---|")
for lg in bl:
    blk=int(lg["blockNumber"],16); d=lg["data"][2:]
    caller="0x"+lg["topics"][1][-40:]; amt=int(d[:64],16); ts=int(d[64:128],16)
    out.append(f"| {blk} | {ts} | {caller} | {amt/1e18:,.4f} |")

ol=getlogs(OPEN)
out.append(f"\n## `OpeningPriceUpdated` — {len(ol)} events (daily self-referential opening price, USDT-wei/AGCC ×1e18)\n")
out.append("| block | day index | opening price (scaled 1e18) |")
out.append("|---|---|---|")
for lg in ol:
    blk=int(lg["blockNumber"],16); d=lg["data"][2:]
    price=int(d[:64],16); day=int(d[64:128],16)
    out.append(f"| {blk} | {day} | {price} |")

total_burned=sum(int(lg["data"][2:][:64],16) for lg in bl)/1e18
out.append(f"\n**Total AGCC burned from pool via permissionless function:** {total_burned:,.2f} AGCC "
           f"across {len(bl)} calls (all by the whitelisted keeper `0xf0c26e…`).\n")
open("../evidence/burns_and_prices.md","w").write("\n".join(out))
print("wrote evidence/burns_and_prices.md ; burns:",len(bl),"openings:",len(ol),"total burned:",round(total_burned,2))
