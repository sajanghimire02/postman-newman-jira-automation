
# Postman + Newman + Jira Bug Automation

This project runs a Postman API test collection from the command line and
automatically files a Jira bug ticket for every failed test assertion. It's
a small, self-contained example of QA automation: it connects **API
testing**, **CI-style scripting**, and **bug tracking** into one workflow.

## What it demonstrates (QA automation skills)

- Running API test suites headlessly with **Newman** (Postman's CLI runner),
  the same way a CI pipeline would.
- Parsing structured **JSON test reports** in Python to find failures instead
  of eyeballing results.
- Using the **Jira REST API** to close the loop between "a test failed" and
  "a tracked bug exists," which is exactly what QA automation is for -
  turning failures into actionable tickets without manual work.
- Keeping secrets (Jira credentials) out of source code using environment
  variables.

## Project structure

```
postman-newman-jira-automation/
├── newman_jira_runner.py   # main script
├── requirements.txt        # Python dependencies
├── .env.example             # template for your Jira credentials
├── collection.json          # your exported Postman collection (you add this)
├── environment.json         # your exported Postman environment (you add this)
└── README.md
```

## Project Screenshots

<table>
  <tr>
    <td align="center"><b>1. Test Pass</b></td>
    <td align="center"><b>2. Test Fail & Assertion</b></td>
    <td align="center"><b>3. Jira Bug Created</b></td>
  </tr>
  <tr>
    <td><img src="test%20pass%20-no%20jira%20need%20to%20be%20created.png" width="300"></td>
    <td><img src="test%20fail%20creating%20jira%20bug%20-assertion.png" width="300"></td>
    <td><img src="after%20test%20fail-%20bug%20create%20-atlassiannet.png" width="300"></td>
  </tr>
</table>

## Prerequisites

- **Python 3.8+**
- **Node.js** (needed to install Newman)
- A **Postman** account with a collection you want to test
- A **Jira Cloud** site and a project to file bugs in

## Setup

### 1. Install Newman

Newman is Postman's command-line collection runner. Install it globally with npm:

```bash
npm install -g newman
```

Verify it installed correctly:

```bash
newman --version
```

### 2. Install Python dependencies

From inside this project folder:

```bash
pip install -r requirements.txt
```

### 3. Export your Postman collection and environment

1. Open Postman and select the collection you want to automate.
2. Click the **...** menu next to the collection name and choose **Export**.
3. Choose the latest collection format (v2.1) and save the file as
   `collection.json` in this project folder.
4. Do the same for your environment: open the **Environments** tab, click the
   **...** menu next to your environment, choose **Export**, and save it as
   `environment.json` in this project folder.

> If your requests don't depend on environment variables, you can create an
> empty environment in Postman just to export a minimal `environment.json`.

### 4. Create a Jira API token

1. Go to <https://id.atlassian.com/manage-profile/security/api-tokens>.
2. Click **Create API token**, give it a label, and copy the token value.
   You won't be able to see it again after closing the dialog.

### 5. Configure your credentials

Copy the example env file and fill in your details:

```bash
cp .env.example .env
```

Edit `.env`:

```
JIRA_BASE_URL=https://sajanghimirebca1.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-api-token-here
JIRA_PROJECT_KEY=QA
JIRA_ISSUE_TYPE=Bug
```

`JIRA_PROJECT_KEY` is the short prefix your Jira project uses on its tickets
(e.g. tickets like `QA-123` mean the project key is `QA`). You can find it on
your project's board in Jira.

`.env` is listed in `.gitignore` so it will never be committed to version
control.

## Running it

```bash
python newman_jira_runner.py
```

What happens:

1. The script runs your collection with Newman:
   ```
   newman run collection.json -e environment.json --reporters cli,json --reporter-json-export newman-report.json
   ```
   You'll see the normal Newman CLI output in your terminal (pass/fail per
   request), and a full JSON report is saved to `newman-report.json`.
2. The script reads `newman-report.json` and looks at every test assertion
   Newman ran.
3. **If all assertions passed**, it prints a success message and exits -
   no Jira tickets are created.
4. **If any assertion failed**, for each failure it creates a Jira bug with:
   - A summary naming the request and the failed assertion.
   - A description containing the assertion's error message and the HTTP
     response status/code returned by the API.

## Customizing

- **Different report file location**: set `REPORT_FILE` in `.env`.
- **Different issue type** (e.g. "Task" instead of "Bug"): set
  `JIRA_ISSUE_TYPE` in `.env`.
- **Run on a schedule / in CI**: since everything is driven by environment
  variables, you can run `python newman_jira_runner.py` as a step in GitHub
  Actions, Jenkins, or a cron job - just make sure the Jira env vars are set
  as secrets in that environment.

## How it works under the hood

- `subprocess.run(...)` invokes the `newman` CLI exactly as you would from a
  terminal, and captures its output.
- Newman's `--reporter-json-export` flag writes a detailed JSON report
  describing every request, response, and assertion result.
- The script walks `report["run"]["executions"]`, and for each request looks
  at its `assertions` list; any assertion with a non-null `error` field is a
  failure.
- For each failure, `requests.post()` calls Jira's `POST /rest/api/3/issue`
  endpoint using HTTP Basic Auth (`email` + `API token`), which is Jira
  Cloud's standard way to authenticate API requests.
