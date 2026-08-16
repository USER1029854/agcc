/// @dev Mid-contract that receives USDT from fee swaps. Pancake/Uniswap V2 pair.swap
/// reverts with INVALID_TO if `to` is token0 or token1 (the AGCC contract itself).
contract TokenDistributor {
  constructor(address token) {
    // Low-level approve: some USDT forks return no data.
    (bool ok, ) = token.call(
      abi.encodeWithSelector(IERC20.approve.selector, msg.sender, type(uint256).max)
    );
    require(ok, "approve");
  }
}
