# Documentation & Methodology

Portfolio Risk Analytics is a personal educational research and non-commercial portfolio project for comparing historical ETF returns, risk and diversification under illustrative investment strategies. All monetary values are in USD.

## Dashboard guide

Begin with Portfolio Overview, then use Risk Analysis, Allocation Lab and Stress Scenarios to investigate the same allocation from different perspectives.

### Shared controls

| Filter | How to use it |
| --- | --- |
| Portfolio | Select one of five preset allocations. SPY is the equity benchmark throughout. |
| Analysis period | Choose full history, 2022–latest, the latest data year's YTD or a custom date range. At least two return sessions are required. |
| Rebalancing | Choose buy & hold, daily, monthly, quarterly or annual rebalancing. |
| Trading cost | Choose 0 or 10 basis points (0.10%) per dollar bought or sold. |

Hover over the charts to see exact values, use the chart toolbar to zoom or reset the axes, and download available comparison tables as CSV. Use the Dark mode toggle at the top of the dashboard to switch between light and dark themes.

### Portfolio Overview

Compare the growth of a hypothetical $10,000 portfolio with SPY. Review ending value, cumulative and annualized returns, maximum drawdown and starting allocation. The comparison table evaluates every preset over the same period and trading assumptions. Annualized returns over short periods can be unusually large because they extrapolate the observed compounded growth.

### Risk Analysis

Compare volatility, Sharpe ratio, historical Value at Risk (VaR) and Expected Shortfall (ES). Select 95% or 99% confidence to adjust the historical loss tail. Inspect the daily return correlation of any ETF pair, choose a trailing window of 21, 63 or 126 sessions for rolling volatility, and compare drawdown histories against SPY. Larger loss estimates and deeper drawdowns indicate greater historical downside exposure. Small samples have limited tail information, especially at 99% confidence.

### Allocation Lab

Inspect how weights drift as individual asset prices change. Compare ending weights with target weights, trade days, cumulative turnover and estimated trading expenses. The rebalancing comparison applies all five schedules to the selected target allocation and date range. Transaction-cost sensitivity shows the reduction in ending wealth at 10 basis points versus zero costs, including the subsequent effect of compounding.

### Stress Scenarios

Select a fixed historical event and compare all five portfolios by net cumulative return and maximum drawdown. The return and drawdown paths compare the selected portfolio with SPY. ETF-level returns, pre-event and ending weights, and SPY correlations with TLT and GLD describe how diversification behaved. The analysis period control is disabled on this page because the event selector determines the dates. Portfolio, rebalancing and trading-cost controls still apply.

## Data and quality

The public demonstration uses independently generated, fictional daily price series from January 2015 to December 2025, aligned to the XNYS trading calendar. Seven ticker labels represent hypothetical asset exposures. The data generator uses a fixed random seed and illustrative factor exposures and shocks, with no calibration to actual historical market data. The banner identifies the synthetic mode, and event-window results illustrate the calculations only.

For authorized local personal research, the original integration supports daily U.S.-listed ETF observations via `yfinance`. The source includes open, high, low, close, adjusted close, volume and corporate actions such as dividends and splits. The latest common session appears at the top of the dashboard.

| ETF | Exposure |
| --- | --- |
| SPY | S&P 500 U.S. large-cap equities (benchmark) |
| QQQ | Nasdaq-100 equities |
| IWM | Russell 2000 U.S. small-cap equities |
| EFA | Developed-market equities outside the U.S. and Canada |
| EEM | Emerging-market equities |
| TLT | Long-term U.S. Treasury bonds |
| GLD | Gold exposure |

### Validation and cleaning

- Verify trading dates against the XNYS reference calendar and require shared session coverage across all seven instruments.
- Audit missing values, duplicate ticker-date keys, inconsistent OHLC prices, volume anomalies and corporate actions.
- Preserve source observations and quality flags. An absolute adjusted daily return of at least 10% or an unchanged closing price is flagged for review and retained.
- Calculate returns only from valid consecutive sessions with positive, finite prices. The initial observation and unavailable returns remain undefined. Dashboard simulations require a complete, verified common return panel.
- Reconcile adjusted-price returns and preserve raw and processed snapshot checksums. A failed refresh leaves the previous validated snapshot available.

The refresh command retrieves the full history to incorporate later source adjustments. Run `python -m src.refresh_data` from the project root to update the local snapshots. Provider updates may arrive after the scheduled market close. The dashboard reads a verified fixed or local snapshot when one is available. Without source observations it generates the reproducible synthetic demonstration automatically.

## Portfolio assumptions

Each preset is fully invested, long-only and starts with $10,000. The target weights sum to 100%. There are no additional contributions, withdrawals, leverage, short positions or separately modeled taxes. Adjusted prices account for source-recorded distributions and splits, and all returns are in USD.

| Portfolio | SPY | QQQ | IWM | EFA | EEM | TLT | GLD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPY benchmark | 100% | 0% | 0% | 0% | 0% | 0% | 0% |
| 60/40 equity/bond | 60% | 0% | 0% | 0% | 0% | 40% | 0% |
| 60/30/10 equity/bond/gold | 60% | 0% | 0% | 0% | 0% | 30% | 10% |
| Equal weight seven ETFs | 1/7 | 1/7 | 1/7 | 1/7 | 1/7 | 1/7 | 1/7 |
| Global multi-asset | 25% | 10% | 10% | 15% | 10% | 20% | 10% |

### Rebalancing and trading costs

