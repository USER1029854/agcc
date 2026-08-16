# Integrity checks

Purpose: make sure a diff-based review can't be blinded by a doctored baseline. Every "shared
building block" the target reuses is checked **against real upstream**, not against a copy that
shipped with the project.

## Summary

| Building block | Check | Result |
|----------------|-------|--------|
| OpenZeppelin v5.x (ERC20, Ownable, SafeERC20, EnumerableSet, Math, SafeCast, …) | byte-compare each embedded file against the exact upstream release it claims | **19/19 IDENTICAL** — see [`openzeppelin.md`](openzeppelin.md) |
| The pool (`0xa877…e210`) | prove it is a genuine PancakeSwap V2 factory pair (not a look-alike) | **PROVEN** via `getPair` + CREATE2 recomputation — see [`amm_authenticity.md`](amm_authenticity.md) |
| PancakeSwap V2 router / factory | verified canonical Arbitrum deployments; mutual consistency (`router.factory == pool.factory == factory`) | **CONSISTENT** |
| TokenDistributor runtime | deployed bytecode vs. source (revert-only) | **MATCHES** — see [`../recovered/tokenDistributor.md`](../recovered/tokenDistributor.md) |
| USDT proxy → implementation | resolve EIP-1967 slots | impl `0x3263…a3f4` = verified TetherToken; canonical |
| 7702 delegate | identify the wallet the whitelisted EOAs run | verified `TokenPocketSimple7702Account` (3rd-party, generic) |

## What was NOT altered

- The target's **entire OpenZeppelin base is upstream-identical**. There is **no** hidden mint,
  no altered `_update`/`transfer` hook inside the OZ layer, no backdoored `Ownable`. All custom
  behavior lives in the single `contracts/AGCCToken.sol` segment (TokenDistributor + AGCCToken),
  which is fully readable in `contracts/target/AGCCToken/AGCCToken.custom-excerpt.sol`.
- The pool is **provably** the real PancakeSwap V2 pair for (AGCC, USDT) — the price/burn
  mechanics act on authentic V2 pair code, not a substituted contract.

## What integrity checks can't cover

Byte-identity proves the *code* is genuine; it says nothing about *authority* or *parameters*.
The security-relevant risk here is not tampered building blocks — it's the **configuration and
off-chain keys** (self-referential oracle, permissionless burn, 100%-LP-holding whitelisted EOA,
97% owner). Those are captured in [`../state/`](../state/) and [`../UNRESOLVED.md`](../UNRESOLVED.md).
