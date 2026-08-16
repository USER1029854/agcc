# AMM authenticity — the pool is a genuine PancakeSwap V2 pair

The whole price/burn mechanism acts on `liquidityPair`. If that address were a look-alike
contract (custom `getReserves`, custom `sync`, a skim on `swap`), reading the verified pair
source would be misleading. So the pool's authenticity is proven two independent ways.

Reproduce: `scratch/simulate.py` (section "CREATE2 pair integrity").

## 1. The canonical factory recognizes it

```
factory.getPair(AGCC, USDT) == 0xa877733c5496f6a5a423fd855e635463c59ae210   ✅ (== the pool)
```

Where `factory = 0x02a84c1b3bbd7401a5f7fa98a384ebc70bb5749e` — the **canonical PancakeSwap V2
factory on Arbitrum One** — and this same factory is what both the router and the pair report:

```
router.factory() == pool.factory() == 0x02a8…749e   ✅ (mutually consistent)
```

## 2. The address is the deterministic CREATE2 of authentic pair init code

A PancakeSwap V2 pair address is `CREATE2(factory, keccak256(token0 ‖ token1), INIT_CODE_HASH)`.
Using the factory's own published constant:

```
factory.INIT_CODE_PAIR_HASH = 0x57224589c67f3f30a6b0d7a1b54cf3153ab84563bc609ef41dfb34f8b2974d2d
token0 = 0xdb26…777777 (AGCC)   token1 = 0xfd08…cbb9 (USDT)   [sorted]

computed = keccak256(0xff ‖ factory ‖ keccak256(token0‖token1) ‖ INIT_CODE_PAIR_HASH)[12:]
         = 0xa877733c5496f6a5a423fd855e635463c59ae210   ✅ (== the pool)
```

Because the address is pinned to that init-code hash, the deployed pair **cannot** be running
substituted logic — its bytecode is exactly what the factory's authentic pair init code produces.

## 3. Verified source on file

The pair's verified source is saved at `contracts/downstream/PancakeV2Pair_AGCC-USDT/` (10 files:
`PancakePair.sol`, `PancakeERC20.sol`, `UQ112x112.sol`, `Math.sol`, `SafeMath.sol`, and
interfaces). `token0 = AGCC`, `token1 = USDT`. It is standard PancakeSwap/Uniswap V2 pair code.

## Interpretation

The pool is authentic V2 code, so the reserves, cumulative-price accumulators, `sync`, and `swap`
behave exactly as the standard pair — including the property AGCC relies on (`swap` reverts
`INVALID_TO` when `to` is a pair token, which is why `TokenDistributor` exists). The router and
factory are the documented canonical PancakeSwap V2 Arbitrum deployments and are verified on file.
The interesting risk is not the AMM code — it's that the pool is **thin** and its price is read
self-referentially by the token (see [`../state/configuration.md`](../state/configuration.md)).
