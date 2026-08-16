# Recovered behavior — empirical simulation from an arbitrary unprivileged caller

The target is verified, so its logic is readable directly. But the headline claim — that
`burnFromLiquidityPool()` is a *permissionless* fund-touching function — is worth proving
against **current chain state** rather than only reading. This is that proof: every
state-changing external entry point was simulated via `eth_call` **from an arbitrary,
unfunded, unprivileged address** (`0x1111…1111`), against live state at block 495176416.

Raw output: [`../evidence/simulation_results.txt`](../evidence/simulation_results.txt).
Reproduce with `scratch/simulate.py`.

Method note: `eth_call` executes the function against real current state without persisting.
Revert data is decoded from the node's error payload. To demonstrate a *successful* burn I used
an `eth_call` **state override** that zeroes `lastPoolBurnTime` (storage slot 27 — confirmed:
slot 27 reads back the live `lastPoolBurnTime`), simulating the moment the cooldown has elapsed.

## Results

| Function | Caller | Outcome | Interpretation |
|----------|--------|---------|----------------|
| `burnFromLiquidityPool()` | `0x1111…1111` (arbitrary) | revert **`PoolBurnCooldownActive(1786895701)`** | **No access check.** Execution passes the supply check and reaches the cooldown gate; it reverts only because the 6900 s cooldown hasn't elapsed. `1786895701 = lastPoolBurnTime + poolBurnCooldown`. |
| `burnFromLiquidityPool()` | `0x1111…1111`, with `lastPoolBurnTime→0` override | **success (`0x`)** | Once the cooldown has passed, an **arbitrary unprivileged address executes the burn** — burning 0.1% of the pool's AGCC and calling `pair.sync()`. This is the permissionless drain/price-move, confirmed executable. |
| `burnFromLiquidityPool()` | `0xf0c26e…` (whitelisted keeper) | revert **`PoolBurnCooldownActive(1786895701)`** | The whitelist gives **no advantage** for this function — same gate. Confirms the function's only guard is the cooldown (+ the 21M supply floor), not identity. |
| `openTrading()` | `0x1111…1111` | revert **`NotTradeOpener(0x1111…1111)`** | Gated to `tradeOpener`, which is `0x0` — so **nobody** can open trading now; only the owner can appoint a new opener first. |
| `setWhitelist(rando,true)` | `0x1111…1111` | revert **`OwnableUnauthorizedAccount(0x1111…1111)`** | Owner-gated. |
| `setRepurchaseWallet(rando)` | `0x1111…1111` | revert **`OwnableUnauthorizedAccount`** | Owner-gated. |
| `setPoolBurnCooldown(0)` | `0x1111…1111` | revert **`OwnableUnauthorizedAccount`** | Owner-gated. |

## What this establishes

- `burnFromLiquidityPool()` is reachable and effective for **any** address (subject only to the
  2-hour cooldown and the 21,000,000-AGCC circulating floor, currently far off at ~999.96M).
  It is the one unauthenticated function that touches pool funds and moves the recorded price.
- Every *configuration/authority* setter is correctly `onlyOwner`. The only non-owner,
  non-cooldown-gated write on the whole contract is the burn.
- `openTrading()` is inert until the owner re-arms `tradeOpener`; the buy-pause is therefore an
  owner-controlled switch, not a permanent state.

## Corroborating history (not simulation)

The permissionless burn has already been exercised **51 times** on-chain, every ~2 hours, all by
the whitelisted keeper `0xf0c26e…` — see [`../evidence/burns_and_prices.md`](../evidence/burns_and_prices.md).
That the caller happened to be whitelisted is irrelevant to reachability (proven above): the
function never checks the whitelist.
