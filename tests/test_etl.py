from pathlib import Path
import unittest

import pandas as pd

import etl


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = PROJECT_ROOT / "Data" / "retail_sales_sample.csv"


class TransformSalesTests(unittest.TestCase):
    def test_transforms_provided_dataset_and_calculates_revenue(self):
        sales = etl.transform_sales(etl.extract_csv(SAMPLE_CSV))

        self.assertEqual(len(sales), 30)
        first = sales.iloc[0]
        self.assertEqual(first["order_id"], "ORD1001")
        self.assertEqual(first["gross_revenue"], 1198)
        self.assertAlmostEqual(first["discount_amount"], 59.9)
        self.assertAlmostEqual(first["net_revenue"], 1138.1)

    def test_drops_invalid_rows_and_duplicate_order_ids(self):
        raw = pd.DataFrame(
            [
                ["A", "2026-01-01", "Pen", "Stationery", 2, 10, 0.1],
                ["A", "2026-01-02", "Duplicate", "Stationery", 1, 5, 0],
                ["B", "not-a-date", "Book", "Stationery", 1, 20, 0],
                ["C", "2026-01-03", "Book", "Stationery", 0, 20, 0],
                ["D", "2026-01-04", "Book", "Stationery", 1, 20, 1.5],
            ],
            columns=[
                "Order_ID",
                "Order_Date",
                "Product_Name",
                "Category",
                "Quantity",
                "Unit_Price_INR",
                "Discount_Rate",
            ],
        )

        sales = etl.transform_sales(raw)

        self.assertEqual(sales["order_id"].tolist(), ["A"])
        self.assertEqual(sales.iloc[0]["net_revenue"], 18)
        self.assertEqual(sales.iloc[0]["city"], "Unknown")

    def test_rejects_csv_without_required_columns(self):
        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            etl.transform_sales(pd.DataFrame({"Order_ID": ["A"]}))


if __name__ == "__main__":
    unittest.main()
