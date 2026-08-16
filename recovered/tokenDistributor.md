# Recovered behavior — TokenDistributor (`0xb837…a1eb`)

**Verified source available** (it is a contract defined inside the target's own flattened
source), so this is really a *confirmation* that the deployed runtime matches the source.

- Address: `0xb83765fa707d3890e1f851eceb9d9fe07dcea1eb`
- Deployed **inside AGCC's constructor** (same tx `0x96ce…8e39`, block 493710526) via
  `new TokenDistributor(pairToken)`.
- Source: `contracts/downstream/TokenDistributor/TokenDistributor.sol` (excerpt of the target).

## Source

```solidity
contract TokenDistributor {
  constructor(address token) {
    (bool ok, ) = token.call(
      abi.encodeWithSelector(IERC20.approve.selector, msg.sender, type(uint256).max)
    );
    require(ok, "approve");
  }
}
```

The constructor's only action: approve **its creator (the AGCC token)** to spend an unlimited
amount of `token` (USDT). It defines **no other functions**.

## Deployed runtime bytecode (recovered)

`contracts/downstream/TokenDistributor/runtime_bytecode.hex`:

```
0x60806040525f5ffdfea264697066735822...64736f6c634300081c0033
```

Disassembled: `PUSH1 0x80 PUSH1 0x40 MSTORE PUSH0 PUSH0 REVERT` — i.e. **it reverts on every
call**, with only metadata following. This exactly matches a contract that has a constructor but
no runtime entry points. `evmole` recovers **0 function selectors**, consistent.

## Role in the value path

During a user sell, AGCC swaps its retained-tax AGCC into USDT and directs the router to deliver
the USDT to the distributor (the pair's `swap` refuses `to == token0/token1`, so the token can't
receive directly). AGCC then pulls the USDT back with `safeTransferFrom(distributor, this, …)`
using the max approval granted at construction.

- Live standing approval confirmed: `USDT.allowance(distributor → AGCC) = max uint256`.
- Live balances: `USDT.balanceOf(distributor) = 0`, `AGCC.balanceOf(distributor) = 0` — it only
  holds funds transiently mid-swap.

**No independent authority.** The distributor cannot move funds on its own (no callable code);
it is a passive holding/approval shim fully controlled by the AGCC contract. Nothing here is
opaque or unresolved.
