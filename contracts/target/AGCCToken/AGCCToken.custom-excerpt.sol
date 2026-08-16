// contracts/AGCCToken.sol

interface IUniswapV2Router02 {
  function factory() external view returns (address);

  function getAmountsOut(
    uint256 amountIn,
    address[] calldata path
  ) external view returns (uint256[] memory amounts);

  function swapExactTokensForTokensSupportingFeeOnTransferTokens(
    uint256 amountIn,
    uint256 amountOutMin,
    address[] calldata path,
    address to,
    uint256 deadline
  ) external;
}

interface IUniswapV2Factory {
  function createPair(address tokenA, address tokenB) external returns (address pair);
}

interface IUniswapV2Pair {
  function token0() external view returns (address);
  function token1() external view returns (address);
  function getReserves()
    external
    view
    returns (uint112 reserve0, uint112 reserve1, uint32 blockTimestampLast);
  function price0CumulativeLast() external view returns (uint256);
  function price1CumulativeLast() external view returns (uint256);
  function sync() external;
}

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

contract AGCCToken is ERC20, Ownable {
  using EnumerableSet for EnumerableSet.AddressSet;
  using SafeERC20 for IERC20;
  uint256 public constant ARB_MAINNET_CHAIN_ID = 42161;
  uint256 public constant ARB_SEPOLIA_CHAIN_ID = 421614;

  /// @dev Official PancakeSwap V2 Router on Arbitrum One.
  address public constant ARB_MAINNET_ROUTER = 0x8cFe327CEc66d1C090Dd72bd0FF11d690C33a2Eb;
  /// @dev Uniswap V2-compatible Router02 on Arbitrum Sepolia (no official Pancake V2 router).
  address public constant ARB_SEPOLIA_ROUTER = 0xBf17B87892c75464868eBD944a11E92282C8fcfd;
  /// @dev Black-hole address receiving trade-tax burns and liquidity-pool burns.
  address public constant BURN_ADDRESS = 0x000000000000000000000000000000000000dEaD;

  mapping(address account => bool) public isWhitelisted;

  /// @notice Quote/liquidity counter-asset; expected to be USDT on deployment.
  address public immutable pairToken;
  /// @notice DEX V2 router (PancakeSwap on Arbitrum One).
  address public immutable uniswapRouter;
  /// @notice V2 AGCC/USDT pair created at construction via the router factory.
  address public immutable liquidityPair;
  /// @notice Receives USDT from sell-time fee swaps (cannot swap to this token).
  address public immutable tokenDistributor;

  /// @notice Wallet receiving 1/3 of every trade tax; settable by owner.
  address public repurchaseWallet;
  /// @notice Cumulative tax share retained by this contract (2/3 of each trade tax).
  /// @dev Cleared when the contract's full AGCC balance is swapped on a sell.
  uint256 public retainedTax;
  /// @notice Minimum USDT value of this contract's AGCC balance required to trigger a tax swap.
  uint256 public minLpDividendUsdt;
  /// @notice Minimum USDT balance on this contract required to page holder rewards.
  uint256 public minLpRewardThresholdUsdt;
  /// @notice Blocks to wait between holder-reward pages on DEX buys/sells.
  /// @dev Plain wallet transfers never page. Snapshot is only taken when `_rewardIndex == 0`
  /// (or when the ring wraps), never refreshed mid-cycle.
  uint256 public processRewardWaitBlock = 20;
  /// @dev Next `_lpHolders` index to pay (Panda-style ring).
  uint256 private _rewardIndex;
  /// @dev Block when the last holder-reward page ran. 0 = never.
  uint256 private _progressRewardBlock;

  /// @dev Base trade tax is 3%. Sell tax increases with drawdown from the daily
  /// opening price. Buy and sell share the same 1/3 burn / 2/3 retained split.
  /// On a user sell (before pair.swap), if the AGCC balance meets `minLpDividendUsdt`,
  /// it is swapped to USDT via `tokenDistributor` (50% repurchase / 50% holders).
  /// Holder USDT is paged on DEX buys and sells (not plain transfers), continuing from
  /// `_rewardIndex` under `processRewardWaitBlock`. Reward snapshots are fixed for a
  /// full ring and only retaken when the index is 0 / wraps.
  uint256 public constant TRADE_TAX_BPS = 300;
  uint256 public constant SELL_TAX_TIER1_BPS = 900;
  uint256 public constant SELL_TAX_TIER2_BPS = 3_000;
  uint256 public constant SELL_TAX_TIER3_BPS = 6_000;
  uint256 public constant SELL_TAX_TIER4_BPS = 9_000;
  uint256 public constant DROP_TIER1_BPS = 500;
  uint256 public constant DROP_TIER2_BPS = 1_000;
  uint256 public constant DROP_TIER3_BPS = 2_000;
  uint256 public constant DROP_TIER4_BPS = 3_000;
  uint256 public constant BPS_DENOMINATOR = 10_000;
  uint256 public constant PRICE_SCALE = 1e18;
  /// @dev Burn 0.1% of AGCC held by the liquidity pair each call.
  uint256 public constant POOL_BURN_BPS = 10;
  /// @dev Stop pool burns once circulating supply is at or below 21,000,000 AGCC.
  uint256 public constant MIN_SUPPLY_FOR_POOL_BURN = 21_000_000 ether;
  /// @dev Default cooldown: 1 hour 55 minutes.
  uint256 public constant DEFAULT_POOL_BURN_COOLDOWN = 1 hours + 55 minutes;
  /// @dev Opening price uses the V2 TWAP over this window ending at UTC midnight.
  uint256 public constant OPENING_TWAP_WINDOW = 1 hours;
  /// @dev Sell-tax drawdown uses the V2 TWAP over this trailing window.
  uint256 public constant SELL_TWAP_WINDOW = 30 minutes;
  /// @dev After the first pool trade, sell tax stays at 3% for this window.
  uint256 public constant LAUNCH_FIXED_SELL_TAX_WINDOW = 30 minutes;
  /// @dev Max slippage for retained-tax → USDT LP dividend swaps (10%).
  uint256 public constant LP_DIVIDEND_SLIPPAGE_BPS = 1_000;
  /// @dev Gas budget for one holder-reward page (Panda `processReward(350000)`).
  uint256 public constant PROCESS_REWARD_GAS = 350_000;

  /// @notice Daily opening price of AGCC in USDT (`pairToken`) units, scaled by 1e18
  /// (USDT wei per 1 AGCC). Set from the prior hour's TWAP when available.
  uint256 public openingPrice;
  /// @notice UTC day index (`block.timestamp / 1 days`) of the last opening-price update.
  uint256 public lastOpeningPriceDay;
  /// @dev Uniswap V2 UQ112x112 cumulative AGCC/USDT price sampled for the next open.
  uint256 private _preOpenPriceCumulative;
  /// @dev Timestamp of `_preOpenPriceCumulative` (ideally UTC midnight - 1 hour).
  uint32 private _preOpenTimestamp;
  /// @dev UTC day index that `_preOpen*` is intended to open.
  uint256 private _preOpenForDay;

  /// @notice Timestamp of the first AGCC transfer that touches `liquidityPair` (0 = none yet).
  /// @dev Sell tax is fixed at 3% for `LAUNCH_FIXED_SELL_TAX_WINDOW` after this time.
  uint256 public poolTradeStartTime;

  /// @notice Snapshotted rewards balance used for paging distribution.
  uint256 public rewardBalanceSnapshot;
  /// @notice Snapshotted LP token total supply used for paging distribution.
  uint256 public rewardHoldTokenTotalSnapshot;

  struct Observation {
    uint256 priceCumulative;
    uint32 timestamp;
  }

  /// @notice Earlier observation point for 30 minutes TWAP (~15-30 minutes ago).
  Observation public obsPrior;
  /// @notice Current observation point for 30 minutes TWAP (~0-15 minutes ago).
  Observation public obsCurrent;
  /// @notice Cooldown between liquidity-pool burns.
  uint256 public poolBurnCooldown = DEFAULT_POOL_BURN_COOLDOWN;
  /// @notice Timestamp of the last successful pool burn.
  uint256 public lastPoolBurnTime;

  /// @notice When true, buys from the liquidity pair are blocked (whitelist exempt).
  /// @dev Defaults to true: buying is disabled until `openTrading` is called.
  bool public buyPaused = true;
  /// @notice Address authorized to call `openTrading` once; cleared after a successful open.
  address public tradeOpener;

  /// @dev Confirmed LP holders. Updated when the previous trade's pending queue is checked.
  EnumerableSet.AddressSet private _lpHolders;
  /// @dev Last trade's participants (non-pair). Checked for LP on the next transfer.
  EnumerableSet.AddressSet private _pendingTraders;

  bool private _processingTax;
  bool private _processingLpDividend;
  bool private _processingBurn;

  error InvalidAddress();
  error TransferToZeroAddress();
  error InvalidPairToken(address token);
  error UnsupportedChain(uint256 chainId);
  error PoolBurnCooldownActive(uint256 nextBurnTime);
  error PoolBurnSupplyTooLow(uint256 totalSupply);
  error PoolBurnAmountZero();
  error BuyPaused();
  error NotTradeOpener(address account);
  error TradingAlreadyOpen();

  event WhitelistUpdated(address indexed account, bool status);
  event RepurchaseWalletUpdated(address indexed wallet);
  event MinLpDividendUsdtUpdated(uint256 amount);
  event MinLpRewardThresholdUsdtUpdated(uint256 amount);
  event LpDividendDistributed(
    address indexed repurchaseWallet,
    uint256 agccAmount,
    uint256 repurchaseUsdt,
    uint256 holderRewardUsdt
  );
  event HolderRewardPaid(address indexed account, uint256 amount);
  event ProcessRewardWaitBlockUpdated(uint256 waitBlock);
  event TradeTaxDistributed(
    address indexed from,
    uint256 taxAmount,
    uint256 burnAmount,
    uint256 retainedAmount
  );
  event OpeningPriceUpdated(uint256 price, uint256 day);
  event PoolTradeStarted(uint256 timestamp);
  event PoolBurnCooldownUpdated(uint256 cooldown);
  event LiquidityPoolBurned(address indexed caller, uint256 amount, uint256 timestamp);
  event TradeOpenerUpdated(address indexed opener);
  event TradingOpened(address indexed opener);
  event LiquidityPairCreated(
    address indexed pair,
    address indexed token,
    address indexed router
  );
  event LpHolderAdded(address indexed account);
  event LpHolderRemoved(address indexed account);

  /// @param pairToken_ USDT (or USDT-like) address used to create the AGCC/USDT pair.
  constructor(
    uint256 initialSupply_,
    address initialOwner_,
    address pairToken_
  ) ERC20("AGCC", "AGCC") Ownable(initialOwner_) {
    if (pairToken_ == address(0) || pairToken_ == address(this)) {
      revert InvalidPairToken(pairToken_);
    }

    address router = _uniswapRouterForChain(block.chainid);
    address factory = IUniswapV2Router02(router).factory();
    // Pair AGCC directly with USDT (not AGC).
    address pair = IUniswapV2Factory(factory).createPair(address(this), pairToken_);

    pairToken = pairToken_;
    uniswapRouter = router;
    liquidityPair = pair;
    tokenDistributor = address(new TokenDistributor(pairToken_));
    // 1 whole pairToken unit (1 USDT on 6-decimal Arb USDT; 1e18 on 18-decimal mocks).
    minLpRewardThresholdUsdt = 10 ** uint256(IERC20Metadata(pairToken_).decimals());

    _mint(initialOwner_, initialSupply_);
    emit LiquidityPairCreated(pair, pairToken_, router);
  }

  /// @notice Whitelisted accounts are exempt from buy pause and buy/sell tax.
  function setWhitelist(address account, bool status) external onlyOwner {
    if (account == address(0)) revert InvalidAddress();

    isWhitelisted[account] = status;
    emit WhitelistUpdated(account, status);
  }

  /// @notice Designate the single address allowed to call `openTrading`.
  function setTradeOpener(address opener_) external onlyOwner {
    if (opener_ == address(0)) revert InvalidAddress();
    tradeOpener = opener_;
    emit TradeOpenerUpdated(opener_);
  }

  /// @notice Open buying from the liquidity pair. One-shot: closed -> open only.
  /// @dev Only `tradeOpener` may call. Clears `tradeOpener` to address(0) after opening.
  function openTrading() external {
    if (msg.sender != tradeOpener) revert NotTradeOpener(msg.sender);
    if (!buyPaused) revert TradingAlreadyOpen();

    buyPaused = false;
    tradeOpener = address(0);
    emit TradingOpened(msg.sender);
  }

  /// @notice Set the wallet that receives 50% of USDT from retained-tax swaps.
  function setRepurchaseWallet(address wallet_) external onlyOwner {
    if (wallet_ == address(0)) revert InvalidAddress();
    repurchaseWallet = wallet_;
    emit RepurchaseWalletUpdated(wallet_);
  }

  /// @notice Minimum USDT value of this contract's AGCC balance before a tax swap is triggered.
  function setMinLpDividendUsdt(uint256 amount_) external onlyOwner {
    minLpDividendUsdt = amount_;
    emit MinLpDividendUsdtUpdated(amount_);
  }

  /// @notice Minimum USDT balance retained for holders before reward paging runs.
  function setMinLpRewardThresholdUsdt(uint256 amount_) external onlyOwner {
    minLpRewardThresholdUsdt = amount_;
    emit MinLpRewardThresholdUsdtUpdated(amount_);
  }

  function setProcessRewardWaitBlock(uint256 waitBlock_) external onlyOwner {
    processRewardWaitBlock = waitBlock_;
    emit ProcessRewardWaitBlockUpdated(waitBlock_);
  }

  function rewardIndex() external view returns (uint256) {
    return _rewardIndex;
  }

  function progressRewardBlock() external view returns (uint256) {
    return _progressRewardBlock;
  }

  function setPoolBurnCooldown(uint256 cooldown) external onlyOwner {
    poolBurnCooldown = cooldown;
    emit PoolBurnCooldownUpdated(cooldown);
  }

  /// @notice Burns 0.1% of AGCC currently held by the liquidity pair into `BURN_ADDRESS`.
  /// @dev Callable by anyone. Disabled when circulating supply <= 21,000,000.
  function burnFromLiquidityPool() external {
    uint256 circulating = circulatingSupply();
    if (circulating <= MIN_SUPPLY_FOR_POOL_BURN) {
      revert PoolBurnSupplyTooLow(circulating);
    }

    if (lastPoolBurnTime != 0) {
      uint256 nextBurnTime = lastPoolBurnTime + poolBurnCooldown;
      if (block.timestamp < nextBurnTime) {
        revert PoolBurnCooldownActive(nextBurnTime);
      }
    }

    uint256 burnAmount = (balanceOf(liquidityPair) * POOL_BURN_BPS) / BPS_DENOMINATOR;
    if (burnAmount == 0) {
      revert PoolBurnAmountZero();
    }

    lastPoolBurnTime = block.timestamp;
    _transferToBurn(liquidityPair, burnAmount);
    IUniswapV2Pair(liquidityPair).sync();

    emit LiquidityPoolBurned(msg.sender, burnAmount, block.timestamp);
  }

  /// @notice Tokens still in circulation (`totalSupply` minus balance at `BURN_ADDRESS`).
  function circulatingSupply() public view returns (uint256) {
    return totalSupply() - balanceOf(BURN_ADDRESS);
  }

  /// @notice Confirmed LP holders (updated one trade later from the pending queue).
  function getLpHolders() external view returns (address[] memory) {
    return _lpHolders.values();
  }

  function lpHolderCount() external view returns (uint256) {
    return _lpHolders.length();
  }

  function isLpHolder(address account) external view returns (bool) {
    return _lpHolders.contains(account);
  }

  /// @notice Participants of the last AGCC transfer, awaiting LP check on the next transfer.
  function getPendingTraders() external view returns (address[] memory) {
    return _pendingTraders.values();
  }

  function pendingTraderCount() external view returns (uint256) {
    return _pendingTraders.length();
  }

  /// @dev Transfers to the zero address are forbidden; protocol burns use `BURN_ADDRESS`.
  function transfer(address to, uint256 value) public override returns (bool) {
    if (to == address(0)) revert TransferToZeroAddress();
    return super.transfer(to, value);
  }

  /// @dev Transfers to the zero address are forbidden; protocol burns use `BURN_ADDRESS`.
  function transferFrom(address from, address to, uint256 value) public override returns (bool) {
    if (to == address(0)) revert TransferToZeroAddress();
    return super.transferFrom(from, to, value);
  }

  function _update(address from, address to, uint256 value) internal override {
    if (!_processingTax && !_processingLpDividend && !_processingBurn) {
      if (from != address(0) && to != address(0) && value > 0) {
        _maybeUpdateOpeningPrice();
        _maybeUpdateSellTwapObservation();
        _maybeMarkPoolTradeStart(from, to);

        if (from == liquidityPair) {
          // Buy: pair -> user. Default paused; whitelist may still buy.
          if (buyPaused && !isWhitelisted[to]) {
            revert BuyPaused();
          }
          if (!isWhitelisted[to]) {
            value = _takeAndDistributeTax(from, value, TRADE_TAX_BPS);
          }
        } else if (to == liquidityPair) {
          if (!isWhitelisted[from]) {
            value = _takeAndDistributeTax(from, value, currentSellTaxBps());
          }
        }
      }
    }

    // Sell-time swap (Panda-style): runs during user → pair transfer, before
    // the outer pair.swap, so the pair lock is not held. Buys must not swap
    // (pair is already locked inside pair.swap).
    // MUST execute BEFORE super._update (user token deposit into pair) to prevent
    // nested swap reserve calculation conflicts.
    if (
      !_processingTax &&
      !_processingLpDividend &&
      !_processingBurn &&
      from != address(0) &&
      to != address(0)
    ) {
      if (to == liquidityPair) {
        _maybeDistributeLpDividend();
      }
    }

    super._update(from, to, value);

    // Skip mint, tax-internal, LP-dividend, and black-hole burn transfers.
    if (
      !_processingTax &&
      !_processingLpDividend &&
      !_processingBurn &&
      from != address(0) &&
      to != address(0)
    ) {
      _processPendingTradersAndEnqueue(from, to);

      // Page holder USDT on DEX buy/sell only (plain transfers never distribute).
      // Mid-cycle snapshots are not refreshed — new swap USDT waits until the ring
      // wraps to index 0 so the cycle stays mathematically normalized.
      if (from == liquidityPair || to == liquidityPair) {
        _processHolderRewards();
      }
    }
  }

  /// @dev If this contract's AGCC balance is worth at least `minLpDividendUsdt`, swap
  /// the entire balance to USDT through `tokenDistributor`. 50% goes to repurchase;
  /// 50% stays for holder paging. Swap failure is swallowed so a router revert cannot brick sells.
  function _maybeDistributeLpDividend() private {
    address repurchase = repurchaseWallet;
    address distributor = tokenDistributor;
    uint256 minUsdt = minLpDividendUsdt;
    if (repurchase == address(0) || minUsdt == 0) {
      return;
    }

    uint256 agccAmount = balanceOf(address(this));
    if (agccAmount == 0) {
      return;
    }

    address[] memory path = new address[](2);
    path[0] = address(this);
    path[1] = pairToken;

    uint256 usdtValue;
    try IUniswapV2Router02(uniswapRouter).getAmountsOut(agccAmount, path) returns (
      uint256[] memory amounts
    ) {
      if (amounts.length == 0) {
        return;
      }
      usdtValue = amounts[amounts.length - 1];
    } catch {
      return;
    }
    if (usdtValue < minUsdt) {
      return;
    }

    uint256 amountOutMin =
      (usdtValue * (BPS_DENOMINATOR - LP_DIVIDEND_SLIPPAGE_BPS)) / BPS_DENOMINATOR;

    _processingLpDividend = true;

    IERC20(address(this)).forceApprove(uniswapRouter, agccAmount);

    try IUniswapV2Router02(uniswapRouter).swapExactTokensForTokensSupportingFeeOnTransferTokens(
      agccAmount,
      amountOutMin,
      path,
      distributor,
      block.timestamp
    ) {} catch {
      IERC20(address(this)).forceApprove(uniswapRouter, 0);
      _processingLpDividend = false;
      return;
    }

    uint256 usdtAmount = IERC20(pairToken).balanceOf(distributor);
    if (usdtAmount > 0) {
      IERC20(pairToken).safeTransferFrom(distributor, address(this), usdtAmount);
    }

    uint256 toRepurchase = usdtAmount / 2;
    uint256 toHolders = usdtAmount - toRepurchase;

    if (toRepurchase > 0) {
      IERC20(pairToken).safeTransfer(repurchase, toRepurchase);
    }

    retainedTax = 0;
    IERC20(address(this)).forceApprove(uniswapRouter, 0);
    _processingLpDividend = false;

    emit LpDividendDistributed(repurchase, agccAmount, toRepurchase, toHolders);
  }

  /// @dev Panda-style gas-capped page over `_lpHolders`. Share = USDT * LP / LP.totalSupply.
  /// Unlisted LP (pair, contracts, not-yet-confirmed) keeps its share on this contract.
  /// Called on DEX buy/sell after pending LP sync. Snapshot only when index is 0 / wraps.
  function _processHolderRewards() private {
    if (_progressRewardBlock != 0 && _progressRewardBlock + processRewardWaitBlock > block.number) {
      return;
    }

    IERC20 reward = IERC20(pairToken);
    IERC20 holdToken = IERC20(liquidityPair);

    uint256 shareholderCount = _lpHolders.length();
    if (shareholderCount == 0) {
      return;
    }

    uint256 gasUsed = 0;
    uint256 iterations = 0;
    uint256 gasLeft = gasleft();
    uint256 index = _rewardIndex;

    // Snapshot reward balance and LP total supply only at the start of a cycle.
    if (index == 0) {
      uint256 currentBalance = reward.balanceOf(address(this));
      if (currentBalance < minLpRewardThresholdUsdt) {
        return;
      }
      rewardBalanceSnapshot = currentBalance;
      rewardHoldTokenTotalSnapshot = holdToken.totalSupply();
    }

    uint256 snapshot = rewardBalanceSnapshot;
    uint256 holdTokenTotalSnapshot = rewardHoldTokenTotalSnapshot;

    if (snapshot == 0 || holdTokenTotalSnapshot == 0) {
      return;
    }

    while (gasleft() > 50_000 && gasUsed < PROCESS_REWARD_GAS && iterations < shareholderCount) {
      if (index >= shareholderCount) {
        index = 0;
        uint256 currentBalance = reward.balanceOf(address(this));
        if (currentBalance < minLpRewardThresholdUsdt) {
          break;
        }
        rewardBalanceSnapshot = currentBalance;
        rewardHoldTokenTotalSnapshot = holdToken.totalSupply();
        snapshot = rewardBalanceSnapshot;
        holdTokenTotalSnapshot = rewardHoldTokenTotalSnapshot;
        if (snapshot == 0 || holdTokenTotalSnapshot == 0) {
          break;
        }
      }

      address shareHolder = _lpHolders.at(index);
      uint256 tokenBalance = holdToken.balanceOf(shareHolder);
      if (tokenBalance > 0) {
        uint256 amount = (snapshot * tokenBalance) / holdTokenTotalSnapshot;
        if (amount > 0 && reward.balanceOf(address(this)) >= amount) {
          // Low-level call to safely transfer USDT (ignoring blacklist reverts,
          // and supporting both standard ERC20 and non-standard no-return ERC20).
          (bool success, bytes memory data) = address(reward).call(
            abi.encodeWithSelector(IERC20.transfer.selector, shareHolder, amount)
          );
          if (success && (data.length == 0 || abi.decode(data, (bool)))) {
            emit HolderRewardPaid(shareHolder, amount);
          }
        }
      }

      gasUsed += gasLeft - gasleft();
      gasLeft = gasleft();
      unchecked {
        ++index;
        ++iterations;
      }
    }

    _rewardIndex = index;
    _progressRewardBlock = block.number;
  }

  /// @dev On trade N+1: check trade N's pending users for LP and update `_lpHolders`.
  /// Then replace the pending queue with the current trade's non-pair users.
  function _processPendingTradersAndEnqueue(address from, address to) private {
    address[] memory pending = _pendingTraders.values();
    uint256 pendingLen = pending.length;

    for (uint256 i = 0; i < pendingLen; ++i) {
      address account = pending[i];
      _pendingTraders.remove(account);

      if (IERC20(liquidityPair).balanceOf(account) > 0 && !_isContract(account)) {
        if (_lpHolders.add(account)) {
          emit LpHolderAdded(account);
        }
      } else if (_lpHolders.remove(account)) {
        emit LpHolderRemoved(account);
      }
    }

    _enqueuePendingTrader(from);
    _enqueuePendingTrader(to);
  }

  function _enqueuePendingTrader(address account) private {
    if (account == address(0) || account == liquidityPair || _isContract(account)) {
      return;
    }
    _pendingTraders.add(account);
  }

  /// @dev Panda-style: contracts (pair, router, vaults, this token) stay off the LP list.
  /// `extcodesize` is 0 during a contract's own constructor, same as Panda.
  function _isContract(address account) private view returns (bool) {
    uint256 size;
    assembly {
      size := extcodesize(account)
    }
    return size > 0;
  }

  /// @dev Record the pre-open TWAP start sample, then set opening price on first transfer
  /// after UTC midnight from the prior hour's TWAP (spot fallback if no sample).
  function _maybeUpdateOpeningPrice() private {
    uint256 currentDay = block.timestamp / 1 days;
    _maybeRecordPreOpenObservation(currentDay);

    if (currentDay <= lastOpeningPriceDay) {
      return;
    }

    uint256 dayStart = currentDay * 1 days;
    uint256 price = _openingTwapPrice(currentDay, dayStart);
    if (price == 0) {
      price = openingPrice;
    }
    if (price == 0) {
      price = currentAgccPrice();
    }
    if (price == 0) {
      return;
    }

    openingPrice = price;
    lastOpeningPriceDay = currentDay;
    emit OpeningPriceUpdated(price, currentDay);
  }

  /// @dev Once per upcoming UTC day, sample cumulative price at (midnight - 1 hour) when possible.
  function _maybeRecordPreOpenObservation(uint256 currentDay) private {
    uint256 nextDay = currentDay + 1;
    if (_preOpenForDay >= nextDay) {
      return;
    }

    uint256 nextDayStart = nextDay * 1 days;
    uint256 windowStart = nextDayStart - OPENING_TWAP_WINDOW;
    if (block.timestamp < windowStart) {
      return;
    }

    (uint256 cumulative, uint32 sampledAt) = _agccPriceCumulativeAt(uint32(windowStart));
    if (sampledAt == 0) {
      (cumulative, sampledAt) = _currentAgccPriceCumulative();
    }
    if (sampledAt == 0) {
      return;
    }

    _preOpenPriceCumulative = cumulative;
    _preOpenTimestamp = sampledAt;
    _preOpenForDay = nextDay;
  }

  /// @dev TWAP over [pre-open sample, UTC midnight] for `currentDay`, or 0 if unavailable.
  function _openingTwapPrice(
    uint256 currentDay,
    uint256 dayStart
  ) private view returns (uint256) {
    if (_preOpenForDay != currentDay || _preOpenTimestamp == 0) {
      return 0;
    }
    if (_preOpenTimestamp >= dayStart) {
      return 0;
    }

    (uint256 cumEnd, uint32 endTime) = _agccPriceCumulativeAt(uint32(dayStart));
    if (endTime == 0) {
      (cumEnd, endTime) = _currentAgccPriceCumulative();
    }
    if (endTime <= _preOpenTimestamp) {
      return 0;
    }

    uint32 timeElapsed = endTime - _preOpenTimestamp;
    return _twapFromCumulative(_preOpenPriceCumulative, cumEnd, timeElapsed);
  }

  /// @dev Current counterfactual Uniswap V2 cumulative AGCC/USDT price (UQ112x112).
  function _currentAgccPriceCumulative() private view returns (uint256 cumulative, uint32 timestamp) {
    return _agccPriceCumulativeAt(uint32(block.timestamp));
  }

  /// @dev Cumulative AGCC/USDT price as of `targetTime` when reconstructible from pair state.
  /// Returns (0, 0) if reserves are empty or `targetTime` is before the pair's last update.
  function _agccPriceCumulativeAt(
    uint32 targetTime
  ) private view returns (uint256 cumulative, uint32 usedTime) {
    if (targetTime > block.timestamp) {
      return (0, 0);
    }

    IUniswapV2Pair pair = IUniswapV2Pair(liquidityPair);
    uint256 price0Cumulative = pair.price0CumulativeLast();
    uint256 price1Cumulative = pair.price1CumulativeLast();
    (uint112 reserve0, uint112 reserve1, uint32 blockTimestampLast) = pair.getReserves();

    if (reserve0 == 0 || reserve1 == 0) {
      return (0, 0);
    }
    // Cannot reconstruct a cumulative older than the last reserve update.
    if (targetTime < blockTimestampLast) {
      return (0, 0);
    }

    uint32 timeElapsed = targetTime - blockTimestampLast;
    if (timeElapsed > 0) {
      // Overflow is intentional / matches Uniswap V2 cumulative arithmetic.
      unchecked {
        price0Cumulative += ((uint256(reserve1) << 112) / uint256(reserve0)) * timeElapsed;
        price1Cumulative += ((uint256(reserve0) << 112) / uint256(reserve1)) * timeElapsed;
      }
    }

    cumulative = pair.token0() == address(this) ? price0Cumulative : price1Cumulative;
    usedTime = targetTime;
  }

  /// @dev Decode UQ112x112 TWAP into PRICE_SCALE (1e18) USDT-per-AGCC units.
  function _twapFromCumulative(
    uint256 cumStart,
    uint256 cumEnd,
    uint32 timeElapsed
  ) private pure returns (uint256) {
    if (timeElapsed == 0 || cumEnd < cumStart) {
      return 0;
    }
    unchecked {
      uint256 priceAverage = (cumEnd - cumStart) / timeElapsed;
      return (priceAverage * PRICE_SCALE) >> 112;
    }
  }

  /// @notice Spot price of AGCC from the AGCC/USDT pair, in USDT units scaled by 1e18.
  function currentAgccPrice() public view returns (uint256) {
    (uint112 reserve0, uint112 reserve1, ) = IUniswapV2Pair(liquidityPair).getReserves();

    uint256 reserveAgcc;
    uint256 reservePairToken;
    if (IUniswapV2Pair(liquidityPair).token0() == address(this)) {
      reserveAgcc = reserve0;
      reservePairToken = reserve1;
    } else {
      reserveAgcc = reserve1;
      reservePairToken = reserve0;
    }

    if (reserveAgcc == 0) {
      return 0;
    }

    return (reservePairToken * PRICE_SCALE) / reserveAgcc;
  }

  /// @dev Keep a rolling cumulative sample so trailing 30m TWAP remains available after trades.
  function _maybeUpdateSellTwapObservation() private {
    (uint256 cumNow, uint32 timeNow) = _currentAgccPriceCumulative();
    if (timeNow == 0) {
      return;
    }

    if (obsCurrent.timestamp == 0) {
      obsCurrent = Observation(cumNow, timeNow);
      obsPrior = Observation(cumNow, timeNow);
      return;
    }

    if (timeNow >= obsCurrent.timestamp + 15 minutes) {
      obsPrior = obsCurrent;
      obsCurrent = Observation(cumNow, timeNow);
    }
  }

  /// @notice Trailing ~30 minute V2 TWAP of AGCC in USDT units scaled by 1e18.
  function currentSellTwapPrice() public view returns (uint256) {
    (uint256 cumNow, uint32 timeNow) = _currentAgccPriceCumulative();
    if (timeNow == 0 || obsPrior.timestamp == 0) {
      return 0;
    }

    uint32 timeElapsed = timeNow - obsPrior.timestamp;
    if (timeElapsed == 0) {
      return 0;
    }

    return _twapFromCumulative(obsPrior.priceCumulative, cumNow, timeElapsed);
  }

  /// @notice Drawdown from opening price to the trailing 30m TWAP, in basis points.
  function priceDropBps() public view returns (uint256) {
    uint256 openPrice = openingPrice;
    if (openPrice == 0) {
      return 0;
    }

    uint256 currentPrice = currentSellTwapPrice();
    if (currentPrice == 0 || currentPrice >= openPrice) {
      return 0;
    }

    return ((openPrice - currentPrice) * BPS_DENOMINATOR) / openPrice;
  }

  /// @dev Record the first buy/sell/add that touches the liquidity pair.
  function _maybeMarkPoolTradeStart(address from, address to) private {
    if (poolTradeStartTime != 0) {
      return;
    }
    if (from != liquidityPair && to != liquidityPair) {
      return;
    }
    poolTradeStartTime = block.timestamp;
    emit PoolTradeStarted(block.timestamp);
  }

  /// @notice Dynamic sell tax based on drawdown from the daily opening price.
  /// @dev Fixed at 3% for `LAUNCH_FIXED_SELL_TAX_WINDOW` after the first pool trade.
  function currentSellTaxBps() public view returns (uint256) {
    uint256 start = poolTradeStartTime;
    if (start != 0 && block.timestamp < start + LAUNCH_FIXED_SELL_TAX_WINDOW) {
      return TRADE_TAX_BPS;
    }

    uint256 dropBps = priceDropBps();

    if (dropBps >= DROP_TIER4_BPS) {
      return SELL_TAX_TIER4_BPS;
    }
    if (dropBps >= DROP_TIER3_BPS) {
      return SELL_TAX_TIER3_BPS;
    }
    if (dropBps >= DROP_TIER2_BPS) {
      return SELL_TAX_TIER2_BPS;
    }
    if (dropBps >= DROP_TIER1_BPS) {
      return SELL_TAX_TIER1_BPS;
    }

    return TRADE_TAX_BPS;
  }

  /// @dev Deducts trade tax at `taxBps` and splits 1/3 to burn, 2/3 retained by this contract.
  function _takeAndDistributeTax(
    address from,
    uint256 value,
    uint256 taxBps
  ) private returns (uint256) {
    uint256 taxAmount = (value * taxBps) / BPS_DENOMINATOR;
    if (taxAmount == 0) {
      return value;
    }

    uint256 burnAmount = taxAmount / 3;
    uint256 retainedAmount = taxAmount - burnAmount;

    _processingTax = true;

    if (burnAmount > 0) {
      _transferToBurn(from, burnAmount);
    }
    if (retainedAmount > 0) {
      super._update(from, address(this), retainedAmount);
      retainedTax += retainedAmount;
    }

    _processingTax = false;

    emit TradeTaxDistributed(from, taxAmount, burnAmount, retainedAmount);
    return value - taxAmount;
  }

  /// @dev Move tokens to the black-hole address without applying trade tax / LP side effects.
  function _transferToBurn(address from, uint256 amount) private {
    _processingBurn = true;
    super._update(from, BURN_ADDRESS, amount);
    _processingBurn = false;
  }

  function _uniswapRouterForChain(uint256 chainId) private pure returns (address) {
    if (chainId == ARB_MAINNET_CHAIN_ID) return ARB_MAINNET_ROUTER;
    if (chainId == ARB_SEPOLIA_CHAIN_ID) return ARB_SEPOLIA_ROUTER;
    if (chainId == 31337 || chainId == 1337) return ARB_SEPOLIA_ROUTER;

    revert UnsupportedChain(chainId);
  }
