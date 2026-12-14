import json
import tempfile
import unittest
from datetime import date, datetime, time
from pathlib import Path
from unittest.mock import Mock
from zoneinfo import ZoneInfo

from calendar_api import (
    TIME_ZONE,
    busy_intervals,
    choose_feasible_action,
    event_body,
    save_event,
)
from model import evaluate_actions
from planner import SCENARIOS_FILE, plan_scenario, select_exam


DAY = date(2026, 12, 13)
PROJECT = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        scenarios = json.loads(SCENARIOS_FILE.read_text())["scenarios"]
        self.hard = next(s for s in scenarios if s["name"] == "Difficulty test - hard")

    def test_select_exam_prioritizes_deadline_and_ignores_past_exam(self):
        example = json.loads((PROJECT / "exams.example.json").read_text())
        first, second = example["exams"]
        expired = dict(first, id="old", exam_date="2026-12-12")
        example["exams"] = [second, expired, first]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "exams.json"
            path.write_text(json.dumps(example))
            self.assertEqual(select_exam(path, DAY)["id"], "cosc329-final")
            with self.assertRaisesRegex(ValueError, "No upcoming exams"):
                select_exam(path, date(2026, 12, 18))

    def test_duplicate_exam_id_is_rejected(self):
        example = json.loads((PROJECT / "exams.example.json").read_text())
        example["exams"].append(example["exams"][0])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "exams.json"
            path.write_text(json.dumps(example))
            with self.assertRaisesRegex(ValueError, "Duplicate exam id"):
                select_exam(path, DAY)

    def test_high_stress_switches_the_same_student_to_light(self):
        self.assertEqual(plan_scenario(self.hard, DAY)[2], "intensive")
        stressed = dict(self.hard, current_stress="high")
        self.assertEqual(plan_scenario(stressed, DAY)[2], "light")

    def test_deadline_boundary_and_expired_exam(self):
        states = ["easy_mastered"] * 3
        near = evaluate_actions(states, 2, "low")
        later = evaluate_actions(states, 3, "low")
        self.assertAlmostEqual(near[0]["p_pass"], .87)
        self.assertAlmostEqual(later[0]["p_pass"], .92)
        with self.assertRaisesRegex(ValueError, "already passed"):
            evaluate_actions(states, -1, "low")

    def test_calendar_constraint_falls_back_to_light_or_rest(self):
        _, results, preferred = plan_scenario(self.hard, DAY)
        self.assertEqual(preferred, "intensive")
        zone = ZoneInfo(TIME_ZONE)
        busy = [(datetime.combine(DAY, time(14), zone),
                 datetime.combine(DAY, time(21), zone))]
        action, start = choose_feasible_action(results, DAY, busy)
        self.assertEqual(action, "light")
        self.assertEqual(start.hour, 13)
        all_busy = [(datetime.combine(DAY, time.min, zone),
                     datetime.combine(date(2026, 12, 14), time.min, zone))]
        self.assertEqual(choose_feasible_action(results, DAY, all_busy), ("rest", None))

    def test_first_write_inserts_event(self):
        calendar = Mock()
        events = calendar.events.return_value
        events.list.return_value.execute.return_value = {"items": []}
        events.insert.return_value.execute.return_value = {"id": "created"}
        event = event_body(self.hard, "intensive", DAY)
        self.assertEqual(save_event(calendar, "demo", event)[0], "Created")
        events.insert.assert_called_once_with(calendarId="demo", body=event)
        events.update.assert_not_called()

    def test_replanning_updates_same_event_and_preserves_exam_identity(self):
        calendar = Mock()
        events = calendar.events.return_value
        events.list.return_value.execute.return_value = {"items": [{"id": "old"}]}
        exam = dict(self.hard, id="cosc329-final")
        original = event_body(exam, "intensive", DAY)
        event = event_body(dict(exam, name="Updated title"), "rest", DAY)
        self.assertEqual(original["extendedProperties"], event["extendedProperties"])
        self.assertEqual(save_event(calendar, "demo", event)[0], "Updated")
        events.update.assert_called_once_with(calendarId="demo", eventId="old", body=event)
        events.insert.assert_not_called()

    def test_busy_reader_keeps_all_day_class_and_ignores_own_plan(self):
        calendar = Mock()
        events = calendar.events.return_value
        own = event_body(self.hard, "light", DAY)
        key = own["extendedProperties"]["private"]["studyPlannerKey"]
        existing = {"start": {"date": "2026-12-13"}, "end": {"date": "2026-12-14"}}
        events.list.return_value.execute.return_value = {
            "items": [own, existing, dict(existing, transparency="transparent")]
        }
        events.list_next.return_value = None
        intervals = busy_intervals(calendar, "demo", DAY, key)
        self.assertEqual(len(intervals), 1)
        self.assertEqual(intervals[0][0].date(), DAY)
        self.assertEqual(intervals[0][1].date(), date(2026, 12, 14))


if __name__ == "__main__":
    unittest.main()
