# AGCC — Security Audit (value-extraction & unauthorized-control)

**Scope of this audit:** the custom on-chain code that is the subject of this repository —
`AGCCToken` (`0xdb26…777777`) and its constructor-deployed helper `TokenDistributor`
(`0xb837…a1eb`). The downstream building blocks (PancakeSwap V2 pair/router/factory, USDT) are
canonical, verified, and proven authentic in [`../integrity/`](../integrity/); they are treated
as trusted primitives, and this audit examines only how AGCC *uses* them. The two whitelisted
addresses are EIP-7702 EOAs (external keys), not contracts — covered as authorities, not as code.

**Adversary model:** a hostile, well-resourced but **unprivileged** actor — not owner, not
whitelisted, not `tradeOpener` — with flash loans, many addresses, atomic multi-step
transactions, hostile-but-standards-compliant counterparties, extreme inputs, and unlimited
patience. Excluded (per brief): pure ordering/front-running/sandwich attacks, exploits that need
other users to act mid-sequence, and a privileged party misusing its own legitimate powers.

**Audited as configured** at block 495176416 (2026-08-16): `buyPaused=true`, `tradeOpener=0x0`,
`lpHolderCount=0`, contract USDT balance = 0, all params as in [`../state/configuration.md`](../state/configuration.md).

---

## Verdict

**No currently-exploitable vulnerability was found** — neither a disproportionate economic
extraction nor an unauthorized-access path reachable by an unprivileged attacker **under the
deployed configuration**. Both required passes were completed: the full external surface
(Artifact 1) and the state-dependency compositions (Artifact 2).

