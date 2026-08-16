# Evidence index

Raw, regenerable evidence backing the claims in the rest of the bundle. All of it comes from
Etherscan V2 (`chainid=42161`) and public Arbitrum RPC, captured around block **495176416 /
ts 1786892667** (2026-08-16 UTC).

| File | What it is |
|------|-----------|
| [`simulation_results.txt`](simulation_results.txt) | Raw output of `scratch/simulate.py` — storage-layout confirmation, CREATE2 pair proof, and the from-arbitrary-caller simulations of every state-changing function. |
| [`burns_and_prices.md`](burns_and_prices.md) | Full history of all 51 `LiquidityPoolBurned` events (the permissionless burn in action) and the 5 `OpeningPriceUpdated` events showing the self-referential opening price drift 10000 → 30174. |
| [`deployer_siblings.md`](deployer_siblings.md) | The owner key's 5 other (out-of-graph) bespoke deployments + the CREATE2 deploy vector. |
| [`raw_json/`](raw_json/) | Machine-readable state snapshots (see below). |

## `raw_json/`

| File | Contents |
|------|----------|
| `snapshot.json` | Consolidated single-block snapshot: reserves, prices, balances, LP, burn timing. |
| `state_agcc.json` | All AGCC view-function reads (addresses, params, oracle state). |
| `pool_state.json` | Pool internals: token0/1, factory, reserves, LP supply, actual balances. |
| `usdt_proxy.json` | USDT EIP-1967 implementation + admin. |
| `recover_Whitelisted_076bcc.json`, `recover_BurnKeeper_f0c26e.json` | `evmole` recovery output for the two 7702 accounts (0 selectors — they're EOAs). |

## Key numbers (for quick reference)

- Pool: **500,786 AGCC / 19,005.26 USDT**, in sync. USDT side ≈ **$19,005**.
- Supply: 1,000,000,000 AGCC; owner holds **97%**; 100% of pool LP held by one whitelisted EOA.
- Permissionless burns to date: **51**, totaling **36,453.63 AGCC** removed from the pool.
- Opening price (self-referential): **10000 → 30174** over 4 days (×3).
- Current sell tax: **3%** (price is up, so no drawdown tier active); max possible **90%**.

## Reproducing

Everything under `scratch/` is self-contained Python (pure-python keccak, `urllib` only, plus
`evmole` for selector recovery). Re-running the scripts against live state refreshes every figure.
