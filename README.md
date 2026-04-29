# Stealth Agent

Stealth Agent is an assignment for my internship. It is a local Greenhouse application agent built with FastAPI and Playwright. The API accepts a job URL and applicant details. It opens the Greenhouse application page, fills the form, uploads a resume PDF, answers an open-ended question using an LLM, logs the run and stops before clicking the final submit button.

I kept `dry_run` enabled by default so the project can be tested on a real job page without submitting an actual application.
 
## Tech stack

- Python
- FastAPI
- Playwright
- OpenAI API
- Postman

## Project structure

```text
app/
  main.py - API routes
  agent.py - Browser automation
  llm.py - LLM answer generation
  models.py - Request and response models
  run_logger.py - Run logs
  errors.py - Custom errors

samples/
  request.json - Sample request body
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env
```

Add your OpenAI API key:

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini
```

Add a local resume PDF inside `samples/`:

```text
samples/Amarnath-resume.pdf
```

## Run the API

Start the API:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
I used this command without `--reload` because it was more stable on Windows when Playwright launches the browser.

Health check:
```text
GET http://127.0.0.1:8000/health
```

## Test with Postman

Send:
```text
POST http://127.0.0.1:8000/apply
```

Header:
```text
Content-Type: application/json
```

Body type:
```text
raw - JSON
```

Example body:
```json
{
  "job_url": "https://job-boards.greenhouse.io/geotab/jobs/5041684008",
  "headless": false,
  "dry_run": true,
  "timeout_seconds": 90,
 "applicant": {
    "first_name": "Amarnath",
    "last_name": "Prakash",
    "email": "amarnathprakash2003@gmail.com",
    "phone": "+971563303035",
    "location": "Dubai, United Arab Emirates",
    "linkedin": "https://www.linkedin.com/in/amarnath-prakash-51505b292/",
    "github": "https://github.com/amarnathprakash2003-png",
    "resume_path": "samples/Amarnath-resume.pdf",
    "resume_markdown": "MSc Artificial Intelligence student at Heriot-Watt University Dubai with a B.E. in Computer Science from BITS Pilani Dubai Campus. Experience includes Python, machine learning, deep learning, AI models, system integration, web development, and internship work involving video analytics, YOLO-based detection, access control systems, perimeter intrusion detection systems, PLC cabinet testing, Unity game development and C#.",
    "extra_answers": {
      "Why are you interested": "I am interested because this role connects well with my background in AI, automation and software development. I enjoy building practical systems, learning new tools quickly and working on real products where I can take ownership and improve through feedback.",
      "work authorization": "I am currently based in the UAE and available for internship opportunities.",
      "sponsorship": "No"
    }
  }
}
```

For the demo:
```json
"headless": false,
"dry_run": true
```
This shows the browser and stops before the final submit click.


## Example response

```json
{
  "run_id": "b3cdf707",
  "status": "success",
  "final_state": "ready_before_submit",
  "fields_filled": [
    "first_name",
    "last_name",
    "email",
    "phone",
    "location",
    "linkedin",
    "github",
    "resume"
  ],
  "questions_answered": [
    "Please describe your relevant Product Management experience."
  ],
  "screenshot_path": "runs\\b3cdf707\\ready_before_submit.png",
  "log_path": "logs\\b3cdf707.jsonl",
  "message": "Form filled and stopped before submit click."
}
```

## Bot/blocker handling

It checks for common blocker text such as:
```text
captcha
verify you are human
access denied
security check
blocked
```

## Logs and screenshots

Each run creates logs and screenshots inside:
```text
logs/
runs/
```

Important log steps:
```text
open_page
field_filled
resume_uploaded
llm_success
question_answered
submit_found
```

`llm_success` means the open-ended question was sent to the LLM and an answer was generated.


## Design choices

I used FastAPI because it is simple for creating a local API. I used Playwright because it can open a real browser and interact with Greenhouse forms.

The code is split into small files so it is easier to understand and test. The agent fills visible fields, uploads the resume, answers the open-ended question, saves logs and screenshots and stops before submit for safety.

## Requirement coverage

| Requirement | Covered in |
|---|---|
| REST API and `POST /apply` | `app/main.py` |
| JSON payload | `app/models.py`, `samples/request.json` |
| Field filling and resume upload | `app/agent.py` |
| LLM question answering | `app/llm.py`, `app/agent.py` |
| Bot/blocker handling | `app/agent.py` |
| Logging | `app/run_logger.py` |
| Stop before submit | `dry_run: true` |

## GitHub note

Private/local files are ignored:
```text
.env
.venv/
logs/
runs/
samples/*.pdf
```

So the API key, resume PDF, logs and screenshots are not pushed to GitHub.