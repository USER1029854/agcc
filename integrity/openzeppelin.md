# OpenZeppelin baseline integrity

The target is a flattened single file. Every embedded OpenZeppelin file carries a
`// OpenZeppelin Contracts (last updated vX.Y.Z)` marker. For each one, the corresponding file
was fetched from the **exact upstream release tag** it claims
(`github.com/OpenZeppelin/openzeppelin-contracts@vX.Y.Z`), both sides normalized (strip SPDX /
pragma / import / version-comment lines, which the flattener rewrites), then compared.

Reproduce: `scratch/oz_integrity.py`. Machine-readable: `openzeppelin_diffs/summary.json`.

## Result: 19 / 19 byte-identical

| File | Claimed version | Result |
|------|-----------------|--------|
| `access/Ownable.sol` | v5.0.0 | ✅ identical |
| `token/ERC20/ERC20.sol` | v5.5.0 | ✅ identical |
| `token/ERC20/IERC20.sol` | v5.4.0 | ✅ identical |
| `token/ERC20/extensions/IERC20Metadata.sol` | v5.4.0 | ✅ identical |
| `token/ERC20/utils/SafeERC20.sol` | v5.5.0 | ✅ identical |
| `interfaces/draft-IERC6093.sol` | v5.5.0 | ✅ identical |
| `interfaces/IERC1363.sol` | v5.4.0 | ✅ identical |
| `interfaces/IERC20.sol` | v5.4.0 | ✅ identical |
| `interfaces/IERC165.sol` | v5.4.0 | ✅ identical |
| `utils/introspection/IERC165.sol` | v5.4.0 | ✅ identical |
| `utils/Context.sol` | v5.0.1 | ✅ identical |
| `utils/Comparators.sol` | v5.1.0 | ✅ identical |
| `utils/Panic.sol` | v5.1.0 | ✅ identical |
| `utils/SlotDerivation.sol` | v5.5.0 | ✅ identical |
| `utils/StorageSlot.sol` | v5.1.0 | ✅ identical |
| `utils/Arrays.sol` | v5.6.0 | ✅ identical |
| `utils/math/Math.sol` | v5.6.0 | ✅ identical |
| `utils/math/SafeCast.sol` | v5.6.0 | ✅ identical |
| `utils/structs/EnumerableSet.sol` | v5.6.0 | ✅ identical |

(Highest marker present is v5.6.0, so the project builds on OpenZeppelin Contracts **v5.6.0**;
files last changed in earlier releases correctly still carry their older "last updated" marker.)

## Interpretation

The OZ layer is genuine. The ERC20 accounting (`_update`, `_mint`, `_transfer`, `_approve`,
allowance handling), `Ownable`, `SafeERC20`, and `EnumerableSet` are all upstream code — there is
no hidden mint, fee hook, balance backdoor, or altered access modifier smuggled into the
"library" portion. A reviewer can therefore treat the OZ base as trusted and focus entirely on
the **custom** `contracts/AGCCToken.sol` segment (the `AGCCToken` + `TokenDistributor` code),
which is where every non-standard behavior lives.

`openzeppelin_diffs/` would contain a `.diff` per non-identical file; it is empty because there
were none (only `summary.json`).
