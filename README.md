# Portfolio Risk Analytics

An end-to-end Python and Streamlit project for exploring ETF portfolio performance, diversification and risk. The project demonstrates market-data extraction, quality auditing, exploratory analysis, financial risk measurement, portfolio simulation and interactive dashboard development.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-Analytics-150458?logo=pandas&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-Interactive%20charts-3F4F75?logo=plotly&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-Notebooks-F37626?logo=jupyter&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

[Open the live Streamlit demo](https://agusij-portfolio-risk-analytics-demo.streamlit.app/) · [Analytical methodology](docs/methodology.md)

**Public demonstration dataset:** independently generated fictional ETF observations, 2015–2025. All charts, filters and calculations work offline using reproducible synthetic market series. The ticker labels indicate illustrative exposures, and the event windows do not reproduce the actual historical outcomes.

## Dashboard preview

![Portfolio Overview with fictional historical series](docs/screenshots/portfolio-overview.png)

The synthetic sample illustrates how a 60/30/10 allocation and the simulated SPY benchmark can behave differently under the same rebalancing and trading-cost settings. In the illustrative COVID-date window, the 60/30/10 allocation returned −14.1% versus −22.2% for the simulated benchmark. These are generated examples for demonstrating the workflow and do not describe the actual 2020 market.

<details>
<summary><strong>Risk Analysis</strong> | Drawdowns and correlation</summary>

![Risk Analysis using fictional prices and returns](docs/screenshots/risk-analysis.png)

</details>

<details>
<summary><strong>Allocation Lab</strong> | Rebalancing and weight drift</summary>

![Allocation Lab using fictional prices and returns](docs/screenshots/allocation-lab.png)

</details>

<details>
<summary><strong>Stress Scenarios</strong> | Illustrative event-window comparisons</summary>

![Stress Scenarios using fictional prices and returns](docs/screenshots/stress-scenarios.png)

</details>

## Dashboard features

| Page | Analysis |
| --- | --- |
| Portfolio Overview | Cumulative and annualized returns, portfolio value, benchmark comparison and target weights |
| Risk Analysis | Volatility, Sharpe and Sortino ratios, drawdowns, correlations, historical VaR and Expected Shortfall |
| Allocation Lab | Weight drift, five rebalancing schedules, turnover and transaction-cost sensitivity |
| Stress Scenarios | Fixed event-window comparison, return and drawdown paths, asset behavior and diversification |
| Documentation & Methodology | Data quality, assumptions, calculations, dashboard guide and limitations |

The shared filters support five portfolio allocations, custom date ranges, rebalancing schedules and trading costs. An in-app toggle switches between light and dark themes.

## Data pipeline architecture

```mermaid
flowchart TD
    A[Generated demo or authorized local ETF observations] --> B[Python extraction or local source snapshot]
    B --> C[Raw Parquet snapshots and source manifests]
    C --> D[Data quality audit and cleaning]
    D -->|Validated data| E[Processed Parquet snapshot and checksums]
    D -->|Validation failure| F[Keep previous validated snapshot]
    E --> G[Jupyter notebooks]
    E --> H[Freeze verified historical snapshot]
    H --> I[Fixed dashboard data bundle]
    I --> J[Reusable portfolio and risk calculations]
    J --> K[Streamlit dashboard]
```

The pipeline verifies complete common trading-session coverage, ticker-date uniqueness, price validity and corporate actions. It retains review flags, preserves source observations and publishes complete snapshots only after round-trip validation.

## Notebook workflow

| Notebook | Focus |
| --- | --- |
| [01. Data extraction](notebooks/01_data_extraction.ipynb) | Source inspection and raw snapshot creation |
| [02. Data quality](notebooks/02_data_quality.ipynb) | Full audit, anomaly investigation and cleaning |
| [03. Exploratory analysis](notebooks/03_exploratory_analysis.ipynb) | Returns, volatility, correlation and stress periods |
| [04. Risk analysis](notebooks/04_risk_analysis.ipynb) | Risk definitions, calculations and validation |
| [05. Portfolio simulation](notebooks/05_portfolio_simulation.ipynb) | Allocation, rebalancing, turnover and costs |

The original private research used seven ETFs (SPY, QQQ, IWM, EFA, EEM, TLT and GLD). The source code and analytical methodology are preserved here. The private market data and original saved outputs are excluded. All five notebooks have been executed with the independent synthetic demo series, including 22 static charts. Notebooks 01–02 generate, audit and persist the synthetic data by default; notebooks 03–05 analyze the resulting verified local snapshot. Run the notebooks in order to reproduce the outputs.

## Local setup

Open this folder in VS Code, install the Python and Jupyter extensions, then run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run dashboard/app.py
```

The dashboard automatically generates the demo data when no authorized local snapshot exists. Select the project’s `.venv` for the Jupyter kernel. Static chart exports require Chrome or Chromium and Kaleido. Run `python -m pytest -q` for the pipeline and offline demo tests. The original Yahoo Finance extraction and refresh integration remains available for authorized personal research.

## Project structure

| Directory | Purpose |
| --- | --- |
| `data/raw/` | Local source observations (ignored by Git) |
| `data/processed/` | Local validated analytical datasets (ignored by Git) |
| `notebooks/` | Extraction, quality checks, exploration, risk and simulation |
| `src/` | Extraction, validation and financial analytics |
| `dashboard/` | Streamlit application and views |
| `tests/` | Regression tests |
| `docs/` | Analytical methodology and synthetic demo screenshots |

## License and data rights

This independent project is designed for educational research and professional portfolio demonstration. The financial analysis is informational and does not constitute investment advice.

The original software and associated original documentation are released under the [MIT License](LICENSE). Third-party data and materials are outside the scope of the software license. The code includes a Yahoo Finance integration through the open-source `yfinance` library for authorized personal research. The project is neither affiliated with nor endorsed by Yahoo Finance. See the [yfinance documentation](https://ranaroussi.github.io/yfinance/index.html) and [Yahoo Finance data provider terms](https://help.yahoo.com/kb/SLN2310.html) before retrieving or distributing third-party data.
