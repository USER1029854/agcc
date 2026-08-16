# Live authority state

Captured at **block 495176416 / ts 1786892667** (2026-08-16 UTC), Arbitrum One.
Raw values in [`../evidence/raw_json/`](../evidence/raw_json/). Regenerate with
`scratch/read_state.py`, `scratch/holders.py`, `scratch/approvals_deployer.py`.

## 1. Ownership / admin roles

| Role | Holder | Kind | Notes |
|------|--------|------|-------|
| `owner()` (OpenZeppelin `Ownable`) | `0x66a7ab7888df59d64f26f3c75c86d6f66cfac837` | **EOA** (codesize 0) | Also the deployer. Holds **970,000,000 AGCC = 97%** of supply. |
| `tradeOpener` | `0x0000…0000` (unset) | — | One-shot opener for buying. Currently zero, so `openTrading()` cannot be called by anyone right now — **but `owner` can `setTradeOpener(x)` at any time**, after which `x` can un-pause buying. |
| `repurchaseWallet` | `0xdc9d8690c52937bd6cbbc45febd38dca50ef4f34` | **EOA** (codesize 0) | Receives 50% of USDT from retained-tax swaps. Owner-settable; changed once (was `0x9123…fb14`). |

There is **no** minter, no pauser (other than the one-way `buyPaused`), no upgrade admin —
AGCC is a non-proxy contract with a fixed 1e27 supply. The only mutable powers are the
`onlyOwner` setters and the permissionless burn.

`onlyOwner`-gated setters (all confirmed owner-gated by simulation — see
[`../recovered/simulation.md`](../recovered/simulation.md)): `setWhitelist`, `setTradeOpener`,
`openTrading` is *not* owner-gated (it is `tradeOpener`-gated), `setRepurchaseWallet`,
`setMinLpDividendUsdt`, `setMinLpRewardThresholdUsdt`, `setProcessRewardWaitBlock`,
`setPoolBurnCooldown`.

## 2. Whitelist (tax-exempt + exempt from the buy-pause)

Two accounts, both set `true` at deploy time; no removals. Enumerated from `WhitelistUpdated`
events (`scratch/events.py`).

| Whitelisted account | Kind | AGCC held | Special standing |
|---------------------|------|-----------|------------------|
| `0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d` | **EOA via EIP-7702** (delegates to TokenPocket wallet) | **9,462,163 AGCC (0.95%)** | **Holds 100% of pool LP tokens**; standing **max AGCC approval to router**. |
| `0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0` | **EOA via EIP-7702** (same delegate) | 38.98 AGCC (dust) | The **burn/trade keeper**: 51× `burnFromLiquidityPool()` + tax-free micro-buys. Standing **max AGCC approval to router**. |

Being whitelisted means these two keys can **buy while the public is buy-paused** and can
**buy/sell with zero trade tax**. See [`../recovered/eip7702_accounts.md`](../recovered/eip7702_accounts.md).

## 3. Standing approvals (who can move whose tokens)

From `Approval` events + live `allowance()` reads (`scratch/holders.py`, `scratch/approvals_deployer.py`):

| Token | Owner | Spender | Current allowance | Meaning |
|-------|-------|---------|-------------------|---------|
| USDT | `0xb837…a1eb` (TokenDistributor) | `0xdb26…777777` (AGCC) | **max uint256** | Lets AGCC pull USDT back from the distributor after fee swaps. Expected by design. |
| AGCC | `0x076bcc…fd9d` (whitelist #1) | `0x8cfe…a2eb` (router) | **max uint256** | Whitelist #1's key can route-sell its 9.46M AGCC tax-free anytime. |
| AGCC | `0xf0c26e…60da0` (keeper) | `0x8cfe…a2eb` (router) | **max uint256** | Keeper's key can route-trade tax-free. |
| AGCC | owner / pool / AGCC-self | router | 0 | No lingering approvals. |

No other AGCC allowances exist (only two `Approval` events in the contract's whole history).

## 4. Liquidity-pool control

- The pool `0xa877…e210` is a genuine PancakeSwap V2 pair (proven in
  [`../integrity/amm_authenticity.md`](../integrity/amm_authenticity.md)).
- **LP token supply:** 100,000,000,000,000,000 (1e17). **Held entirely by `0x076bcc…fd9d`**
  (99,999,999,999,999,000; the missing 1,000 is the V2 `MINIMUM_LIQUIDITY` burned at mint).
- ⇒ The single key behind `0x076bcc…` can `removeLiquidity` and withdraw the entire pool
  (19,005 USDT + ~500,786 AGCC) at any time. No timelock, no lock contract — the LP tokens sit
  in a plain (7702) EOA.

## 5. Pool balances vs. claimed reserves (coherence)

| | AGCC | USDT |
|---|------|------|
| `getReserves()` | 500,786,453,324,546,895,195,373 | 19,005,262,069 |
| actual `balanceOf(pool)` | 500,786,453,324,546,895,195,373 | 19,005,262,069 |

**In sync** — reserves equal real balances (last `sync` at ts 1786892479). USDT side =
**19,005.26 USDT**. LP total supply 1e17 against these reserves implies each LP unit is backed by
a very thin float; the pool is small and the burns keep shrinking the AGCC side.

## 6. Holder distribution (full, from `Transfer` replay)

| Address | AGCC | % | Kind | Note |
|---------|------|---|------|------|
| `0x66a7…c837` | 970,000,000 | 97.000 | EOA | owner/deployer |
| `0xa35857c9eac90fd5f17bec8ff4bb3c9673a0d3aa` | 20,000,000 | 2.000 | EOA | large holder, **no on-chain privileges** (not owner, not whitelisted) |
| `0x076bcc…fd9d` | 9,462,163 | 0.946 | 7702 EOA | whitelist #1 / LP holder |
| `0xa877…e210` | 500,786 | 0.050 | contract | the pool |
| `0x…dEaD` | 36,467 | 0.004 | burn sink | protocol burns |
| `0x60ea27f964b48a771e67e976b053d40fda6b8e46` | 544 | ~0 | EOA | small trader |
| `0xf0c26e…60da0` | 39 | ~0 | 7702 EOA | keeper |

Supply is **fully accounted** (sum = 1,000,000,000). Float outside the owner/keeper cluster is
~20.5M AGCC (the 2% holder + trader dust).

## 7. USDT (pairToken) upgrade authority — downstream

USDT is a `TransparentUpgradeableProxy`:
- implementation `0x3263cd783823d04a6b9819517e0e6840d37ca3f4` (TetherToken / ArbitrumExtensionV2, verified)
- proxy admin `0x553ec478a66be27ba25a6bc5db20aec2ed6a1b4a` (a `ProxyAdmin` contract)
- proxy-admin owner `0x4dff9b5b0143e642a3f63a5bcf2d1c328e600bf8`

This is canonical Tether/Arbitrum governance and can upgrade USDT logic. It sits *downstream*
of AGCC (AGCC depends on USDT), is out of the deployer's control, and is the standard,
widely-accepted trust assumption for holding USDT. Noted for completeness.
