#!/usr/bin/env python3
import json
from collections import defaultdict
from eth import rpc, keccak, get_code, eth_call, selector, enc_addr

AGCC = "0xdb2691883a495da8cec672ed3e3ff33687777777"
POOL = "0xa877733c5496f6a5a423fd855e635463c59ae210"
CREATE_BLOCK = 493710526
TRANSFER = "0x"+keccak(b"Transfer(address,address,uint256)").hex()
APPROVAL = "0x"+keccak(b"Approval(address,address,uint256)").hex()

def getlogs(addr, topic=None):
    latest=int(rpc("eth_blockNumber",[]),16)
    logs=[]; start=CREATE_BLOCK; STEP=100000
    while start<=latest:
        end=min(start+STEP-1,latest)
        flt={"address":addr,"fromBlock":hex(start),"toBlock":hex(end)}
        if topic: flt["topics"]=[topic]
        logs+=rpc("eth_getLogs",[flt]); start=end+1
    return logs

def a(t): return "0x"+t[-40:]

# --- AGCC balances by replaying Transfer ---
tlogs=getlogs(AGCC, TRANSFER)
bal=defaultdict(int)
for lg in tlogs:
    frm=a(lg["topics"][1]); to=a(lg["topics"][2]); val=int(lg["data"],16)
    if frm!="0x0000000000000000000000000000000000000000": bal[frm]-=val
    if to!="0x0000000000000000000000000000000000000000": bal[to]+=val
holders=sorted(bal.items(), key=lambda x:-x[1])
print("## AGCC holder distribution (from Transfer replay)")
labels={
 AGCC:"AGCC(self)", POOL:"POOL",
 "0x66a7ab7888df59d64f26f3c75c86d6f66cfac837":"owner/deployer",
 "0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d":"whitelist(9.4M)",
 "0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0":"burnbot",
 "0x000000000000000000000000000000000000dead":"BURN",
 "0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb":"tokenDistributor",
}
tot=sum(v for _,v in holders if v>0)
shown=0
for addr,v in holders:
    if v<=0: continue
    shown+=1
    if shown>25: break
    isc = get_code(addr) not in (None,"0x")
    print(f"  {addr} {v/1e18:>18,.2f} AGCC {100*v/1e9/1e18:6.3f}%  {'C' if isc else 'E'}  {labels.get(addr,'')}")
print(f"  ... total holders with >0: {sum(1 for _,v in holders if v>0)}, sum={tot/1e18:,.2f}")

# --- AGCC Approval events ---
print("\n## AGCC Approval events (standing allowances)")
alogs=getlogs(AGCC, APPROVAL)
for lg in alogs:
    owner=a(lg["topics"][1]); spender=a(lg["topics"][2]); val=int(lg["data"],16)
    blk=int(lg["blockNumber"],16)
    cur=eth_call(AGCC, selector("allowance(address,address)")+enc_addr(owner)+enc_addr(spender))
    cur=int(cur,16) if cur not in (None,"0x") else 0
    print(f"  [{blk}] owner={owner} spender={spender} evt_val={val} CURRENT_allowance={cur}")

# --- LP token holders (who can remove liquidity) ---
print("\n## Pool LP token holders (Transfer replay on pair)")
plogs=getlogs(POOL, TRANSFER)
lpbal=defaultdict(int)
for lg in plogs:
    frm=a(lg["topics"][1]); to=a(lg["topics"][2]); val=int(lg["data"],16)
    if frm!="0x0000000000000000000000000000000000000000": lpbal[frm]-=val
    if to!="0x0000000000000000000000000000000000000000": lpbal[to]+=val
for addr,v in sorted(lpbal.items(),key=lambda x:-x[1]):
    if v==0: continue
    isc=get_code(addr) not in (None,"0x")
    print(f"  {addr} LP={v} ({'C' if isc else 'E'}) {labels.get(addr,'')}")
print("  (LP totalSupply seen minted:", sum(v for v in lpbal.values() if v>0), ")")
