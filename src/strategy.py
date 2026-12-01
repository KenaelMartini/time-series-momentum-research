import numpy as np
import pandas as pd

from src.signals import calculate_momentum, generate_signals



def build_tsmom_positions(monthly_prices, lookback=12):
    momentum = calculate_momentum(monthly_prices, lookback=lookback)
    signals = generate_signals(momentum)
    positions = signals.shift(1)

    return signals, positions



def calculate_portfolio_weights(positions):
    n_tickers = len(positions.columns)
    portfolio_weights = positions / n_tickers

    return portfolio_weights



def calculate_portfolio_exposure(portfolio_weights):
    gross_exposure = portfolio_weights.abs().sum(axis=1, min_count=1)
    net_exposure = portfolio_weights.sum(axis=1, min_count=1)

    return gross_exposure, net_exposure



def calculate_gross_portfolio_returns(monthly_prices, portfolio_weights):
    n_assets = len(portfolio_weights.columns)
    asset_returns = monthly_prices.pct_change()
    weighted_returns = asset_returns * portfolio_weights
    gross_portfolio_returns = weighted_returns.sum(axis=1, min_count=n_assets)

    return asset_returns, weighted_returns, gross_portfolio_returns



def build_benchmark_weights(portfolio_weights):
    """
    Construct equal-weighted benchmark portfolio weights.
    """

    benchmark_weights = pd.DataFrame(1 / len(portfolio_weights.columns), index=portfolio_weights.index, columns=portfolio_weights.columns)

    return benchmark_weights



def calculate_signal_turnover(portfolio_weights):
    """
    Calculate signal-driven turnover from changes in target portfolio weights.
    """

    signal_turnover = (portfolio_weights.diff()).abs().sum(axis=1, min_count=len(portfolio_weights.columns))

    return signal_turnover



def calculate_drifted_weights(portfolio_weights, asset_returns, gross_portfolio_returns):
    """
    Calculate end-of-period portfolio weights before rebalancing.
    """
    
    drifted_weights = (portfolio_weights * (1 + asset_returns)).div(
    1 + gross_portfolio_returns, axis=0
    )

    return drifted_weights




def calculate_portfolio_turnover(portfolio_weights, drifted_weights):
    """
    Calculate drift-adjusted portfolio turnover required
    to rebalance to target portfolio weights.
    """

    actual_portfolio_turnover = (portfolio_weights - drifted_weights.shift(1)).abs().sum(axis=1, min_count=len(portfolio_weights.columns))

    return actual_portfolio_turnover



def calculate_transaction_costs(actual_portfolio_turnover, cost_rate):
    """
    Calculate transaction costs using a proportional cost model.
    """

    transaction_costs = cost_rate * actual_portfolio_turnover

    return transaction_costs



def calculate_net_portfolio_returns(gross_portfolio_returns, transaction_costs):
    """
    Calculate net portfolio returns after transaction costs.
    """

    net_returns = gross_portfolio_returns - transaction_costs

    return net_returns



