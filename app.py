"""Local Streamlit interface for the existing Bayesian Study Planner."""

import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from calendar_api import (
    TITLES,
    busy_intervals,
    calendar_service,
    choose_feasible_action,
    daily_plan_key,
    event_body,
    save_event,
)
from model import CONCEPT_GAP
from planner import SCENARIOS_FILE, TIME_ZONE, plan_scenario


ZONE = ZoneInfo(TIME_ZONE)
STATE_LABELS = {
    "easy_mastered": "Easy · mastered",
    "hard_mastered": "Hard · mastered",
    "easy_unmastered": "Easy · unmastered",
    "hard_unmastered": "Hard · unmastered",
}
PRESETS = {
    "Difficulty comparison — hard": "Difficulty test - hard",
    "Difficulty comparison — easy": "Difficulty test - easy",
    "Struggling student": "Struggling student",
    "Intermediate student": "Intermediate student",
    "Advanced student": "Advanced student",
}
CALENDAR_ERRORS = (GoogleAuthError, HttpError, OSError, ValueError)


def exam_fields(index, scenario, days_left, study_date):
    with st.expander(f"Exam {index + 1}", expanded=index == 0):
        name_column, date_column = st.columns([2, 1])
        default_name = "COSC 329 Final" if index == 0 else f"Exam {index + 1}"
        name = name_column.text_input("Exam name", default_name, key=f"name_{index}")
        exam_date = date_column.date_input(
            "Exam date", study_date + timedelta(days=days_left), key=f"date_{index}"
        )
        concepts = {}
        for number, (topic, state) in enumerate(scenario["concepts"].items(), 1):
            topic_column, state_column = st.columns([2, 1])
            label = topic_column.text_input(f"Concept {number}", topic, key=f"topic_{index}_{number}")
            choice = state_column.selectbox(
                f"Difficulty and mastery {number}",
                list(STATE_LABELS),
                index=list(STATE_LABELS).index(state),
                format_func=STATE_LABELS.get,
                key=f"state_{index}_{number}",
            )
            concepts[label.strip()] = choice
    if not name.strip() or len(concepts) != 3 or "" in concepts:
        raise ValueError(f"Exam {index + 1} needs a name and three distinct concept names.")
    return {
        "id": f"web-exam-{index + 1}",
        "name": name.strip(),
        "exam_date": exam_date.isoformat(),
        "concepts": concepts,
    }, exam_date


def calendar_preview(service, calendar_id, exam, study_date, results):
    busy = busy_intervals(service, calendar_id, study_date, daily_plan_key(exam, study_date))
    now = datetime.now(ZONE)
    if study_date == now.date():
        next_minute = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
        busy.append((now.replace(hour=0, minute=0, second=0, microsecond=0), next_minute))
    action, start = choose_feasible_action(results, study_date, sorted(busy))
    return event_body(exam, action, study_date, start)


