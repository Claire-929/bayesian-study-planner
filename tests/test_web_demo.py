import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError:
    AppTest = None


@unittest.skipIf(AppTest is None, "Install requirements-web.txt to test the page.")
class WebDemoTests(unittest.TestCase):
    def open_app(self):
        path = Path(__file__).resolve().parents[1] / "app.py"
        return AppTest.from_file(str(path), default_timeout=20).run()

    def test_stress_changes_recommendation_without_calendar_call(self):
        with patch("calendar_api.calendar_service") as calendar:
            app = self.open_app()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[2].value, "Intensive study (5 hours)")
            app.radio[0].set_value("high").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[2].value, "Light review (1 hour)")
            calendar.assert_not_called()

    def test_nearer_exam_has_priority(self):
        app = self.open_app()
        app.number_input[0].set_value(2).run()
        app.date_input(key="date_1").set_value(app.date_input(key="planning_date").value).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "Exam 2")
        self.assertEqual(app.metric[2].value, "Rest day")

    def test_calendar_checks_before_explicit_confirmation(self):
        with (patch("calendar_api.calendar_service") as calendar,
              patch("calendar_api.busy_intervals", return_value=[]) as availability,
              patch("calendar_api.save_event", return_value=("Created", {})) as save):
            app = self.open_app()
            app.date_input(key="planning_date").set_value(
                app.date_input(key="planning_date").value + timedelta(days=1)
            ).run()
            app.checkbox[0].set_value(True).run()
            app.text_input[-1].set_value("demo-calendar").run()
            app.button[0].click().run()
            self.assertFalse(app.exception)
            calendar.assert_called_once()
            save.assert_not_called()
            app.button[1].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(availability.call_count, 2)
            save.assert_called_once()
            self.assertEqual(app.success[0].value, "Created Google Calendar event.")


if __name__ == "__main__":
    unittest.main()