def run_tsmom_backtest(monthly_prices, lookback=12, cost_rate=0.001):
    """
    Run a complete Time-Series Momentum backtest and compare
    its performance with an equal-weighted long-only benchmark.

    Parameters
    ----------
    monthly_prices : pd.DataFrame
        Monthly adjusted prices for all assets in the universe.
    lookback : int, default 12
        Momentum lookback period expressed in months.
    cost_rate : float, default 0.001
        Proportional transaction cost rate expressed as a decimal.
        The default corresponds to 10 basis points.

    Returns
    -------
    dict
        Nested dictionary containing strategy and benchmark results,
        including portfolio weights, gross returns, drifted weights,
        turnover, transaction costs, and net returns.
        Strategy results also include signals, positions,
        and portfolio exposure.

    Notes
    -----
    - Uses monthly rebalancing and equal-notional allocation.
    - Shifts trading signals by one period to avoid look-ahead bias.
    - Accounts for weight drift when calculating portfolio turnover.
    - Defines turnover as the sum of absolute weight changes.
    - Applies a linear proportional transaction cost model.
    - Does not explicitly model slippage, financing or borrowing costs.
    - Leaves sample splitting and performance metrics to the
      research and analysis stages.
    """

    signals, positions = build_tsmom_positions(monthly_prices, lookback=lookback)

    portfolio_weights = calculate_portfolio_weights(positions)

    gross_exposure, net_exposure = calculate_portfolio_exposure(portfolio_weights)
    
    asset_returns, weighted_returns, gross_portfolio_returns = calculate_gross_portfolio_returns(monthly_prices, portfolio_weights)
    
    benchmark_weights = build_benchmark_weights(portfolio_weights)

    signal_turnover = calculate_signal_turnover(portfolio_weights)
    
    drifted_weights = calculate_drifted_weights(portfolio_weights, asset_returns, gross_portfolio_returns)
    
    actual_turnover = calculate_portfolio_turnover(portfolio_weights, drifted_weights)
    
    transaction_costs = calculate_transaction_costs(actual_turnover, cost_rate)
    
    net_returns = calculate_net_portfolio_returns(gross_portfolio_returns, transaction_costs)



    _, benchmark_weighted_returns, gross_benchmark_returns = calculate_gross_portfolio_returns(monthly_prices, benchmark_weights)

    benchmark_drifted_weights = calculate_drifted_weights(benchmark_weights, asset_returns, gross_benchmark_returns)

    benchmark_actual_turnover = calculate_portfolio_turnover(benchmark_weights, benchmark_drifted_weights)

    benchmark_transaction_costs = calculate_transaction_costs(benchmark_actual_turnover, cost_rate)

    net_benchmark_returns = calculate_net_portfolio_returns(gross_benchmark_returns, benchmark_transaction_costs)

    return {
        "asset_returns" : asset_returns,

        "strategy" : {
            "signals" : signals,
            "positions" : positions,
            "portfolio_weights" : portfolio_weights,
            "weighted_returns" : weighted_returns,
            "gross_exposure" : gross_exposure,
            "net_exposure" : net_exposure,
            "gross_returns" : gross_portfolio_returns,
            "signal_turnover" : signal_turnover,
            "drifted_weights" : drifted_weights,
            "actual_turnover" : actual_turnover,
            "transaction_costs" : transaction_costs,
            "net_returns" : net_returns
        },

        "benchmark" : {
            "portfolio_weights" : benchmark_weights,
            "weighted_returns" : benchmark_weighted_returns,
            "gross_returns" : gross_benchmark_returns,
            "drifted_weights" : benchmark_drifted_weights,
            "actual_turnover" : benchmark_actual_turnover,
            "transaction_costs" : benchmark_transaction_costs,
            "net_returns" : net_benchmark_returns
        }
    }

def calculate_dynamic_weights(target_weights, asset_returns, rebalancing_mask):
    """
    Construct dynamic portfolio weights under a specified
    rebalancing schedule, allowing weights to drift naturally
    between scheduled rebalancing dates.
    """

    dynamic_weights = pd.DataFrame(index=target_weights.index, columns=target_weights.columns, dtype=float)
    valid_weights = target_weights.notna().all(axis=1)

    if not valid_weights.any():
        raise ValueError("No valid target weights available")

    first_valid_date = valid_weights.idxmax()
    dynamic_weights.loc[first_valid_date] = target_weights.loc[first_valid_date]
    valid_dates = target_weights.loc[first_valid_date:].index

    for i in range(1, len(valid_dates)):
        current_date = valid_dates[i]
        previous_date = valid_dates[i - 1]

        if rebalancing_mask.loc[current_date]:
            dynamic_weights.loc[current_date] = target_weights.loc[current_date]

        else:
            previous_weights = dynamic_weights.loc[previous_date]
            previous_asset_returns = asset_returns.loc[previous_date]
            previous_portfolio_return = (previous_weights * previous_asset_returns).sum()

            drifted_weights = (previous_weights * (1 + previous_asset_returns)) / (1 + previous_portfolio_return)
            dynamic_weights.loc[current_date] = drifted_weights

    return dynamic_weights