Target weights are established at the start of the simulation. Each scheduled rebalance uses the preceding session's ending weights and restores the target before the next day's return is applied. Monthly, quarterly and annual schedules rebalance on the first trading session of each new period. Buy & hold allows weights to drift without subsequent rebalancing.

One-way turnover is half the sum of absolute changes in weights. For a hypothetical 10-basis-point cost, the model charges 0.10% on the estimated dollar value of both purchases and sales. The initial funding has zero modeled cost. Costs reduce wealth before the day's asset returns are applied.

The first three analytical pages start a new hypothetical simulation at the close preceding the selected date range. Stress Scenarios carries forward weights and rebalancing history from the full dataset, so pre-event exposures may differ from target weights. All comparisons use the same strategy assumptions and dates.

## Metric definitions

Let $r_t$ be the daily net portfolio return, $N$ the number of return sessions and $W_t$ the portfolio wealth after session $t$. Daily ETF returns are computed as the ratio of consecutive adjusted closing prices minus one. Portfolio gross returns are weighted by the assets held before that day's return, with trading costs deducted multiplicatively.

| Metric | Calculation and interpretation |
| --- | --- |
| Portfolio value | $W_t=W_{t-1}(1+r_t)$, starting from $10,000. |
| Cumulative return | $\prod_{t=1}^{N}(1+r_t)-1$. Net compounded growth over the period. |
| Annualized return | $(1+R)^{252/N}-1$, where $R$ is cumulative return. Geometric 252-session annualization. |
| Annualized volatility | $s(r)\sqrt{252}$ using the sample standard deviation of daily returns. Measures historical variability. |
| Sharpe ratio | $252\bar r/[s(r)\sqrt{252}]$ with a 0% annual risk-free reference. Higher values indicate greater historical mean return per unit of volatility. |
| Sortino ratio | $252\bar r/\sqrt{252\,\mathrm{mean}(\min(r_t,0)^2)}$ with a 0% target. Measures mean return relative to downside deviation. |
| Drawdown | $W_t/\max_{0\leq j\leq t} W_j-1$. Maximum drawdown is the most negative observed value, including initial wealth in the peak. |
| Historical VaR | The inverse empirical quantile of daily losses $-r_t$ at 95% or 99% confidence. A 2% VaR at 95% describes the historical loss threshold for the worst approximately 5% of sessions. |
| Expected Shortfall | Mean loss across the worst $N(1-c)$ observations, with fractional weight on the last observation when needed, where $c$ is confidence. |
| Correlation | Pearson correlation of paired daily ETF returns, from −1 to +1. A lower value indicates less synchronous historical moves. |
| Cumulative turnover | Sum of one-way turnover over the selected period, which can exceed 100% as assets are traded repeatedly. |
| Weight drift | Ending weight minus target weight, expressed in percentage points. |
| Relative return | Selected portfolio cumulative return minus SPY cumulative return, expressed in percentage points. |

Risk metrics use observed daily returns. The annualization convention assumes 252 trading sessions. Ratios with zero denominators are undefined and displayed as N/A when available. Rolling volatility uses the selected number of trailing sessions and requires a complete window.

## Historical scenarios and limitations

| Historical window | Inclusive return dates |
| --- | --- |
| COVID selloff | 20 Feb – 23 Mar 2020 |
| 2022 calendar year | 3 Jan – 30 Dec 2022 |
| April 2025 tariff shock and rebound | 3 Apr – 9 Apr 2025 |

Event performance starts from the previous trading session's closing wealth. Event drawdowns use the peak reached within the event, including that starting wealth. The within-event Pearson correlations require at least 20 trading sessions, so the five-session April 2025 scenario does not display correlations.

Historical diversification can change across markets and time periods. The ETF universe and target allocations were selected retrospectively. Asset returns and transaction costs are simplified illustrations, with no modeled bid-ask spreads, execution slippage, individual taxes or currency conversion. Historical VaR and Expected Shortfall depend on the chosen sample and confidence level. They are estimates of past loss behavior and provide no guarantee about future losses.

### Educational and non-commercial use

This independent project demonstrates data engineering, financial analytics and dashboard development skills for educational research and non-commercial professional portfolio purposes. Financial data is obtained from Yahoo Finance via the open-source `yfinance` library. Rights to the third-party market data remain with their respective rights holders. The project is neither affiliated with nor endorsed by Yahoo Finance. The original software and associated original documentation are licensed under MIT. Third-party market data, data-bearing outputs and other third-party materials are outside the scope of that license.

The original private research used historical market data for personal research. This publication candidate contains original code and methodology. Public display and redistribution of third-party data remain subject to the applicable data provider terms. See the [yfinance documentation](https://ranaroussi.github.io/yfinance/index.html) and [Yahoo Finance data provider terms](https://help.yahoo.com/kb/SLN2310.html). The analysis is informational and does not constitute investment advice.

### Reproducible research

The Jupyter notebooks document the analytical workflow from extraction through simulation. Run them in order using the project's Python environment.

| Notebook | Purpose |
| --- | --- |
| 01. Data extraction | Source inspection and raw snapshot creation |
| 02. Data quality | Full audit and documented cleaning rules |
| 03. Exploratory analysis | Asset returns, volatility, correlation and stress periods |
| 04. Risk analysis | Calculation and validation of risk measures |
| 05. Portfolio simulation | Allocation, rebalancing and cost comparisons |

The project implements reusable calculations in `src/` and the interactive views in `dashboard/`.
