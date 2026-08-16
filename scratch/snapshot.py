#!/usr/bin/env python3
import json, sys, time
sys.path.insert(0,'.')
from eth import rpc, eth_call, selector, enc_addr, get_storage, keccak

AGCC="0xdb2691883a495da8cec672ed3e3ff33687777777"
POOL="0xa877733c5496f6a5a423fd855e635463c59ae210"
USDT="0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"
DISTRIB="0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb"
ROUTER="0x8cfe327cec66d1c090dd72bd0ff11d690c33a2eb"
OWNER="0x66a7ab7888df59d64f26f3c75c86d6f66cfac837"
WL1="0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d"
BOT="0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0"

blk=int(rpc("eth_blockNumber",[]),16)
ts=int(rpc("eth_getBlockByNumber",[hex(blk),False])["timestamp"],16)
def u(to,sig,args=""):
    r=eth_call(to,selector(sig)+args); return int(r,16) if r not in (None,"0x") else None
def bal(t,h): return u(t,"balanceOf(address)",enc_addr(h))

res=eth_call(POOL,selector("getReserves()"))
r0=int(res[2:66],16); r1=int(res[66:130],16); rts=int(res[130:194],16)
snap={
 "block":blk,"timestamp":ts,
 "reserves":{"AGCC":r0,"USDT":r1,"blockTimestampLast":rts},
 "usdt_side_usd": r1/1e6,
 "agcc_price_scaled1e18": u(AGCC,"currentAgccPrice()"),
 "opening_price_scaled1e18": u(AGCC,"openingPrice()"),
 "sell_twap_scaled1e18": u(AGCC,"currentSellTwapPrice()"),
 "priceDropBps": u(AGCC,"priceDropBps()"),
 "currentSellTaxBps": u(AGCC,"currentSellTaxBps()"),
 "buyPaused": u(AGCC,"buyPaused()"),
 "lastPoolBurnTime": u(AGCC,"lastPoolBurnTime()"),
 "poolBurnCooldown": u(AGCC,"poolBurnCooldown()"),
 "nextBurnAllowed": u(AGCC,"lastPoolBurnTime()")+u(AGCC,"poolBurnCooldown()"),
 "balances":{
   "owner_AGCC":bal(AGCC,OWNER),"pool_AGCC":bal(AGCC,POOL),"pool_USDT":bal(USDT,POOL),
   "wl1_AGCC":bal(AGCC,WL1),"bot_AGCC":bal(AGCC,BOT),"distributor_USDT":bal(USDT,DISTRIB),
   "dead_AGCC":bal(AGCC,"0x000000000000000000000000000000000000dead"),
 },
 "lp_totalSupply":u(POOL,"totalSupply()"),
 "lp_held_by_wl1":bal(POOL,WL1),
 "totalSupply":u(AGCC,"totalSupply()"),
 "circulatingSupply":u(AGCC,"circulatingSupply()"),
}
print(json.dumps(snap,indent=2))
json.dump(snap, open("snapshot.json","w"), indent=2)

# burn tx hashes (last few) for evidence
from eth import CHAINID, es_get
d=es_get({"module":"account","action":"txlist","address":BOT,"startblock":0,"endblock":99999999,"sort":"desc","page":1,"offset":5})
print("\nRecent burn-keeper txs:")
for t in d.get("result",[])[:5]:
    print(" ", t["hash"], "method", t.get("methodId"), "to", t.get("to"), "ts", t.get("timeStamp"))
