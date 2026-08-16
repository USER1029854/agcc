# Live configuration state

Every parameter the code's correctness depends on, read live at **block 495176416 /
ts 1786892667**. Regenerate with `scratch/read_state.py` and `scratch/snapshot.py`
(raw JSON: [`../evidence/raw_json/snapshot.json`](../evidence/raw_json/snapshot.json)).

## Immutables (set once at construction — verified against constructor args)

| Field | Value | Note |
|-------|-------|------|
| `pairToken` | `0xfd08…cbb9` (USDT) | constructor arg; matches on-chain |
| `uniswapRouter` | `0x8cfe…a2eb` | `ARB_MAINNET_ROUTER` constant (PancakeSwap V2) |
| `liquidityPair` | `0xa877…e210` | created in constructor via factory |
| `tokenDistributor` | `0xb837…a1eb` | `new TokenDistributor(USDT)` in constructor |
| `name/symbol/decimals` | AGCC / AGCC / 18 | |
| `totalSupply` | 1,000,000,000e18 | fixed; no mint path |

Constructor args (decoded from creation calldata): `initialSupply_=1e27`,
`initialOwner_=0x66a7…c837`, `pairToken_=0xfd08…cbb9`. All consistent with live state.

## Owner-mutable parameters (live values)

| Parameter | Live value | Meaning / dependency |
|-----------|-----------|----------------------|
| `buyPaused` | **true** | Buys from the pair are blocked for non-whitelisted addresses. Still true — trading was never opened to the public. |
| `poolBurnCooldown` | **6900 s** (1 h 55 m) | Min gap between permissionless pool burns. Equals `DEFAULT_POOL_BURN_COOLDOWN`. |
| `minLpDividendUsdt` | **1,000,000** (= 1 USDT, 6-dec) | Min USDT value of the contract's AGCC balance before a sell triggers a fee→USDT swap. |
| `minLpRewardThresholdUsdt` | **1,000,000** (= 1 USDT) | Min USDT balance before holder-reward paging runs. Constructor default = `10**USDT.decimals()`. |
| `processRewardWaitBlock` | 20 | Blocks between holder-reward pages. |
| `repurchaseWallet` | `0xdc9d…4f34` | Receives 50% of tax-swap USDT. |
| `tradeOpener` | `0x0` | See authority notes. |

## Constants (from source — cannot change)

- Base trade tax `TRADE_TAX_BPS = 300` (3%). Sell-tax tiers **900 / 3000 / 6000 / 9000 bps**
  (9% / 30% / 60% / **90%**) triggered at drawdown tiers **500 / 1000 / 2000 / 3000 bps**
  (5% / 10% / 20% / 30%) below the daily opening price.
- Tax split: **1/3 burned, 2/3 retained** by the contract (later swapped to USDT).
- `POOL_BURN_BPS = 10` (0.1% of pool AGCC per permissionless burn).
- `MIN_SUPPLY_FOR_POOL_BURN = 21,000,000e18` (burns stop once circulating ≤ 21M).
- TWAP windows: opening = 1 h ending at UTC midnight; sell-tax TWAP = 30 min trailing;
  launch fixed-tax window = 30 min after first pool trade.

## Live derived / oracle state

| Quantity | Value | |
|----------|-------|---|
| `openingPrice` (USDT-wei/AGCC ×1e18) | 30,174 | daily open, self-referential |
| `currentAgccPrice` (spot) | 37,950 | from pool reserves |
| `currentSellTwapPrice` (30-min TWAP) | 37,950 | from same pool |
| `priceDropBps` | 0 | TWAP ≥ opening ⇒ no drawdown |
| `currentSellTaxBps` | **300 (3%)** | base tier, because price is *up*, not down |
| `lastPoolBurnTime` | 1,786,888,801 | |
| next burn allowed at | 1,786,895,701 | = last + 6900 |

## Coherence flags (facts for the auditor — not verdicts)

1. **Self-referential oracle.** `openingPrice`, the sell-tax TWAP, and the spot price are **all
   derived from the single `liquidityPair` pool**, with **no external oracle**. The dynamic
   sell tax (up to 90%) is priced entirely off a pool the token itself taxes into and burns from.
   *(Design fact; the pool is thin — 19K USDT — so its price is cheap to move.)*
2. **The permissionless burn feeds the oracle it reads.** `burnFromLiquidityPool()` removes AGCC
   from the same pool and calls `sync()`, which directly raises the pool's USDT/AGCC price — the
   exact quantity the opening-price/TWAP logic reads. Evidence: opening price rose
   10000 → 10071 → 14709 → 21723 → 30174 over 4 days while the keeper burned 36,453 AGCC and made
   tax-free micro-buys (see [`../evidence/burns_and_prices.md`](../evidence/burns_and_prices.md)).
3. **Decimal mismatch is internal-consistent.** AGCC is 18-dec, USDT 6-dec, so the "price"
   integers (~30k–38k) are USDT-wei per AGCC ×1e18. Opening vs TWAP are compared in the same
   units, so the tax math is self-consistent; the small magnitude is just the 1e-12 decimal
   offset, not a bug. `minLpDividendUsdt`/`minLpRewardThresholdUsdt` = 1e6 correctly match USDT's
   6 decimals.
4. **Buy-paused but tradeable by insiders.** `buyPaused = true` blocks the public from buying,
   yet whitelisted keys buy freely and anyone may sell — so the pool's price is set almost
   entirely by insider flow + the burn, not open-market buying. *(Configuration fact.)*
5. **Reserves == balances** (pool is in sync) — no hidden skim between `balanceOf` and reserves
   at capture time.
