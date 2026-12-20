import unittest
from recency import age_observation, build_report


class RecencyTests(unittest.TestCase):
    def row(self, **values):
        return dict(video_id="a", duration_seconds="1200", query_category="Jazz",
                    market_hint="", publication_date="", metadata_raw="", **{}) | values

    def test_relative_day_and_week(self):
        for label, days in [("3 days ago", 3), ("1 week ago", 7), ("4 weeks ago 152", 28)]:
            self.assertEqual(age_observation(self.row(metadata_raw=label), "2026-12-10"),
                             ("relative_estimate", days))

    def test_exact_preferred_and_duplicates(self):
        records = [self.row(metadata_raw="3 days ago"), self.row(metadata_raw="3 days ago"),
                   self.row(publication_date="2026-12-01")]
        total = build_report(records, "2026-12-10")[0]
        self.assertEqual(total["eligible_unique_videos"], 1)
        self.assertEqual(total["exact_30d"], 1)
        self.assertEqual(total["relative_estimate_30d"], 0)

    def test_month_not_invented(self):
        self.assertEqual(age_observation(self.row(metadata_raw="1 month ago 737K"), "2026-12-10"),
                         ("relative_coarse", None))

    def test_boundaries_and_row_date(self):
        rows = [self.row(video_id="b", publication_date="2026-11-10"),
                self.row(video_id="c", publication_date="2026-12-10", collection_date="2026-12-11"),
                self.row(video_id="d", metadata_raw="4 weeks ago"),
                self.row(video_id="short", duration_seconds="1199", metadata_raw="1 day ago")]
        result = build_report(rows, "2026-12-10")[0]
        self.assertEqual(result["eligible_unique_videos"], 3)
        self.assertEqual(result["exact_30d"], 1)
        self.assertEqual(result["exact_90d"], 2)
        self.assertEqual(result["relative_estimate_30d"], 1)

    def test_future_date(self):
        self.assertEqual(age_observation(self.row(publication_date="2026-12-11"), "2026-12-10"), ("unknown", None))


if __name__ == "__main__":
    unittest.main()
