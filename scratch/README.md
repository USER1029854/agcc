# Tooling (reproducible)

Self-contained Python used to build this bundle. No external signing libraries — `eth.py`
includes a pure-python keccak256. Only `evmole` (pip) is needed for selector recovery.

| Script | Purpose |
|--------|---------|
| `eth.py` | Etherscan V2 + Arbitrum RPC helpers, keccak/selector/ABI encoding. Run directly for a self-test. |
| `fetch_source.py <addr> <outdir>` | Fetch & unpack verified source (handles flattened / std-json / multi-file). |
| `read_state.py` | Read all AGCC view functions (addresses, params, oracle state). |
| `classify.py` | Contract-vs-EOA classification, pool internals, balances. |
| `resolve_proxy.py` | EIP-1967 proxy resolution (USDT), distributor bytecode, creation info. |
| `approvals_deployer.py` | Standing approvals, ProxyAdmin owner, constructor args, deployer tx list. |
| `events.py` / `events2.py` | Decode AGCC events (whitelist, burns, opening price, config changes) + creation tx. |
| `holders.py` | Full holder distribution via Transfer replay; approvals; LP-token holders. |
| `recover.py` / `siblings.py` | `evmole` selector recovery for unverified addresses. |
| `simulate.py` | Storage-layout check, CREATE2 pair proof, from-arbitrary-caller simulations. |
| `oz_integrity.py` | Byte-compare embedded OpenZeppelin files against exact upstream releases. |
| `snapshot.py` | Consolidated single-block state snapshot. |
| `gen_evidence.py` | Dump burn/opening-price history to `evidence/`. |

Keys used are the Etherscan V2 / Blockscout keys provided for this task (embedded in `eth.py`).
