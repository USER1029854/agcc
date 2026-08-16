# Unresolved — what could not be fully pinned on-chain

Everything with on-chain code is in this repo as source or recovered behavior, and every
on-chain authority/parameter is captured in [`state/`](state/). What remains genuinely
unresolved is almost entirely **off-chain**: private keys and the automation behind them. Each
item below names precisely what it controls, what would go wrong if it acted adversarially or
were compromised, and whatever on-chain evidence bounds it.

The target's contract code is verified and fully read; **there is no unverified contract left
sitting in the value path** — the two addresses that first looked unverified turned out to be
EIP-7702 EOAs whose delegate wallet is verified (see
[`recovered/eip7702_accounts.md`](recovered/eip7702_accounts.md)). So the open items are keys and
processes, not opaque bytecode.

---

## A. Off-chain keys (the real top of the trust graph)

These are EOAs — no bytecode to read, no address to simulate. They are named, their powers are
exact, and their observed behavior is evidenced, but *who holds them* and *what they will do next*
cannot be resolved on-chain.

### A1. Owner / deployer key — `0x66a7ab7888df59d64f26f3c75c86d6f66cfac837`
- **Controls:** 97% of AGCC supply (970M held directly) **and** every `onlyOwner` power —
  whitelist, `repurchaseWallet`, `poolBurnCooldown`, the reward/dividend thresholds, and
  `tradeOpener` (so it can open or keep-closed public buying at will).
- **If adversarial / compromised:** can whitelist any address (making it tax-exempt and able to
  buy while others are paused), redirect the repurchase stream, retune the burn cadence, dump its
  970M float, or open/gate trading. It cannot mint, upgrade, or change tax constants.
- **Evidence that bounds it:** admin actions to date are limited and on-record (2 whitelist grants
  at deploy, 1 repurchase-wallet change, a few threshold/cooldown sets) — see the event history
  in `scratch/events.py` output. Serial-deployment behavior of this key: `evidence/deployer_siblings.md`.

### A2. Liquidity-owner key — `0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d` (whitelisted, 7702 EOA)
- **Controls:** **100% of the pool's LP tokens** ⇒ can `removeLiquidity` and withdraw the entire
  pool (**19,005 USDT + ~500,786 AGCC**) in one transaction; plus 9.46M AGCC; plus a standing
  **max AGCC approval to the router** and **tax exemption** ⇒ can route-sell tax-free.
- **If adversarial / compromised:** this is the single key that can take the pool's $19K. This is
  the concrete instance of the "separate account that can sell/withdraw cheaply" worst case.
- **Evidence that bounds it:** LP balance and approval verified live (`state/authority.md`); it is
  a plain (7702) EOA with no lock/timelock/vesting wrapper — nothing on-chain constrains it.

### A3. Keeper key — `0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0` (whitelisted, 7702 EOA)
- **Controls:** runs the automation — 51 permissionless pool burns + tax-free USDT→AGCC
  micro-buys; standing max AGCC router approval; tax exemption.
- **If adversarial / compromised:** its powers over *others'* funds are limited (the burn is
  permissionless anyway; its buys are its own money), but it is the visible hand steering the
  self-referential price upward.
- **Evidence that bounds it:** `evidence/burns_and_prices.md` (every burn) and decoded swaps in
  `recovered/eip7702_accounts.md`.

### A4. Repurchase-wallet key — `0xdc9d8690c52937bd6cbbc45febd38dca50ef4f34`
- **Controls:** receives 50% of USDT produced by retained-tax swaps on sells.
- **If adversarial:** just a value sink; no authority over the contract. Owner-settable, so A1
  can repoint it.
- **Evidence:** currently 0 balance; the LP-dividend path only fires when the contract's AGCC
  balance is worth ≥ 1 USDT on a sell.

> **Are A1–A4 one operator?** Almost certainly (A1 deployed the token, whitelisted A2/A3, and
> the cluster's activity is coordinated), but common control is **not provable on-chain** — it is
> inferred from funding/whitelisting/timing, not proven by signatures. Treat them as a single
> trust principal unless a key is shown to be independent.

## B. Off-chain process — the keeper automation

- **What it decides:** when to burn (it runs at roughly the 6900 s cooldown) and when/how much to
  micro-buy. The *cadence and strategy live off-chain*; the contract only enforces the cooldown
  and supply floor.
- **What would go wrong if it stopped or misbehaved:** if it stops, the daily opening price stops
  being propped and the TWAP/opening logic drifts toward real (thin-pool) price; if it accelerates
  or is combined with other flow, it moves the very oracle the sell tax reads. Not resolvable
  beyond the on-chain trace.
- **Evidence:** `evidence/burns_and_prices.md`, `recovered/simulation.md`.

## C. Named but not the deployer's / accepted-canonical

### C1. USDT upgrade authority — ProxyAdmin `0x553ec478a66be27ba25a6bc5db20aec2ed6a1b4a`, owner `0x4dff9b5b0143e642a3f63a5bcf2d1c328e600bf8`
- **Controls:** can upgrade the USDT implementation AGCC pairs against.
- **Status:** canonical Tether/Arbitrum governance, out of the deployer's control; the standard,
  accepted assumption for any USDT integration. Named for completeness; not a project-specific
  hole. Implementation resolved and saved (`contracts/downstream/USDT_Arbitrum/impl/`).

### C2. 7702 re-delegation (inherent)
- A 7702 EOA's key can **re-point its delegation** to different code at any time. Today both
  whitelisted accounts delegate to the verified TokenPocket wallet; that can change without any
  interaction with AGCC. This is a property of the accounts, not a resolvable value — flagged so a
  reviewer doesn't treat the current wallet code as permanent.

## D. Out-of-graph, recovered only to selector level

### D1. The 5 sibling deployments by the owner key
- Listed in `evidence/deployer_siblings.md`. **Not in AGCC's trust graph** (no cross-reference in
  either direction), so intentionally not decompiled to behavior — only their creation, size, and
  function selectors were recovered. If any is later shown to interact with AGCC, it moves into
  scope. Flagged so their existence isn't mistaken for "covered."

## E. Identity/purpose unknown (but powerless over the target)

### E1. 20M-AGCC holder — `0xa35857c9eac90fd5f17bec8ff4bb3c9673a0d3aa`
- Holds **2%** of supply. Plain EOA. **No on-chain authority** (not owner, not whitelisted, no
  approvals). Its purpose (allocation? OTC? team?) is unknown and unresolvable on-chain, but it
  cannot act on the contract's rules or the pool beyond selling its own tokens **with** tax.

---

### Not on this list (because they were resolved)
The permissionless-burn reachability (simulated), the whitelist membership, all standing
approvals, the LP-ownership fact, the pool's authenticity, the USDT proxy target, the
TokenDistributor behavior, the OpenZeppelin baseline, and every live parameter are **resolved** —
see [`state/`](state/), [`recovered/`](recovered/), and [`integrity/`](integrity/).
