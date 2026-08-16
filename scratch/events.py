#!/usr/bin/env python3
import json
from eth import rpc, selector, es_get

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"
CREATE_BLOCK = 493710526

def topic0(sig): return selector(sig).replace("0x","0x")  # actually need full keccak
from eth import keccak
def t0(sig): return "0x"+keccak(sig.encode()).hex()

sigs = {
 "WhitelistUpdated(address,bool)":"WhitelistUpdated",
 "RepurchaseWalletUpdated(address)":"RepurchaseWalletUpdated",
 "LiquidityPoolBurned(address,uint256,uint256)":"LiquidityPoolBurned",
 "TradingOpened(address)":"TradingOpened",
 "TradeOpenerUpdated(address)":"TradeOpenerUpdated",
 "OpeningPriceUpdated(uint256,uint256)":"OpeningPriceUpdated",
 "PoolTradeStarted(uint256)":"PoolTradeStarted",
 "TradeTaxDistributed(address,uint256,uint256,uint256)":"TradeTaxDistributed",
 "LpDividendDistributed(address,uint256,uint256,uint256)":"LpDividendDistributed",
}
topicmap = {t0(s):n for s,n in sigs.items()}

# get all logs for AGCC from creation to latest, in chunks
latest = int(rpc("eth_blockNumber",[]),16)
print("latest block:", latest, "current ts:", int(rpc("eth_getBlockByNumber",[hex(latest),False])["timestamp"],16))
alllogs=[]
start=CREATE_BLOCK
STEP=100000
while start<=latest:
    end=min(start+STEP-1, latest)
    try:
        logs = rpc("eth_getLogs",[{"address":AGCC,"fromBlock":hex(start),"toBlock":hex(end)}])
        alllogs += logs
    except Exception as e:
        print("getLogs err",start,end,e)
    start=end+1
print("total logs:", len(alllogs))

def dec_addr(topic): return "0x"+topic[-40:]
counts={}
print("\n## Decoded key events")
for lg in alllogs:
    tp = lg["topics"][0]
    name = topicmap.get(tp)
    if not name:
        counts["(other) "+tp[:10]] = counts.get("(other) "+tp[:10],0)+1
        continue
    counts[name]=counts.get(name,0)+1
    blk=int(lg["blockNumber"],16)
    data=lg["data"][2:]
    if name=="WhitelistUpdated":
        acct=dec_addr(lg["topics"][1]); status=int(data[:64],16) if data else 0
        print(f"  [{blk}] WhitelistUpdated {acct} = {bool(status)}")
    elif name=="RepurchaseWalletUpdated":
        print(f"  [{blk}] RepurchaseWalletUpdated {dec_addr(lg['topics'][1])}")
    elif name=="LiquidityPoolBurned":
        caller=dec_addr(lg["topics"][1]); amt=int(data[:64],16); ts=int(data[64:128],16)
        print(f"  [{blk}] LiquidityPoolBurned caller={caller} amount={amt/1e18:.4f} AGCC ts={ts}")
    elif name=="TradingOpened":
        print(f"  [{blk}] TradingOpened {dec_addr(lg['topics'][1])}")
    elif name=="TradeOpenerUpdated":
        print(f"  [{blk}] TradeOpenerUpdated {dec_addr(lg['topics'][1])}")
    elif name=="PoolTradeStarted":
        print(f"  [{blk}] PoolTradeStarted ts={int(data[:64],16)}")
    elif name=="OpeningPriceUpdated":
        print(f"  [{blk}] OpeningPriceUpdated price={int(data[:64],16)} day={int(data[64:128],16)}")

print("\n## Event counts:")
for k,v in sorted(counts.items(), key=lambda x:-x[1]):
    print(f"  {k}: {v}")

print("\n## AGCC creation tx")
tx = rpc("eth_getTransactionByHash",["0x96ce27425ab2792d6461e8a97cb1467d6f0cf417cd40fd191d6ec55787c28e39"])
print("  from:", tx["from"])
print("  to:", tx["to"])
print("  input len:", len(tx["input"]))
print("  input head:", tx["input"][:74])
rcpt = rpc("eth_getTransactionReceipt",["0x96ce27425ab2792d6461e8a97cb1467d6f0cf417cd40fd191d6ec55787c28e39"])
print("  contractAddress(receipt):", rcpt.get("contractAddress"))
