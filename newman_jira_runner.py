"""
Newman -> Jira Bug Automation
==============================

What this script does, step by step:
  1. Runs a Postman collection from the command line using Newman.
  2. Reads the JSON report Newman produces.
  3. Looks through that report for any failed test assertions.
  4. If it finds failures, it creates a bug ticket in Jira for each one,
     using the Jira REST API.

This is a beginner-friendly, single-file script. Configuration (Jira URL,
credentials, etc.) is read from environment variables so you never have to
put secrets directly in the code. See README.md for full setup instructions.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

# Load variables from a local .env file (if present) into the environment.
load_dotenv()


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Files Newman will read from / write to.
COLLECTION_FILE = os.environ.get("COLLECTION_FILE", "collection.json")
ENVIRONMENT_FILE = os.environ.get("ENVIRONMENT_FILE", "environment.json")
REPORT_FILE = os.environ.get("REPORT_FILE", "newman-report.json")

# Jira configuration - all read from environment variables / .env file.
JIRA_BASE_URL = os.environ.get("JIRA_BASE_URL", "https://sajanghimirebca1.atlassian.net")
JIRA_EMAIL = os.environ.get("JIRA_EMAIL")
JIRA_API_TOKEN = os.environ.get("JIRA_API_TOKEN")
JIRA_PROJECT_KEY = os.environ.get("JIRA_PROJECT_KEY")
JIRA_ISSUE_TYPE = os.environ.get("JIRA_ISSUE_TYPE", "Bug")


# ---------------------------------------------------------------------------
# Step 1: Run the Postman collection with Newman
# ---------------------------------------------------------------------------

def run_newman_collection():
    """Run the Postman collection via the Newman CLI and save a JSON report."""
    print(f"Running Postman collection '{COLLECTION_FILE}' with Newman...")

    command = [
        "newman", "run", COLLECTION_FILE,
        "--reporters", "cli,json",
        "--reporter-json-export", REPORT_FILE,
    ]

    # Include environment file only if it actually exists locally
    if ENVIRONMENT_FILE and Path(ENVIRONMENT_FILE).exists():
        command.insert(3, "-e")
        command.insert(4, ENVIRONMENT_FILE)

    result = subprocess.run(
        command, 
        capture_output=True, 
        text=True, 
        shell=(os.name == "nt"),
        encoding="utf-8",
        errors="ignore"
    )

    # Newman exits with a non-zero status code when tests fail, which is
    # expected and fine - we still want to read the report in that case.
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)

    if not Path(REPORT_FILE).exists():
        print("Newman did not produce a report file. Is Newman installed correctly?")
        sys.exit(1)


# ---------------------------------------------------------------------------
# Step 2: Parse the JSON report and collect failed assertions
# ---------------------------------------------------------------------------

def get_failures_from_report():
    """
    Read the Newman JSON report and return a list of dicts describing
    each failed test assertion, including request/response details.
    """
    with open(REPORT_FILE, "r", encoding="utf-8") as f:
        report = json.load(f)

    failures = []
    for execution in report.get("run", {}).get("executions", []):
        request_item = execution.get("item", {})
        request_name = request_item.get("name", "Unnamed request")

        response = execution.get("response", {}) or {}
        response_code = response.get("code")
        response_status = response.get("status")

        for assertion in execution.get("assertions", []):
            error = assertion.get("error")
            if error:  # An assertion with an "error" key means it failed.
                failures.append({
                    "request_name": request_name,
                    "assertion_name": assertion.get("assertion", "Unnamed assertion"),
                    "error_message": error.get("message", "No error message provided"),
                    "response_code": response_code,
                    "response_status": response_status,
                })

    return failures


# ---------------------------------------------------------------------------
# Step 3 & 4: Create a Jira bug ticket for each failure
# ---------------------------------------------------------------------------

def create_jira_bug(failure):
    """Create a single Jira bug ticket describing one failed test."""
    url = f"{JIRA_BASE_URL}/rest/api/3/issue"

    summary = f"[Newman] Test failed: {failure['request_name']} - {failure['assertion_name']}"

    description_text = (
        f"Automated bug report from Newman test run.\n\n"
        f"Request: {failure['request_name']}\n"
        f"Failed assertion: {failure['assertion_name']}\n"
        f"Error message: {failure['error_message']}\n"
        f"Response status: {failure['response_status']} ({failure['response_code']})\n"
    )

    payload = {
        "fields": {
            "project": {"key": JIRA_PROJECT_KEY},
            "summary": summary,
            "issuetype": {"name": JIRA_ISSUE_TYPE},
            # Jira Cloud (API v3) expects description in Atlassian Document Format.
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description_text}],
                    }
                ],
            },
        }
    }

    response = requests.post(
        url,
        json=payload,
        auth=(JIRA_EMAIL, JIRA_API_TOKEN),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        timeout=30,
    )

    if response.status_code == 201:
        issue_key = response.json().get("key")
        print(f"Created Jira bug {issue_key} for '{failure['request_name']}'")
    else:
        print(
            f"Failed to create Jira bug for '{failure['request_name']}': "
            f"{response.status_code} {response.text}"
        )


def check_jira_config():
    """Make sure required Jira settings are present before we try to use them."""
    missing = [
        name for name, value in [
            ("JIRA_EMAIL", JIRA_EMAIL),
            ("JIRA_API_TOKEN", JIRA_API_TOKEN),
            ("JIRA_PROJECT_KEY", JIRA_PROJECT_KEY),
        ]
        if not value
    ]
    if missing:
        print(
            "Missing required Jira configuration: " + ", ".join(missing) +
            "\nSet these as environment variables or in a .env file (see README.md)."
        )
        sys.exit(1)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main():
    run_newman_collection()

    failures = get_failures_from_report()

    if not failures:
        print("All tests passed. No Jira bugs need to be created.")
        return

    print(f"Found {len(failures)} failed test assertion(s). Creating Jira bugs...")
    check_jira_config()

    for failure in failures:
        create_jira_bug(failure)


if __name__ == "__main__":
    main()