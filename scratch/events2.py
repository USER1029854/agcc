#!/usr/bin/env python3
import json
from eth import rpc, keccak, get_code, eth_call, selector, enc_addr

# map unknown topics
for s in ["Transfer(address,address,uint256)","Approval(address,address,uint256)",
          "OwnershipTransferred(address,address)","MinLpDividendUsdtUpdated(uint256)",
          "MinLpRewardThresholdUsdtUpdated(uint256)","ProcessRewardWaitBlockUpdated(uint256)",
          "PoolBurnCooldownUpdated(uint256)","TradeOpenerUpdated(address)",
          "LiquidityPairCreated(address,address,address)","LpHolderAdded(address)",
          "LpHolderRemoved(address)","HolderRewardPaid(address,uint256)",
          "PoolTradeStarted(uint256)","WhitelistUpdated(address,bool)",
          "LpDividendDistributed(address,uint256,uint256,uint256)"]:
    print(f"  {'0x'+keccak(s.encode()).hex()[:8]}  {s}")

print("\n## AGCC creation tx")
tx = rpc("eth_getTransactionByHash",["0x96ce27425ab2792d6461e8a97cb1467d6f0cf417cd40fd191d6ec55787c28e39"])
print("  from:", tx["from"])
print("  to  :", tx["to"])
print("  input len chars:", len(tx["input"]))
print("  input head:", tx["input"][:100])

print("\n## Classify notable addresses")
addrs = {
 "whitelist_1":"0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d",
 "whitelist_2/burnbot":"0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0",
 "repurchase_old":"0x9123923b0a587025f41c75b808656a464e5bfb14",
 "repurchase_cur":"0xdc9d8690c52937bd6cbbc45febd38dca50ef4f34",
 "owner/deployer":"0x66a7ab7888df59d64f26f3c75c86d6f66cfac837",
}
AGCC="0xdb2691883a495da8cec672ed3e3ff33687777777"
def bal(holder):
    r=eth_call(AGCC,selector("balanceOf(address)")+enc_addr(holder)); return int(r,16) if r not in(None,"0x") else 0
for name,a in addrs.items():
    c=get_code(a); isc = c not in (None,"0x")
    print(f"  {name:22s} {a} contract={isc} AGCC_bal={bal(a)/1e18:,.2f}")
