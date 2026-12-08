import unittest

from app.services.chart_data import build_chart_data


class ChartDataTests(unittest.TestCase):
    def test_builds_category_and_metric_data_sorted_by_value(self) -> None:
        chart_data = build_chart_data(
            {
                "columns": ["therapeutic_area", "drug_count"],
                "rows": [
                    {"therapeutic_area": "Diabetes", "drug_count": 13},
                    {"therapeutic_area": "Neurology", "drug_count": 27},
                    {"therapeutic_area": "Cardiology", "drug_count": 25},
                ],
            }
        )

        self.assertEqual(
            chart_data,
            {
                "category_column": "therapeutic_area",
                "value_column": "drug_count",
                "labels": ["Neurology", "Cardiology", "Diabetes"],
                "values": [27, 25, 13],
                "total_categories": 3,
                "truncated": False,
            },
        )

    def test_limits_large_result_to_top_twelve_categories(self) -> None:
        rows = [
            {"category": f"Area {index}", "drug_count": index}
            for index in range(1, 15)
        ]

        chart_data = build_chart_data(
            {"columns": ["category", "drug_count"], "rows": rows}
        )

        self.assertIsNotNone(chart_data)
        self.assertEqual(len(chart_data["labels"]), 12)
        self.assertEqual(chart_data["labels"][0], "Area 14")
        self.assertEqual(chart_data["total_categories"], 14)
        self.assertTrue(chart_data["truncated"])

    def test_omits_chart_for_non_numeric_or_negative_results(self) -> None:
        no_metric = build_chart_data(
            {
                "columns": ["therapeutic_area"],
                "rows": [
                    {"therapeutic_area": "Neurology"},
                    {"therapeutic_area": "Cardiology"},
                ],
            }
        )
        negative_metric = build_chart_data(
            {
                "columns": ["category", "balance"],
                "rows": [
                    {"category": "A", "balance": -2},
                    {"category": "B", "balance": 4},
                ],
            }
        )

        self.assertIsNone(no_metric)
        self.assertIsNone(negative_metric)


if __name__ == "__main__":
    unittest.main()
