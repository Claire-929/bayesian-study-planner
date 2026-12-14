# Interactive demo

From the project folder, activate the existing Python 3.12 environment and run:

```bash
source .venv/bin/activate
python -m pip install --only-binary=cryptography -r requirements-web.txt
python -m streamlit run app.py
```

Open the Local URL in the terminal. Choose **Difficulty comparison — hard**.
At low stress the suggested action is **Intensive study (5 hours)** with
utility **60.25**. Change just the **Current stress** control to high to
see **Light review (1 hour)** with utility **43.90**. Use **Number of exams**
to compare up to five dates. The planner prioritizes the nearest exam, then
the largest knowledge gap. Input dates are editable and session-local.

To try the live integration, follow the Google OAuth setup in README.md.
In the sidebar enable **Connect Google Calendar**, enter the test Calendar ID,
then select **Check availability**. Review the exact event and select
**Confirm and save event** to write it. For planning today the page also
excludes elapsed time. Exam identity is tied to the exam slot and planning
date. Keep the same exam in the same slot when replanning. Treat those slots
as separate from events previously created through the command-line demo.

To run the tests with the web dependencies installed:

```bash
python -m unittest discover -s tests -v
```