def render_calendar(exam, study_date, results):
    st.subheader("Google Calendar")
    today = datetime.now(ZONE).date()
    if study_date < today:
        st.info("Choose today or a future planning date to write a calendar event.")
        return

    calendar_id = st.text_input(
        "Calendar ID",
        value=os.environ.get("STUDY_CALENDAR_ID", ""),
        help="Use the ID of your Google Calendar test calendar.",
    ).strip()
    if not calendar_id:
        st.info("Enter your test calendar ID to check live availability.")
        return

    request_key = (calendar_id, study_date, json.dumps(exam, sort_keys=True))
    if st.button("Check availability", type="primary"):
        st.session_state.pop("calendar_preview", None)
        try:
            with st.spinner("Checking Google Calendar…"):
                if "google_service" not in st.session_state:
                    st.session_state.google_service = calendar_service()
                service = st.session_state.google_service
                preview = calendar_preview(service, calendar_id, exam, study_date, results)
                st.session_state.calendar_preview = (request_key, preview)
        except CALENDAR_ERRORS as error:
            st.error(f"Calendar check failed ({type(error).__name__}). Check your credentials and calendar ID.")

    current = st.session_state.get("calendar_preview")
    if current is None or current[0] != request_key:
        return

    event = current[1]
    start = event["start"].get("dateTime") or event["start"]["date"]
    end = event["end"].get("dateTime") or event["end"]["date"]
    st.write(f"**{event['summary']}**")
    st.write(f"{start} → {end}")
    if st.button("Confirm and save event"):
        try:
            service = st.session_state.google_service
            refreshed = calendar_preview(service, calendar_id, exam, study_date, results)
            if refreshed != event:
                st.session_state.pop("calendar_preview", None)
                st.warning("The proposed slot changed. Check availability again before saving.")
                return
            status, saved = save_event(service, calendar_id, event)
            st.session_state.pop("calendar_preview", None)
            st.success(f"{status} Google Calendar event.")
            if saved.get("htmlLink"):
                st.link_button("Open event in Google Calendar", saved["htmlLink"])
        except CALENDAR_ERRORS as error:
            st.error(f"Calendar write failed ({type(error).__name__}). Check your calendar access.")


def main():
    st.set_page_config(page_title="Bayesian Study Planner", page_icon="📘", layout="wide")
    st.title("Bayesian Study Planner")
    st.write("Compare study actions using exam readiness, stress, and calendar availability.")

    data = json.loads(SCENARIOS_FILE.read_text(encoding="utf-8"))
    scenarios = {scenario["name"]: scenario for scenario in data["scenarios"]}
    preset = st.sidebar.selectbox("Student preset", list(PRESETS))
    if st.session_state.get("loaded_preset") != preset:
        for key in list(st.session_state):
            if key.startswith(("name_", "date_", "topic_", "state_")):
                del st.session_state[key]
        st.session_state.loaded_preset = preset
    study_date = st.sidebar.date_input("Planning date", datetime.now(ZONE).date(), key="planning_date")
    stress = st.sidebar.radio("Current stress", ["low", "high"], format_func=str.title)
    exam_count = st.sidebar.number_input("Number of exams", min_value=1, max_value=5, step=1, value=1)
    calendar_mode = st.sidebar.checkbox("Connect Google Calendar")

    st.subheader("Exam inputs")
    try:
        exams = []
        for index in range(exam_count):
            scenario = scenarios[PRESETS[preset] if index == 0 else "Advanced student"]
            sample_day = datetime.fromisoformat(data["as_of"]).date()
            days_left = (datetime.fromisoformat(scenario["exam_date"]).date() - sample_day).days
            exams.append(exam_fields(index, scenario, days_left + index, study_date))
        upcoming = [(exam, date) for exam, date in exams if date >= study_date]
        if not upcoming:
            raise ValueError("Enter an exam on or after the planning date.")
        exam, _ = min(
            upcoming,
            key=lambda entry: (
                entry[1],
                -sum(CONCEPT_GAP[state] for state in entry[0]["concepts"].values()),
                entry[0]["id"],
            ),
        )
        exam["current_stress"] = stress
        days_left, results, preferred = plan_scenario(exam, study_date)
    except ValueError as error:
        st.warning(str(error))
        return

    st.subheader("Recommendation")
    first, second, third = st.columns([2, 1, 2])
    first.metric("Priority exam", exam["name"])
    second.metric("Days remaining", days_left)
    third.metric("Model recommendation", TITLES[preferred])
    ordered = sorted(results, key=lambda result: result["utility"], reverse=True)
    st.table([
        {
            "Action": TITLES[row["action"]],
            "Exam pass probability": f"{row['p_pass']:.0%}",
            "High stress probability": f"{row['p_high_stress']:.0%}",
            "Expected utility": f"{row['utility']:.2f}",
        }
        for row in ordered
    ])
    st.caption("Expected utility = 100 × exam pass probability − 45 × high stress probability.")
    if calendar_mode:
        render_calendar(exam, study_date, results)


if __name__ == "__main__":
    main()
