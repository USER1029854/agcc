# Recovered behavior — the two "whitelisted contracts" are EIP-7702 EOAs

Both whitelisted addresses look like contracts to a naive `getCode` (they return code), which
is why they must be recovered carefully. They are **not** ordinary contracts.

## The delegation designator

`eth_getCode` for both returns the exact same 23 bytes:

```
0xef0100 cc0c946eecf01a4bc76bc333ea74ceb04756f17b
```

`0xef0100 ‖ <20-byte address>` is the **EIP-7702 delegation designator** (Pectra). It means the
address is an **externally-owned account** (a private key) that has installed a delegation to run
the code at `0xcc0c946eecf01a4bc76bc333ea74ceb04756f17b` when called. The private key retains
full control and can also transact directly.

Saved as `contracts/upstream/Whitelisted_076bcc/delegation_designator.hex` and
`contracts/upstream/BurnKeeper_f0c26e/delegation_designator.hex`.

## The delegate implementation (the code that runs)

`0xcc0c946eecf01a4bc76bc333ea74ceb04756f17b` = **`TokenPocketSimple7702Account`** — a *verified*
third-party smart-account wallet (TokenPocket), built on the standard ERC-4337
`Simple7702Account` base (ECDSA owner = the account key, batched `execute`, ERC-1271, receiver
hooks). Full source saved under `contracts/upstream/TokenPocket7702_delegate/`. It is a generic
wallet, **not** anything bespoke to AGCC — the authority it grants is exactly "whoever holds the
account's private key (or a valid signature / UserOp for it)".

## The two accounts and their recovered roles

### `0x076bcc6468721176dd1fde7bf16f93fb2c69fd9d` — whitelist #1 / liquidity owner
- **EOA** (7702-delegated to TokenPocket).
- Holds **9,462,163 AGCC (0.95%)**.
- Holds **100% of the pool's LP tokens** (99,999,999,999,999,000 of 1e17) ⇒ its key can
  `removeLiquidity` and drain the whole pool.
- **Whitelisted** ⇒ tax-exempt and exempt from the buy-pause.
- Standing **max AGCC approval to the PancakeSwap router** (`Approval` at block 493722326) ⇒ its
  key can route-sell tax-free at any time.
- This single key is effectively the custodian of the pool's value.

### `0xf0c26ef6ff12a3bf3f385b6cd9d253ca64160da0` — whitelist #2 / burn+trade keeper
- **EOA** (7702-delegated to TokenPocket).
- Holds dust AGCC (~39).
- **Whitelisted**; standing **max AGCC approval to router** (block 493724857).
- Observed behavior (from its tx history, `scratch/snapshot.py`):
  - `burnFromLiquidityPool()` (selector `0xdbf62889`) — **51 calls**, ~every 2 hours.
  - `swapExactTokensForTokens` (selector `0x38ed1739`) to the router — **tax-free micro-buys**
    of AGCC with USDT (e.g. amountIn 5614 and 1095 USDT-wei; path USDT→AGCC). Allowed to buy
    despite `buyPaused` because it is whitelisted.
- This is the automation that keeps the pool's price ticking upward and refreshes the TWAP
  observations the sell-tax oracle reads.

## Consequence for `_isContract()`

AGCC's `_isContract()` uses `extcodesize`, which is **23 (non-zero)** for a 7702-delegated EOA.
So AGCC treats both accounts as contracts and keeps them **off** the LP-holder reward list —
consistent with the observed `lpHolderCount = 0`. This is behavior worth noting but has no
security consequence beyond reward accounting.

## Why this matters for the audit

The task's canonical worst case — *"a separate account that holds a key and has permission to
sell the token cheaply"* — is present here concretely: `0x076bcc…` is a key-controlled account
that (a) owns all the liquidity, (b) holds 9.46M AGCC, (c) is tax-exempt, and (d) is pre-approved
to the router. Its code is a generic wallet; the real authority is **off-chain** and is listed in
[`../UNRESOLVED.md`](../UNRESOLVED.md).
