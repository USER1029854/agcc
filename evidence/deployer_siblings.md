# Evidence — the owner/deployer key's other deployments

The owner/deployer EOA `0x66a7ab7888df59d64f26f3c75c86d6f66cfac837` is the top authority over
AGCC (97% of supply + every admin role). Because that authority is an off-chain key, its
*behavior* is the only thing that can be evidenced — and it shows **serial deployment of bespoke,
unverified contracts** around the same time as AGCC. This bounds "who/what the owner key is":
an operator running several hand-rolled projects, not a one-off.

From the deployer's tx history (`scratch/approvals_deployer.py`, `scratch/siblings.py`):

| Contract | Created (UTC ts) | Runtime size | Verified | `evmole` selectors | Notes |
|----------|------------------|--------------|----------|--------------------|-------|
| `0x67033eb5c319fec8fd85d362ffe84df4d98ca1cf` | 1786862375 | 6,550 B | ❌ | 36 | bespoke; not an ERC20 (no name/symbol) |
| `0x2407a59a1761faa5f46d2115a86e36395db3e59f` | 1786887106 | 7,539 B | ❌ | 44 | bespoke; shares a code family with the others |
| `0x8d1961dd0ff9548f55169d256ab33f4f50e0f847` | 1786887287 | 7,734 B | ❌ | 46 | pausable (`paused()`/`unpause()` selectors present) |
| `0x6641aaf6d86fb24eb168f195937e297a67c502e6` | 1786890158 | 9,460 B | ❌ | 48 | near-identical to the next |
| `0xde8648249df02e87a75e1ba8e1c366f1e0d51e16` | 1786890342 | 9,462 B | ❌ | 48 | duplicate deployment of the previous |

Plus AGCC itself (`0xdb26…777777`) and its `TokenDistributor`, both deployed 1786523849.

## Relationship to AGCC's trust graph

**None of these five is in AGCC's trust graph.** AGCC does not store, call, or approve any of
them; none is the owner, whitelist, `repurchaseWallet`, or an AGCC holder. They neither hold
power over AGCC nor are depended on by it. They are recorded here **only** as behavioral evidence
about the shared owner key — deliberately *not* audited, because chasing them would be following
the deployer, not the target's code.

If future work shows any of them interacting with AGCC (e.g. receiving a whitelist grant or the
`tradeOpener` role), it would move into scope; as of block 495176416 none does.

## The deploy vector (for reference)

AGCC was created through the **Arachnid deterministic-deployment proxy**
`0x4e59b44847b379578588920ca78fbf26c0b4956c` (the same CREATE2 factory address on every EVM
chain, no admin/authority of its own). The creation calldata is `salt ‖ initcode`; the salt was
mined to produce the vanity address ending `…777777`. This explains why the target's
`getcontractcreation` shows the EOA as creator while the deploy is a CREATE2 — it is a standard,
trustless deployment path, not a privileged factory.
