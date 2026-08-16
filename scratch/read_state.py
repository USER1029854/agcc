#!/usr/bin/env python3
import json, sys
from eth import eth_call, selector, rpc, get_code

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"

def call(to, sig, decode="addr"):
    data = selector(sig)
    try:
        r = eth_call(to, data)
    except Exception as e:
        return f"ERR:{e}"
    if r in (None,"0x","0x0"): return None
    h = r[2:]
    if decode=="addr":
        return "0x"+h[-40:]
    if decode=="uint":
        return int(h[:64],16) if h else 0
    if decode=="bool":
        return int(h[:64],16)==1 if h else False
    if decode=="raw":
        return r
    if decode=="str":
        # ABI string decode
        try:
            b=bytes.fromhex(h)
            off=int.from_bytes(b[0:32],"big")
            ln=int.from_bytes(b[off:off+32],"big")
            return b[off+32:off+32+ln].decode("utf-8","replace")
        except Exception as e:
            return f"strERR:{e}"
    return r

blk = int(rpc("eth_blockNumber", []),16)
print(f"# Live state @ block {blk}")
addr_fields = ["pairToken()","uniswapRouter()","liquidityPair()","tokenDistributor()",
               "owner()","repurchaseWallet()","tradeOpener()"]
uint_fields = ["totalSupply()","retainedTax()","minLpDividendUsdt()","minLpRewardThresholdUsdt()",
               "processRewardWaitBlock()","poolBurnCooldown()","lastPoolBurnTime()","openingPrice()",
               "lastOpeningPriceDay()","poolTradeStartTime()","circulatingSupply()","decimals()",
               "rewardIndex()","progressRewardBlock()","lpHolderCount()","pendingTraderCount()",
               "rewardBalanceSnapshot()","rewardHoldTokenTotalSnapshot()","currentAgccPrice()",
               "currentSellTwapPrice()","priceDropBps()","currentSellTaxBps()","lastPoolBurnTime()"]
bool_fields = ["buyPaused()"]
str_fields = ["name()","symbol()"]

out = {"block":blk,"address":AGCC}
print("\n## Addresses")
for f in addr_fields:
    v = call(AGCC,f,"addr"); out[f]=v; print(f"{f:32s} = {v}")
print("\n## Strings")
for f in str_fields:
    v = call(AGCC,f,"str"); out[f]=v; print(f"{f:32s} = {v}")
print("\n## Bools")
for f in bool_fields:
    v = call(AGCC,f,"bool"); out[f]=v; print(f"{f:32s} = {v}")
print("\n## Uints")
for f in uint_fields:
    v = call(AGCC,f,"uint"); out[f]=v; print(f"{f:32s} = {v}")

json.dump(out, open("state_agcc.json","w"), indent=2)
print("\nsaved state_agcc.json")
