# Retail Sales ETL and Analytics Dashboard

A modular Streamlit dashboard that loads the included retail-sales dataset and
additional CSV uploads into PostgreSQL, validates and transforms the data, and
queries filtered business metrics directly from the database.

## Features

- CSV extraction, cleanup, validation, duplicate-order prevention, and revenue calculations
- PostgreSQL database/table creation and parameterized SQL analytics
- Interactive date, category, city, payment-mode, and sales-channel filters
- KPI cards and six Plotly charts
- Detailed filtered sales table and CSV download
- Confirmed option to clear all sales rows from the selected database
- Included sample data is automatically loaded when the orders table is empty

## Project layout

```text
main.py       Streamlit application
etl.py        CSV extraction and transformation
database.py   PostgreSQL connection, schema, and inserts
analytics.py  Parameterized database analytics queries
charts.py     Plotly chart builders
Data/         Included sample CSV
```

## Requirements

- Python 3.13+
- PostgreSQL 12+
- PostgreSQL credentials with permission to connect to the configured database.
  If the database does not exist, the application also needs permission to
  create it while connected to the `postgres` maintenance database.

## Setup and run (Windows PowerShell)

From the project directory:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

$env:PGHOST = "localhost"
$env:PGPORT = "5432"
$env:PGDATABASE = "sales"
$env:PGUSER = "postgres"
$env:PGPASSWORD = "your-postgres-password"

python -m streamlit run main.py
```

Copy `.env.example` as a reference for the required environment variables.
Environment variables are read by Python directly; the application does not
load `.env` files. Alternatively, enter connection details in the dashboard's
PostgreSQL connection section. Passwords are never stored in source code.

On the first run, the app creates the configured database (if needed), creates
the `retail_sales_orders` table, and imports `Data/retail_sales_sample.csv` if
the table has no orders. Uploads are cleaned before being inserted. Existing
orders with the same `Order_ID` are skipped.
Use **Clear all sales data** in the sidebar to delete every sales row in the
selected database. The action requires confirmation and disables automatic
sample-data loading for that database, so cleared data is not silently restored.

## ETL rules

Required source columns are `Order_ID`, `Order_Date`, `Product_Name`,
`Category`, `Quantity`, and `Unit_Price_INR`. Missing optional text values are
shown as `Unknown`; missing discounts are treated as zero. Rows with missing or
invalid order identifiers/dates, non-positive quantities, negative prices, or
discount rates outside 0-1 are discarded. Duplicate order IDs keep their first
valid row.

- Gross revenue = quantity × unit price
- Discount amount = gross revenue × discount rate
- Net revenue = gross revenue − discount amount

## Tests

```powershell
python -m unittest discover -s tests -v
```

For a complete local run, start PostgreSQL, configure credentials, launch
Streamlit, and confirm the sample orders and filtered dashboard data appear.
