import json
import unittest
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from calendar_api import TIME_ZONE, event_body, find_study_slot
from model import build_model
from planner import SCENARIOS_FILE, plan_scenario


class PlannerTests(unittest.TestCase):
    def test_probability_tables_are_valid(self):
        model = build_model()
        self.assertEqual(len(model.nodes()), 8)
        self.assertTrue(model.check_model())
        for cpd in model.get_cpds():
            for total in cpd.get_values().sum(axis=0):
                self.assertAlmostEqual(float(total), 1.0)

    def test_scenarios_choose_expected_actions(self):
        data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
        as_of = date.fromisoformat(data["as_of"])
        for scenario in data["scenarios"]:
            with self.subTest(scenario=scenario["name"]):
                _, _, selected = plan_scenario(scenario, as_of)
                self.assertEqual(selected, scenario["expected_action"])

    def test_study_slot_moves_after_busy_event(self):
        day = date(2026, 12, 13)
        zone = ZoneInfo(TIME_ZONE)
        busy = [(
            datetime.combine(day, time(13), tzinfo=zone),
            datetime.combine(day, time(14), tzinfo=zone),
        )]
        self.assertEqual(
            find_study_slot(day, 1, busy),
            datetime.combine(day, time(14), tzinfo=zone),
        )

    def test_five_hours_do_not_fit_but_one_hour_does(self):
        day = date(2026, 12, 13)
        zone = ZoneInfo(TIME_ZONE)
        busy = [(
            datetime.combine(day, time(16), tzinfo=zone),
            datetime.combine(day, time(19), tzinfo=zone),
        )]
        self.assertIsNone(find_study_slot(day, 5, busy))
        self.assertEqual(
            find_study_slot(day, 1, busy),
            datetime.combine(day, time(13), tzinfo=zone),
        )

    def test_rest_event_covers_exactly_one_calendar_day(self):
        scenario = {
            "name": "Advanced student",
            "exam_date": "2026-12-17",
            "concepts": {"Bayesian inference": "hard_mastered"},
        }
        event = event_body(scenario, "rest", date(2026, 12, 14))
        self.assertEqual(event["start"], {"date": "2026-12-14"})
        self.assertEqual(event["end"], {"date": "2026-12-15"})