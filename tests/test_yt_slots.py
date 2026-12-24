"""yt_slots.py: the publishing rule on made-up queues."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import yt_slots as S

RULE = S.Slots("Europe/Warsaw", 17, 12, 3)
NOW = dt.datetime(2026, 12, 24, 6, 0, tzinfo=dt.timezone.utc)
QUEUE = ["2026-12-24T16:00:00Z", "2026-12-29T10:00:00Z", "2026-12-29T16:00:00Z", "2027-01-13T16:00:00Z"]


class Rule(unittest.TestCase):
    def test_a_new_film_goes_the_day_after_the_last_one(self):
        self.assertEqual(S.next_free(QUEUE, NOW, RULE).isoformat(), "2027-01-14T17:00:00+01:00")
        self.assertEqual(S.refusal("2027-01-14T16:00:00Z", QUEUE, NOW, RULE), "")

    def test_a_taken_day_or_a_day_inside_the_queue_is_refused_with_the_right_time(self):
        for at, why in (("2026-12-24T12:00:00Z", "already has 1"), ("2026-12-29T18:00:00Z", "already has 2"), ("2026-12-26T12:00:00Z", "before the end")):
            text = S.refusal(at, QUEUE, NOW, RULE)
            self.assertIn(why, text)
            self.assertIn("2027-01-14T16:00:00Z", text)

    def test_the_day_is_counted_in_the_zone_of_the_channel_not_in_utc(self):
        self.assertIn("already has 1", S.refusal("2027-01-13T22:30:00Z", QUEUE, NOW, RULE))  # 23:30 on the 13th in Warsaw
        self.assertEqual(S.refusal("2027-01-13T23:30:00Z", QUEUE, NOW, RULE), "")            # 00:30 on the 14th

    def test_an_empty_queue_means_today_or_tomorrow_when_the_hour_is_close(self):
        self.assertEqual(S.next_free([], NOW, RULE).date(), dt.date(2026, 12, 24))
        self.assertEqual(S.next_free([], NOW.replace(hour=15, minute=30), RULE).date(), dt.date(2026, 12, 25))

    def test_late_today_is_accepted_when_today_is_free_and_nothing_waits(self):
        late = NOW.replace(hour=15, minute=30)
        self.assertEqual(S.refusal("2026-12-24T19:00:00Z", [], late, RULE), "")
        for taken in (["2026-12-24T16:00:00Z"], ["2026-12-26T16:00:00Z"]):
            self.assertNotEqual(S.refusal("2026-12-24T19:00:00Z", taken, late, RULE), "")

    def test_news_take_the_nearest_noon_beside_the_film_of_the_day(self):
        self.assertEqual(S.next_news(QUEUE, NOW, RULE).isoformat(), "2026-12-24T12:00:00+01:00")
        self.assertEqual(S.refusal("2026-12-24T11:00:00Z", QUEUE, NOW, RULE, news=True), "")
        self.assertEqual(S.next_news([*QUEUE, "2026-12-24T11:00:00Z"], NOW, RULE).date(), dt.date(2026, 12, 25))  # one a day
        self.assertEqual(S.next_news(QUEUE, dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc), RULE).date(), dt.date(2026, 12, 30))  # a film at 11:00 on the 29th

    def test_news_never_push_the_queue_and_keep_their_hour(self):
        self.assertEqual(S.next_free([*QUEUE, "2027-01-20T11:00:00Z"], NOW, RULE).date(), dt.date(2027, 1, 14))
        self.assertIn("2026-12-24T11:00:00Z", S.refusal("2026-12-24T14:00:00Z", QUEUE, NOW, RULE, news=True))

    def test_a_film_that_is_not_news_cannot_take_the_hour_of_news(self):
        self.assertIn("hour of news", S.refusal("2027-01-14T11:00:00Z", QUEUE, NOW, RULE))  # it would leave the day open for a second film

    def test_the_gap_to_news_holds_for_the_film_too(self):
        queue = ["2027-01-13T16:00:00Z", "2027-01-14T11:00:00Z"]
        self.assertIn("from news", S.refusal("2027-01-14T11:30:00Z", queue, NOW, RULE))
        self.assertEqual(S.refusal("2027-01-14T16:00:00Z", queue, NOW, RULE), "")

    def test_a_wrong_rule_is_named_with_its_channel(self):
        good = RULE._asdict()
        for bad in ({"zone": "Europe/Warsaw", "hour": 17}, {**good, "zone": "Europe/Nowhere"}, {**good, "hour": 25}, {**good, "news_hour": 16}, {**good, "extra": 1}, {**good, "news_gap_h": 0}):
            with self.assertRaises(ValueError) as c: S.of({"id": "mine", "slots": bad})
            self.assertIn("mine", str(c.exception))
        self.assertEqual(S.of({"slots": good}), RULE)

    def test_the_hour_stays_when_the_clocks_change(self):
        self.assertEqual(S.next_free(["2027-03-27T16:00:00Z"], NOW, RULE).astimezone(dt.timezone.utc).hour, 15)

    def test_a_time_without_a_zone_is_an_error_and_a_profile_without_slots_has_no_rule(self):
        with self.assertRaises(ValueError): S.refusal("2027-01-14T16:00:00", QUEUE, NOW, RULE)
        self.assertIsNone(S.of({}))


if __name__ == "__main__":
    unittest.main()