One **latent code-level accounting flaw** exists in the holder-reward distribution
(`_processHolderRewards`, [F-1](#f-1-holder-reward-over-payment-latent--config-gated)). It is a
genuine over-payment bug, but it is **not reachable in the current configuration** (it needs
public trading open, attacker-held LP, and accumulated reward USDT — all currently absent) and
there is presently **zero value** at stake on it (contract USDT balance = 0). It is reported as a
conditional/latent finding, with the exact precondition that would make it live and the fix,
because it will matter the moment trading is opened.

The dominant real risk in this system is **not a code bug** — it is centralization/off-chain
keys (owner holds 97% + all admin; one external key holds 100% of the pool LP and can withdraw
the pool). That is out of scope for "unprivileged attacker" but is documented in
[`../UNRESOLVED.md`](../UNRESOLVED.md) and summarized under [Non-findings](#non-findings-considered-and-dismissed).

---

## Artifact 1 — Complete external entry-point enumeration

Built mechanically from the verified ABI (78 functions: 14 state-changing, 64 view/pure). Every
state-changing entry point is listed with its guard and a one-line reason it is not exploitable.
View/pure functions move no value and change no state; they are enumerated at the end as a group.

### State-changing (14) — the entire mutable surface

| # | Function | Selector | Guard | Why an arbitrary caller can't abuse it |
|---|----------|----------|-------|----------------------------------------|
| 1 | `setWhitelist(address,bool)` | `0x53d6fd59` | `onlyOwner` | Reverts `OwnableUnauthorizedAccount` for non-owner (simulated). No self-whitelist. |
| 2 | `setTradeOpener(address)` | `0x378b3214` | `onlyOwner` | Same. Attacker can't appoint itself opener. |
| 3 | `openTrading()` | `0xc9567bf9` | `msg.sender == tradeOpener` | `tradeOpener == 0x0`, so **uncallable by anyone** (simulated: reverts `NotTradeOpener`). Even if callable, only flips `buyPaused`; moves no value. |
| 4 | `setRepurchaseWallet(address)` | `0x4496c3d1` | `onlyOwner` | Non-owner reverts. Attacker can't redirect the fee stream. |
| 5 | `setMinLpDividendUsdt(uint256)` | `0xcc9fac32` | `onlyOwner` | Non-owner reverts. |
| 6 | `setMinLpRewardThresholdUsdt(uint256)` | `0x961249cd` | `onlyOwner` | Non-owner reverts. |
| 7 | `setProcessRewardWaitBlock(uint256)` | `0x3bb82eb6` | `onlyOwner` | Non-owner reverts. |
| 8 | `setPoolBurnCooldown(uint256)` | `0x8c4ed66d` | `onlyOwner` | Non-owner reverts. |
| 9 | `burnFromLiquidityPool()` | `0xdbf62889` | **none** (cooldown + 21M supply floor only) | **Permissionless, but pays the caller nothing** — it moves 0.1% of pool AGCC to `0xdead` and `sync()`s. Caller receives no tokens/USDT; see composition C-1. 2h cooldown blocks repetition. |
| 10 | `transfer(address,uint256)` | `0xa9059cbb` | ERC20 balance; `to!=0` | Moves only the caller's own AGCC; triggers `_update` tax machinery (see Artifact 2). Attacker has no AGCC under current config. |
| 11 | `transferFrom(address,address,uint256)` | `0x23b872dd` | ERC20 allowance; `to!=0` | Standard allowance spend; same `_update` path. |
| 12 | `approve(address,uint256)` | `0x095ea7b3` | — | Sets caller's own allowance. No effect on others. |
| 13 | `transferOwnership(address)` | `0xf2fde38b` | `onlyOwner` | Non-owner reverts. No privilege self-grant. |
| 14 | `renounceOwnership()` | `0x715018a6` | `onlyOwner` | Non-owner reverts. |

**Danger-name scan (mechanical):** no `mint`, `withdraw`, `rescue`, `sweep`, `permit`, `claim`,
`recover`, `initialize`, `upgrade`, `migrate`, `execute`, `multicall`, `skim`, or `seize`
function exists in the ABI. There is no `ERC20Permit` (no signature-based approval/replay
surface), no proxy/`delegatecall`, no `selfdestruct`, and no user-controlled external-call
target anywhere in the contract.

### `TokenDistributor` entry points

Runtime bytecode is `PUSH1 0x80 PUSH1 0x40 MSTORE PUSH0 PUSH0 REVERT` — **it reverts on every
call** and exposes no function (0 selectors; confirmed by `evmole` and on-chain). Its only act was
the one-time max-USDT approval to AGCC in its constructor. Nothing to guard; nothing callable.

### View/pure (64) — no state change, no value movement

`allowance, balanceOf, totalSupply, name, symbol, decimals, owner, buyPaused, tradeOpener,
repurchaseWallet, pairToken, uniswapRouter, liquidityPair, tokenDistributor, isWhitelisted,
circulatingSupply, currentAgccPrice, currentSellTwapPrice, priceDropBps, currentSellTaxBps,
openingPrice, lastOpeningPriceDay, poolTradeStartTime, obsPrior, obsCurrent, poolBurnCooldown,
lastPoolBurnTime, retainedTax, minLpDividendUsdt, minLpRewardThresholdUsdt, processRewardWaitBlock,
rewardIndex, progressRewardBlock, rewardBalanceSnapshot, rewardHoldTokenTotalSnapshot,
getLpHolders, lpHolderCount, isLpHolder, getPendingTraders, pendingTraderCount`, plus ~25 public
`constant` getters (tax tiers, drop tiers, windows, scales, chain IDs, router constants).

These are read-only. They *are* read by the tax/reward logic internally, so their manipulability
matters — that is analyzed in Artifact 2, not here.

---

## Artifact 2 — State-dependency map & compositions examined

The exploitable logic lives in the `_update` hook (reached via `transfer`/`transferFrom`) and in
`burnFromLiquidityPool`. Below: every persistent state variable, who writes it, who reads &
trusts it, and whether an unprivileged attacker can reach the writer before the reader for gain.

### Writer → reader table

| State | Written by | Read & trusted by | Attacker can influence the write? |
|-------|-----------|-------------------|-----------------------------------|
| pool AGCC reserve / price | `burnFromLiquidityPool` (−0.1% + `sync`); any pair swap | `currentAgccPrice`, `_currentAgccPriceCumulative`→TWAP, `_maybeUpdateOpeningPrice`, dividend `getAmountsOut` | Yes (burn is permissionless; swaps need AGCC). **But no reader pays the writer** — see C-1. |
| `openingPrice`, `lastOpeningPriceDay` | `_maybeUpdateOpeningPrice` (1×/day, any transfer) | `priceDropBps`→`currentSellTaxBps` | Only via a 1-hour pre-midnight TWAP / rollover spot — multi-block, costly. Affects **sell tax only** (C-2). |
| `obsPrior`, `obsCurrent` | `_maybeUpdateSellTwapObservation` (≥15-min roll) | `currentSellTwapPrice`→`priceDropBps`→`currentSellTaxBps` | Only over a sustained 15–30-min window (excluded timing class). Sell tax only (C-2). |
| `poolTradeStartTime` | `_maybeMarkPoolTradeStart` (once) | `currentSellTaxBps` (launch window) | Already set (past); launch window long expired. Inert. |
| `retainedTax` | `_takeAndDistributeTax` (+=), dividend (=0) | **nothing load-bearing** (public getter only; dividend swaps `balanceOf(this)`, not this var) | Dead accumulator — no reader trusts it for value. |
| contract AGCC balance | tax retention; dividend swap consumes it | `_maybeDistributeLpDividend` (swaps it all) | Yes, but the produced USDT goes to owner-set `repurchaseWallet` + the reward pool, never to the attacker (C-3). |
| contract USDT balance | dividend (keeps 50%) | `_processHolderRewards` snapshot (the reward pool) | This is the pool the reward bug drains — **F-1**. |
| `_lpHolders` set | `_processPendingTradersAndEnqueue` (add/remove EOAs holding LP) | `_processHolderRewards` (payout recipients) | Yes — attacker can register EOAs as holders (needs LP + trading). Feeds F-1. |
| `_pendingTraders` set | `_processPendingTradersAndEnqueue` | itself next call | Bounded ≤2 per trade (cleared+refilled each call). No growth/DoS. |
| `_rewardIndex`, `_progressRewardBlock`, `rewardBalanceSnapshot`, `rewardHoldTokenTotalSnapshot` | `_processHolderRewards` | `_processHolderRewards` (paging + payout math) | The snapshot-vs-live mismatch is **F-1**. |
| `lastPoolBurnTime` | `burnFromLiquidityPool` | `burnFromLiquidityPool` (cooldown) | Self-gating only; no value reader. |
| `buyPaused` | `openTrading` (→false) | `_update` buy gate | Owner-controlled; **currently true**, which gates F-1's reachability. |
| `isWhitelisted`, `tradeOpener`, `owner`, `repurchaseWallet` | owner setters | `_update` (exempt), `openTrading`, `Ownable`, dividend | Owner-only writers; attacker cannot set. |
| balances / allowances / totalSupply | OZ ERC20 (upstream-identical) | everywhere | Standard; OZ base byte-identical (integrity). |

### Compositions worked (pairs, sequences, repetition, boundaries)

**C-1 — burn → price readers (the permissionless lever).** Sequence: call
`burnFromLiquidityPool` to raise pool price, then try to harvest via any price reader.
*Result: no profit.* The burn transfers pool AGCC to `0xdead` and gives the caller nothing.
The only readers of the moved price are (a) the sell-tax oracle — a *defense* that would *lower*
tax when price is up, benefiting no specific caller; and (b) the dividend `getAmountsOut`, whose
output flows to `repurchaseWallet`+reward pool, not the caller. To monetize a price rise you must
sell AGCC, which (i) you don't have under `buyPaused`, and (ii) costs ≥3% tax — dwarfing the
0.1% move. Repetition is blocked by the 6900 s cooldown (proven: two calls revert
`PoolBurnCooldownActive`). Net: griefing of the LP provider / oracle nudging, never caller gain.

**C-2 — TWAP/opening-price writers → `currentSellTaxBps`.** An attacker who could depress the
30-min TWAP or the daily opening price would lower the sell tax. *Result: not a qualifying
finding on two independent grounds.* (i) Single-tx flash-loan manipulation is ineffective: the
cumulative extrapolation contributes ≈0 for the current block (`timeElapsed` from the pair's last
update is ~0 after any swap), so moving the TWAP needs a *sustained* 15–30-min hold — the
excluded timing/multi-block class, and costly against even this thin pool. (ii) Even if achieved,
the only effect is paying less tax **on the attacker's own sell** — the gain scales with their
position and never exceeds their own tax, failing the disproportionality bar. The tax is a
defense sink (burn + holders), not a value store an attacker can drain.

**C-3 — dividend swap nested inside a sell.** On a sell (`to==pair`), `_maybeDistributeLpDividend`
runs *before* the seller's tokens reach the pair and dumps the contract's retained AGCC into the
same pool. Sequence checked: attacker sells and tries to profit from the nested swap.
*Result: the nested swap adds AGCC to / removes USDT from the pool → moves price* **against** *the
attacker's own sell (worse output), and its USDT proceeds go to owner + reward pool, never the
attacker.* Buys (`from==pair`) don't trigger the dividend at all. The `_processingLpDividend`
flag correctly makes the nested `_update` skip re-taxing and re-entrancy; the two `pair.swap`
calls are sequential, not nested, so no pair-lock violation. No profit, no reentrancy.

**C-4 — register as LP holder → harvest rewards (feeds F-1).** Sequence: add liquidity → become
a listed `_lpHolders` EOA → receive `_processHolderRewards` USDT. Base case pays
`snapshot·(yourLP)/(totalLP)` — *proportional to stake, not disproportionate*. The disproportion
only appears via the cross-page balance-shuffle in **F-1**. Reachability requires `buyPaused=false`
(to obtain AGCC and to trade) — currently closed.

**C-5 — repetition / splitting.** (a) Splitting a sell into N sells: tax is linear
(`value·bps/1e4`); the only nonlinearity is `burnAmount = taxAmount/3` integer division, which
rounds *more* burn away on smaller amounts — i.e. splitting *reduces* the protocol's burn by dust
and is not attacker profit. (b) Splitting LP across N holder addresses: `Σ snapshot·lᵢ/T =
snapshot·(Σlᵢ)/T` — identical to one holder; no gain without the F-1 shuffle. (c) `burnFromLiquidityPool`
N times: cooldown-serialized, caller gains nothing each time. No splitting advantage anywhere.

**C-6 — day/epoch boundary.** Crossing UTC midnight between two ops re-sets `openingPrice` from
the pre-open TWAP. Checked for a "set a favorable opening, then act" sequence: the opening only
feeds the sell-tax defense (C-2 result applies), and the pre-open sample is a 1-hour TWAP, not
spot — no cheap cross-boundary value transfer to the attacker.

**C-7 — DoS / griefing of transfers.** `_processPendingTradersAndEnqueue` iterates a set bounded
to ≤2 each call; `_processHolderRewards` is gas-capped (`PROCESS_REWARD_GAS` + `gasleft` guards)
and only runs on pair-involving transfers — so a large `_lpHolders` set cannot brick ordinary
transfers. (A large set instead *enables* F-1's multi-page shuffle.) No transfer-bricking DoS.

---

## Findings

### F-1 — Holder-reward over-payment (latent · config-gated)

**Status: not currently exploitable** (requires `buyPaused=false`, attacker-held LP, and a
non-zero contract USDT balance — all absent now; contract USDT = 0). Reported because it becomes
live the moment public trading is opened.

**Code** (`_processHolderRewards`, AGCCToken.sol):

```solidity
if (index == 0) {
    uint256 currentBalance = reward.balanceOf(address(this));      // USDT snapshot S
    ...
    rewardBalanceSnapshot = currentBalance;
    rewardHoldTokenTotalSnapshot = holdToken.totalSupply();        // LP-total snapshot T (fixed)
}
...
address shareHolder = _lpHolders.at(index);
uint256 tokenBalance = holdToken.balanceOf(shareHolder);           // LIVE per-holder LP, not snapshotted
uint256 amount = (snapshot * tokenBalance) / holdTokenTotalSnapshot; // S · liveLP / T
```

**What it breaks.** The per-holder share numerator (`tokenBalance`) is read **live at payout
time**, while the normalizing denominator (`T`) and the pot (`S`) are **snapshotted at cycle
start**. The distribution is **paged across multiple transactions** (gas cap
`PROCESS_REWARD_GAS = 350_000`, ~7–10 holders/page, ≥`processRewardWaitBlock=20` blocks apart,
position kept in `_rewardIndex`). Between pages an attacker can move LP tokens from an
already-paid holder to a not-yet-paid holder; the moved LP is then **counted twice** — once in the
payment already made, once in the inflated later payment — so total paid exceeds `S` and keeps
drawing from the contract's live USDT balance.

**Exploit path (requires trading open).**
1. Attacker acquires AGCC (buy, once `buyPaused=false`) and adds liquidity → LP tokens; splits LP
   across ~30 EOAs and trades each so all are listed in `_lpHolders` (EOAs pass `!_isContract`).
2. Reward cycle starts: `S` = contract USDT, `T` = LP total. Page 1 pays holders `0..k-1` their
   `S·lᵢ/T`.
3. Before page 2 (separate tx, ≥20 blocks), transfer the *paid* holders' LP into *unpaid* holders.
4. Page 2 pays the unpaid holders on their **inflated** live balance `S·(lᵢ+moved)/T`.
5. Σ payouts > `S`; repeat across cycles to drain the contract's entire USDT balance into
   attacker EOAs.

**Numeric sketch.** `S = 100 USDT`, `T = 1000 LP`. Holder A (500 LP) paid page 1 → 50 USDT. A
sends its 500 LP to unpaid B (already 500 LP → now 1000). Page 2 pays B `100·1000/1000 = 100`.
Total `150 > 100` — a 50% over-draw in one shuffle; scales toward draining all held USDT with
more holders/pages.

**Why existing protections don't stop it.** The `_progressRewardBlock` rate-limit and the
per-holder `reward.balanceOf(this) >= amount` check bound *each* payment but not the *sum*; the
snapshot fixes `S` and `T` but not the individual balances they're applied to. Nothing pins each
holder's LP for the duration of the cycle.

**What it costs / needs.** Trading open; temporary LP capital (recoverable); gas across several
20-block-spaced txs; a contract USDT balance worth taking. Gain is bounded by that balance and is
**independent of the attacker's own LP size** (the shuffle, not the stake, drives it) — hence
disproportionate *if* reachable.

**Why it's not a live finding now.** `buyPaused=true` ⇒ attacker can't obtain AGCC or trade to
get listed; `lpHolderCount=0`; contract USDT balance = 0 ⇒ nothing to drain. All three must change
(owner opens trading, sells accumulate USDT, attacker LPs in) before it bites.

**Minimal fix.** Snapshot each holder's balance together with `S`/`T` (or pay against
`min(liveBalance, snapshotBalance)`), or make distribution single-transaction/atomic per cycle so
balances can't move between a holder's non-payment and payment, or decrement the running pot as
you pay and cap total payout at `S`. Simplest robust form: compute each `amount` from a per-holder
balance captured in the same snapshot as `S` and `T`.

---

## Non-findings (considered and dismissed)

- **Permissionless `burnFromLiquidityPool`** — intentional and caller-gainless (C-1). It is a
  griefing/price-nudging tool against the LP provider, and the operator's own keeper drives it;
  it transfers no value to an arbitrary caller. Not an unprivileged-attacker value path.
- **Self-referential price oracle** (opening price + TWAP read from the same pool the token burns
  from) — a real design fragility, but it only drives the sell-tax *defense*; defeating it lets a
  seller pay less tax on their own tokens (stake-scaling, C-2), not extract others' value.
- **Stuck reward USDT** — with the sole LP holder being a `_isContract`-excluded 7702 EOA, the
  50%-holder USDT can accumulate undistributed. No attacker can take it (F-1 aside), and the owner
  can recover it by listing an EOA LP holder. Availability quirk, not a theft/access finding.
- **Centralization / off-chain keys** — owner holds 97% + every admin role and can whitelist,
  reroute the repurchase stream, or open trading; one external key holds 100% of the pool LP and
  can `removeLiquidity` the entire pool. These are *privileged-party* powers (excluded) and are
  documented in [`../UNRESOLVED.md`](../UNRESOLVED.md). They are the system's largest real risk,
  but not an unprivileged exploit.
- **LP-ing is taxed** (a transfer to the pair is treated as a sell) — a UX quirk of the tax
  design; the whitelisted operator is exempt. No attacker advantage.

---

## Boundaries & assumptions

- **Trusted primitives.** PancakeSwap V2 pair/router/factory and USDT are assumed to behave as
  their verified, upstream-identical source (integrity-checked). If USDT's upgradeable
  implementation were changed by Tether governance to add a transfer callback, the reentrancy
  ruling in C-3/F-1 would need re-examination — but that is a privileged canonical-governance
  action, not an unprivileged attack.
- **No off-chain trust in AGCC itself.** Unlike a bridge, AGCC's "oracle" is the on-chain pool
  (analyzed directly). The off-chain surface here is purely the **operator's private keys** and
  the burn/trade **keeper automation** — named and evidenced in [`../UNRESOLVED.md`](../UNRESOLVED.md)
  and [`../evidence/`](../evidence/). A clean on-chain result does **not** imply the holders are
  safe from those keys; it only means an *unprivileged* party has no code-level path.
- **Config dependence.** The verdict is for the deployed config (`buyPaused=true`, `tradeOpener=0`,
  `lpHolderCount=0`, contract USDT = 0). **If the owner opens public trading, F-1 becomes a live,
  in-scope economic vulnerability** and should be fixed first. No other conclusion in this audit
  flips under the parameter ranges the owner can set (tax constants are immutable; the setters only
  touch owner-controlled sinks and thresholds).
- **What I could and couldn't verify.** All AGCC/​TokenDistributor logic is verified source, read in
  full and cross-checked against deployed bytecode/ABI. I did not exhaustively re-audit PancakeSwap
  or USDT internals (treated as trusted, verified primitives). The two whitelisted accounts' *future*
  behavior (7702 keys may re-delegate) cannot be bounded on-chain.
