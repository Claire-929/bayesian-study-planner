import argparse
import json
import os
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from planner import SCENARIOS_FILE, TIME_ZONE, plan_scenario, select_exam


PROJECT_DIR = Path(__file__).resolve().parent
CREDENTIALS_FILE = PROJECT_DIR / "credentials.json"
TOKEN_FILE = PROJECT_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]

TITLES = {
    "intensive": "Intensive study (5 hours)",
    "light": "Light review (1 hour)",
    "rest": "Rest day",
}
STUDY_HOURS = {"intensive": 5, "light": 1}


def calendar_service():
    credentials = None
    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")
    elif not credentials or not credentials.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(CREDENTIALS_FILE), SCOPES
        )
        credentials = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")

    return build("calendar", "v3", credentials=credentials)


def daily_plan_key(scenario, study_date):
    label = f"exam:{scenario['id']}" if "id" in scenario else scenario["name"]
    return f"{label}|{study_date.isoformat()}"


def event_body(scenario, action, study_date, start_time=None):
    plan_key = daily_plan_key(scenario, study_date)
    needs_review = [
        concept
        for concept, state in scenario["concepts"].items()
        if state in {"easy_unmastered", "hard_unmastered"}
    ]
    description = [
        f"Scenario: {scenario['name']}",
        f"Exam date: {scenario['exam_date']}",
    ]

    if action == "rest":
        description.append("No study session planned for this day.")
        start = {"date": study_date.isoformat()}
        end = {"date": (study_date + timedelta(days=1)).isoformat()}
    else:
        description.append(
            "Review topics: " + (", ".join(needs_review) or "General review")
        )
        if start_time is None:
            start_time = datetime.combine(
                study_date, time(13, 0), tzinfo=ZoneInfo(TIME_ZONE)
            )
        end_time = start_time + timedelta(hours=STUDY_HOURS[action])
        start = {"dateTime": start_time.isoformat(), "timeZone": TIME_ZONE}
        end = {"dateTime": end_time.isoformat(), "timeZone": TIME_ZONE}

    return {
        "summary": f"[Study Planner] {TITLES[action]}",
        "description": "\n".join(description),
        "start": start,
        "end": end,
        "transparency": "transparent" if action == "rest" else "opaque",
        "extendedProperties": {"private": {"studyPlannerKey": plan_key}},
    }


def busy_intervals(service, calendar_id, study_date, plan_key):
    zone = ZoneInfo(TIME_ZONE)
    day_start = datetime.combine(study_date, time.min, tzinfo=zone)
    next_day = datetime.combine(
        study_date + timedelta(days=1), time.min, tzinfo=zone
    )

    intervals = []
    events = service.events()
    request = events.list(
        calendarId=calendar_id,
        timeMin=day_start.isoformat(),
        timeMax=next_day.isoformat(),
        singleEvents=True,
    )

    while request is not None:
        page = request.execute()
        for item in page.get("items", []):
            if item.get("status") == "cancelled":
                continue
            if item.get("transparency") == "transparent":
                continue
            private = item.get("extendedProperties", {}).get("private", {})
            if private.get("studyPlannerKey") == plan_key:
                continue

            start = item["start"]
            end = item["end"]
            if "dateTime" in start:
                start_time = datetime.fromisoformat(start["dateTime"])
                end_time = datetime.fromisoformat(end["dateTime"])
            else:
                start_time = datetime.combine(
                    date.fromisoformat(start["date"]), time.min, tzinfo=zone
                )
                end_time = datetime.combine(
                    date.fromisoformat(end["date"]), time.min, tzinfo=zone
                )
            intervals.append((start_time, end_time))

        request = events.list_next(request, page)

    return sorted(intervals)


def find_study_slot(study_date, hours, busy):
    zone = ZoneInfo(TIME_ZONE)
    start = datetime.combine(study_date, time(13, 0), tzinfo=zone)
    deadline = datetime.combine(study_date, time(21, 0), tzinfo=zone)
    duration = timedelta(hours=hours)

    for busy_start, busy_end in busy:
        if busy_end <= start:
            continue
        if start + duration <= busy_start:
            break
        start = busy_end

    if start + duration <= deadline:
        return start
    return None


def save_event(service, calendar_id, event):
    plan_key = event["extendedProperties"]["private"]["studyPlannerKey"]
    events = service.events()
    existing = events.list(
        calendarId=calendar_id,
        privateExtendedProperty=f"studyPlannerKey={plan_key}",
        maxResults=1,
    ).execute().get("items", [])

    if existing:
        saved = events.update(
            calendarId=calendar_id, eventId=existing[0]["id"], body=event
        ).execute()
        return "Updated", saved

    saved = events.insert(calendarId=calendar_id, body=event).execute()
    return "Created", saved


def choose_feasible_action(results, study_date, busy):
    for result in sorted(results, key=lambda item: item["utility"], reverse=True):
        action = result["action"]
        if action == "rest":
            return action, None
        start = find_study_slot(study_date, STUDY_HOURS[action], busy)
        if start is not None:
            return action, start
    raise ValueError("No feasible plan. The action list must include rest.")


def main():
    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--scenario")
    selection.add_argument("--input", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--study-date", type=date.fromisoformat)
    args = parser.parse_args()

    try:
        if args.input:
            study_date = args.study_date or datetime.now(ZoneInfo(TIME_ZONE)).date()
            scenario = select_exam(args.input, study_date)
        else:
            data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
            scenarios = {scenario["name"]: scenario for scenario in data["scenarios"]}
            name = args.scenario or "Intermediate student"
            if name not in scenarios:
                parser.error(f"Choose a scenario from: {', '.join(scenarios)}")
            scenario = scenarios[name]
            study_date = args.study_date or date.fromisoformat(data["as_of"])
        _, results, preferred = plan_scenario(scenario, study_date)
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))

    selected, start_time = preferred, None
    service = None
    if args.write:
        calendar_id = os.environ.get("STUDY_CALENDAR_ID")
        if not calendar_id:
            parser.error("Set STUDY_CALENDAR_ID to your demo calendar ID.")
        service = calendar_service()
        busy = busy_intervals(service, calendar_id, study_date, daily_plan_key(scenario, study_date))
        selected, start_time = choose_feasible_action(results, study_date, busy)

    event = event_body(scenario, selected, study_date, start_time)
    print(f"Exam: {scenario['name']} ({scenario['exam_date']})")
    print(f"Preferred action: {preferred}")
    print(f"Selected action: {selected}")
    print(event["summary"])
    print(event["start"])

    if service is not None:
        status, saved = save_event(service, calendar_id, event)
        print(f"{status} Google Calendar event")
        print(saved.get("htmlLink") or saved["id"])


if __name__ == "__main__":
    main()
