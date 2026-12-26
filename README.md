# Business Decision Copilot

Business Decision Copilot is a local web application for reviewing sales performance and comparing pricing, volume, and cost decisions. It opens with DataCo sales and includes a smaller synthetic dataset for quick demos.

## Run locally

Requires Python 3.10 or later. The app uses only Python's standard library and browser APIs. From the project directory, run:

```sh
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Set the `PORT` environment variable to select a different local port.

## Deploy on Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/akamath2005/Business-Decision-Copilot) opens the repository's Blueprint. Sign in to Render and approve the free web service. Render builds the app and displays its public URL on the service dashboard.

The dashboard, CSV uploads, and scenarios work without an API key. The optional AI briefing is disabled by default on the public deployment.

## Demo walkthrough

1. Open the dashboard and review baseline revenue, cost, gross profit, and margin. Expand **View monthly figures** to see the data behind the chart.
2. Select a product or region and observe how the metrics and scenario results change.
3. In **Scenario planner**, enter percentage changes for price, volume, and unit cost. Select **Compare scenarios** to see projected revenue, cost, gross profit, margin, and profit change for both scenarios.
4. Review the decision brief and product ranking. Use **Use sample data** for a smaller walkthrough, or **Upload CSV** to explore your own data.

## Included datasets

- **DataCo sales (USD, default).** The 180,519 source order lines are grouped into 1,330 rows by order month, product category, and market. All order statuses are included, including pending, canceled, and suspected fraud. The totals represent recorded order activity and may differ from realized sales. Revenue uses the post-discount order item total. Cost is implied by subtracting reported order-line profit from that total. Each date is the first day of its group’s month.
- **Synthetic sample (INR).** The smaller dataset has 108 rows across three products, three regions, and twelve months.

DataCo source: Fabian Constante, Fernando Silva, and António Pereira (2019), [DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS, Version 5](https://doi.org/10.17632/8gx2fvg2k6.5), Mendeley Data, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The app-ready CSV keeps only grouped dates, categories, markets, and sales measures.

## Input CSV

```csv
date,product,region,units,revenue,cost
2026-01-15,Desk accessories,North,74,85100.00,51060.00
```

Dates use YYYY-MM-DD. Each row contains total revenue and total cost for its units. Use non-negative whole units and non-negative amounts with up to two decimal places. Uploads are limited to 1 MB and 20,000 data rows. The currency selector changes the display format. Enter all amounts in a single currency.

## Calculation model

- Gross profit = revenue − cost. Gross margin = gross profit ÷ revenue × 100. Margin is blank when revenue is zero.
- Projected revenue = baseline revenue × (1 + price change) × (1 + volume change).
- Projected cost = baseline cost × (1 + unit cost change) × (1 + volume change).
- Profit change = projected gross profit − baseline gross profit.

Changes are expressed as percentages in the interface. The model treats recorded costs as variable with volume and applies each change uniformly across the selected rows. Results are sensitivity estimates based on user assumptions.

## Optional AI briefing

Set `OPENAI_API_KEY` and `OPENAI_MODEL` as server environment variables and restart the app. Set the model to one accessible to your API account. Select **Generate AI briefing** to send the selected date range, currency, aggregate metrics, scenario results, and up to twelve monthly totals to OpenAI's Responses API. The AI briefing is optional. All calculations and the built-in decision brief work without API access.

## Project layout

| Path | Purpose |
| --- | --- |
| `app.py` | Local HTTP server, analysis endpoints, optional AI integration |
| `analytics.py` | CSV validation, filtering, aggregation, and scenario calculations |
| `web/` | Dashboard interface, interactive chart, and scenario controls |
| `dataco-business-decision-copilot.csv` | Monthly DataCo sales for the default dashboard |
| `data/sample-sales.csv` | Synthetic dataset for the demo |

The development server binds to the local machine. The Render service runs the same app through Gunicorn. Uploaded data is held in the browser session and processed by the server on each request. It is discarded when the page reloads.
