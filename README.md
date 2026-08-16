# AGCC (Arbitrum) — Audit Source Bundle

Self-contained source-and-state bundle for security review of the **AGCC** token and
everything in its on-chain trust graph. Everything an auditor needs to reason about the
target is in this repo: the full source of the target and of every contract it reaches
(up and down the trust graph), recovered behavior for the parts that aren't verified, the
live authority and configuration state, integrity checks against known-good upstreams, and
an explicit list of what remains unresolved (mostly off-chain keys and automation).

> This bundle **describes and evidences** the system. It deliberately does **not** rate
> exploitability — that is the next step. The goal here is that nothing that could bear on
> the target's security is left unread, unrecovered, or unnamed.

- **Chain:** Arbitrum One (chainid 42161)
- **Target:** `AGCCToken` — [`0xdb2691883a495da8cec672ed3e3ff33687777777`](https://arbiscan.io/address/0xdb2691883a495da8cec672ed3e3ff33687777777) (verified)
- **Pool:** AGCC/USDT PancakeSwap V2 pair — [`0xa877733c5496f6a5a423fd855e635463c59ae210`](https://arbiscan.io/address/0xa877733c5496f6a5a423fd855e635463c59ae210)
- **Deployed:** 2026-08-12 (block 493710526) — ~4 days old at time of capture
- **State captured at:** block **495176416**, ts **1786892667** (2026-08-16 UTC)
- **Confirmed value at risk:** pool holds **19,005.26 USDT** + 500,786 AGCC (USDT side ≈ **$19,005**)

---

## TL;DR of the trust graph

The target itself is a fairly ordinary tax-token whose OpenZeppelin base is **byte-identical
to upstream** (verified — see [`integrity/`](integrity/)). The interesting surface is what it is
**wired to** and **who stands above it**:

1. **A permissionless, fund-touching function.** `burnFromLiquidityPool()` has **no access
   control** — any address can burn 0.1% of the pool's AGCC (2-hour cooldown) and force
   `pair.sync()`, moving the pool's recorded reserves/price. Proven empirically by simulating
   it from an arbitrary unprivileged address (see [`recovered/simulation.md`](recovered/simulation.md)).
2. **A self-referential price oracle.** The sell-tax "opening price" and trailing TWAP are read
   from the **same pool** the token taxes into, with **no external reference**. The permissionless
   burn in (1) directly shifts the very price this oracle reads.
3. **The real power is off-chain keys.** One EOA (`0x076bcc…`) holds **100% of the pool LP
   tokens** (can withdraw all liquidity), **9.46M AGCC**, is **whitelisted** (tax-exempt) and
   carries a **standing max approval to the router**. A second whitelisted EOA (`0xf0c26e…`)
   runs an automated keeper that has called the burn 51× and makes tax-free micro-buys. Both are
   private-key accounts (EIP-7702 delegated to a TokenPocket wallet); the owner EOA (`0x66a7…`)
   holds **97%** of supply and every admin role. These keys are the top of the graph and cannot
   be read from chain — they are named and evidenced in [`UNRESOLVED.md`](UNRESOLVED.md).

Everything named here is saved as source or recovered behavior in this repo. Start with the map
below, then the per-area docs.

---

## Repository layout

```
README.md                     ← you are here (the map)
UNRESOLVED.md                 ← everything that can't be fully pinned on-chain (off-chain keys, automation, siblings)
contracts/
  target/
    AGCCToken/                ← THE TARGET, verified flattened source (as deployed)
      AGCCToken.sol              full flattened source (OZ v5.6.0 + custom)
      AGCCToken.custom-excerpt.sol  just the custom code (TokenDistributor + AGCCToken), for reading
      _meta.json
  downstream/                 ← everything the target leans on (dependencies)
    PancakeV2Pair_AGCC-USDT/  ← the pool (verified PancakePair)
    PancakeV2Router02/        ← PancakeSwap V2 router (verified; hardcoded in target)
    PancakeV2Factory/         ← PancakeSwap V2 factory (verified)
    USDT_Arbitrum/            ← pairToken proxy (verified) + impl/ (verified TetherToken)
    TokenDistributor/         ← fee-swap intermediary deployed by the target (source + runtime bytecode)
  upstream/                   ← everything that holds power over the target (authorities)
    Whitelisted_076bcc/       ← LP holder / 9.46M holder — EIP-7702 EOA (designator + recovered role)
    BurnKeeper_f0c26e/        ← burn+trade keeper — EIP-7702 EOA (designator + recovered role)
    TokenPocket7702_delegate/ ← the wallet impl both 7702 EOAs delegate to (verified)
state/
  authority.md                ← who holds every role/approval/LP right now
  configuration.md            ← live values of every parameter the code depends on + coherence flags
recovered/
  simulation.md               ← what an arbitrary unprivileged caller can actually reach (empirical)
  eip7702_accounts.md         ← recovery of the two 7702 accounts (they are EOAs, not contracts)
  tokenDistributor.md         ← bytecode recovery of the fee intermediary
integrity/
  README.md                   ← summary of all integrity checks
  openzeppelin.md             ← OZ baseline diff (19/19 byte-identical)
  amm_authenticity.md         ← proof the pool is a genuine factory CREATE2 pair
  openzeppelin_diffs/          per-file results (summary.json)
evidence/
  README.md                   ← index of raw evidence
  simulation_results.txt       raw simulation output
  burns_and_prices.md          full history of pool burns + opening-price drift
  deployer_siblings.md         the owner key's other (out-of-graph) deployments
  raw_json/                    machine-readable state snapshots
scratch/                      ← the tooling used to build this bundle (reproducible)
```

---

## The trust graph

### Node table

| # | Role | Address | Kind | Verified? | In repo |
|---|------|---------|------|-----------|---------|
| **T** | **Target — AGCCToken** | `0xdb26…777777` | contract | ✅ | `contracts/target/AGCCToken/` |
| D1 | pairToken (USDT) proxy | `0xfd08…cbb9` | TransparentUpgradeableProxy | ✅ | `contracts/downstream/USDT_Arbitrum/` |
| D1i | USDT implementation | `0x3263…a3f4` | TetherToken | ✅ | `…/USDT_Arbitrum/impl/` |
| D2 | uniswapRouter | `0x8cfe…a2eb` | PancakeRouter (V2) | ✅ | `contracts/downstream/PancakeV2Router02/` |
| D3 | factory | `0x02a8…749e` | PancakeFactory (V2) | ✅ | `contracts/downstream/PancakeV2Factory/` |
| D4 | liquidityPair (the pool) | `0xa877…e210` | PancakePair (V2) | ✅ | `contracts/downstream/PancakeV2Pair_AGCC-USDT/` |
| D5 | tokenDistributor | `0xb837…a1eb` | fee intermediary (revert-only runtime) | source in target | `contracts/downstream/TokenDistributor/` |
| D6 | repurchaseWallet | `0xdc9d…4f34` | **EOA** | n/a | `state/authority.md` |
| U1 | **owner / deployer** | `0x66a7…c837` | **EOA** (holds 97%) | n/a | `state/authority.md`, `UNRESOLVED.md` |
| U2 | whitelisted #1 (LP + 9.46M holder) | `0x076bcc…fd9d` | **EOA** via EIP-7702 | delegate ✅ | `contracts/upstream/Whitelisted_076bcc/` |
| U3 | whitelisted #2 (burn/trade keeper) | `0xf0c26e…60da0` | **EOA** via EIP-7702 | delegate ✅ | `contracts/upstream/BurnKeeper_f0c26e/` |
| U4 | 7702 delegate impl | `0xcc0c…f17b` | TokenPocketSimple7702Account | ✅ | `contracts/upstream/TokenPocket7702_delegate/` |
| — | CREATE2 deploy proxy | `0x4e59…956c` | Arachnid deterministic factory | n/a | see below |
| — | USDT ProxyAdmin | `0x553e…1b4a` → owner `0x4dff…0bf8` | Tether governance | — | `state/authority.md` |

### Downstream (what the target leans on)

Every address the target stores, reads, calls, or sends value to — chased behaviorally
through the code, not by role name:

```
AGCCToken (T)
├─ pairToken            → USDT proxy (D1) ──resolves──> TetherToken impl (D1i); upgradable by Tether ProxyAdmin
├─ uniswapRouter        → PancakeRouter V2 (D2)   [hardcoded constant ARB_MAINNET_ROUTER]
│    └─ .factory()      → PancakeFactory V2 (D3)
├─ liquidityPair        → PancakePair AGCC/USDT (D4)   [created at construction; token0=AGCC, token1=USDT]
│    └─ .factory()      → PancakeFactory V2 (D3)  (same factory — mutually consistent)
├─ tokenDistributor     → TokenDistributor (D5)   [new'd in constructor; holds max USDT approval back to T]
├─ repurchaseWallet     → EOA (D6)                [settable by owner; receives 50% of tax-swap USDT]
└─ BURN_ADDRESS         → 0x…dEaD                 [not a contract]
```

The graph stops growing here: the pool points back to AGCC/USDT/factory (already in the set),
the router points to factory/WETH, and USDT is canonical Tether. Nothing else is reached.

### Upstream (what holds power over the target)

Surfaced by asking *what can mint it, move it, drain its pool, or change its rules* — not by
reading role names:

- **Mint:** none. `_mint` is called **only** in the constructor; there is no `mint()` and no
  minter role. Supply is fixed at 1,000,000,000 AGCC. *(Confirmed by reading the full source.)*
- **Move / drain the pool:**
  - `burnFromLiquidityPool()` — **permissionless**; moves pool AGCC to the burn address and
    `sync()`s the pool (shifts price). (U-anyone)
  - **`0x076bcc…` (U2) holds 100% of the pool's LP tokens** → can `removeLiquidity` and pull the
    entire pool (19K USDT + AGCC) at will.
  - Both whitelisted EOAs (U2, U3) hold **standing max AGCC approvals to the router** and are
    **tax-exempt**, so their keys can sell AGCC into the pool without the 3–90% tax.
- **Change the rules:** `owner` (U1) — `onlyOwner` over: whitelist, repurchaseWallet,
  minLpDividendUsdt, minLpRewardThresholdUsdt, processRewardWaitBlock, poolBurnCooldown,
  tradeOpener. Owner **cannot** upgrade (not a proxy), mint, change the tax *constants*, or
  re-pause once opened; owner **can** set a new `tradeOpener` at any time to open buying.
- **Standing exemptions:** the 2-address whitelist (U2, U3) — exempt from both trade tax and the
  buy-pause.
- **Off-chain authorities (no bytecode):** the private keys behind U1/U2/U3/D6 and the keeper
  automation. Named and evidenced in [`UNRESOLVED.md`](UNRESOLVED.md).

---

## How to read this bundle

- **Read the target:** `contracts/target/AGCCToken/AGCCToken.custom-excerpt.sol` is the ~900-line
  custom portion (skip the OZ boilerplate). The full flattened, compilable source is
  `AGCCToken.sol` alongside it.
- **Understand who's in control right now:** `state/authority.md`.
- **Check the parameters the code trusts:** `state/configuration.md`.
- **See what an attacker-shaped (unprivileged) caller can actually do:** `recovered/simulation.md`.
- **Confirm the building blocks aren't doctored:** `integrity/README.md`.
- **See what's left open:** `UNRESOLVED.md`.

## Reproducing

All data was pulled from Etherscan V2 (`chainid=42161`) and public Arbitrum RPC. The Python
tooling under `scratch/` is self-contained (pure-python keccak, no external signing libs). Key
scripts: `read_state.py`, `classify.py`, `resolve_proxy.py`, `holders.py`, `simulate.py`,
`oz_integrity.py`, `snapshot.py`. Re-running them against current chain state refreshes every
number in this bundle.
