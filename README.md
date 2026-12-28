# Repair visit voice agent

This mock service runs the day-before confirmation workflow for ten visits, three technicians and four waiting customers. The input file simulates DTMF and customer replies. All fixtures and prices are synthetic.

## Run locally

Use Python 3.11+ from the repository root. The default run is offline and requires neither credentials nor telephony.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
python -m unittest -v
```

On macOS or Linux, activate with `source .venv/bin/activate`. To reproduce the fixed-date evidence, run `python app.py --out run-output --service-date 2030-05-14`. The default date is tomorrow in the process's local calendar. The default outputs go into `run-output/`. Supply a different synthetic conversation file with `--cases path/to/cases.json`. Each row requires a unique case ID, a unique known visit ID, a string DTMF key or JSON null, and an optional free-text reply.

The default parser handles the English and Hindi forms demonstrated in `data/`. It extracts recognized values conservatively, so unfamiliar phrasing can require review. For broader free-text handling, configure an OpenAI API key and use the LangChain prompt and structured model path.

```powershell
$env:OPENAI_API_KEY = "<your key>"
python app.py --model
```

The model defaults to `gpt-4o-mini` and can be set with `OPENAI_MODEL`. The application uses LangChain's structured output with the `Details` Pydantic schema. A model failure falls back to local extraction for priority flags and sends the case for review. Voice input in a production integration would arrive as a speech-to-text transcript.

## How the decisions work

- The **calling agent** records the raw key and the outcome, including invalid keys, no answer, and consent suppression. Only confirmations, reschedules, or detected priority replies go through detail extraction.
- The **detail agent** extracts appliance problem, landmark, preferred slot, intent, urgency and any question. Its LangChain retriever matches curated English and Hindi FAQ aliases. The matching document supplies the reply and source ID. A missing or ambiguous hit yields a human handoff. The fee for inspection is ₹299 in the fixture. A full repair quote depends on information the FAQ does not contain.
- The **decision agent** routes urgent, unclear and disputed cases to a person. A clear cancellation or explicit unavailability frees the original slot. A full requested time leaves the original booking held. A date-level allocation pass applies releases, handles feasible moves, then offers open times to the first eligible waiting customers. The printed order is deterministic. Waitlist offers and held reservations require further action before dispatch.

Each technician has a finite set of predefined, nonoverlapping mock slots. An exact time may be served by any free technician. One schedule row can occupy each technician's slot. PostgreSQL enforces that invariant with a composite primary key and validates slots against technician capacity.

See [flow diagram](design/agent-flow.pdf), [integration design](design/integration-design.pdf) and [case results](evidence/RESULTS.md).

## PostgreSQL and MongoDB

PostgreSQL owns customers, the do-not-call flag, technicians, availability, visits, the waiting list, call outcome history, and the schedule. Foreign keys, uniqueness and transactions keep related booking data consistent. MongoDB holds transcripts, extracted JSON, retrieval evidence, and decision logs because those records vary with each conversation and can be queried by handoff priority without flattening their fields. The demo adapter commits the schedule and MongoDB outbox in one PostgreSQL transaction. MongoDB consumes the outbox via an idempotent upsert keyed by attempt ID. The adapter is intended for a single simulated writer and a mock-only database. The integration design covers retries and production event handling.

```powershell
python -m pip install -r requirements-db.txt
docker compose up -d --wait
$env:DATABASE_URL = "postgresql://demo:demo@localhost:5432/shramii"
$env:MONGODB_URI = "mongodb://localhost:27017"
python app.py --persist

Get-Content tomorrow.sql -Raw | docker compose exec -T postgres psql -U demo -d shramii
Get-Content handoffs.js -Raw | docker compose exec -T mongo mongosh --quiet shramii
```

`schema.sql` is applied on startup. The SQL query uses the PostgreSQL server's calendar, so run the demo without `--service-date` when demonstrating it. If database and application sessions are on opposite sides of midnight, set them to the same service timezone. The sample [MongoDB document](evidence/mongo-document.json) is the outbox payload for the urgent case. For an actual database record, after the persist run use `docker compose exec mongo mongosh --quiet shramii --eval "db.call_records.findOne({case_id:'C06'})"`. The first run records M08's opt-out. A later database-backed run suppresses its call. If MongoDB is unavailable after the SQL commit, restore it and run `python storage.py` to deliver pending records.

## LangSmith

The repository contains two local LangSmith SDK exports. [C09](evidence/trace-success.json) shows successful extraction and a sourced FAQ answer. [C07](evidence/trace-failed-faq.json) contains an errored retrieval span and successful recovery through human handoff. The [batch trace](evidence/trace-scheduling.json) shows the post-allocation reasons. The exports are JSON with run IDs, parent IDs, timestamps, inputs and outputs.

To create hosted links, configure a LangSmith workspace and key before running this command with the supplied synthetic fixtures.

```powershell
$env:LANGSMITH_API_KEY = "<your key>"
python app.py --publish
```

The command prints links for the `shramii-voice-ai-demo` project and writes the C09 and C07 links into their corresponding exports. Give reviewers project access or use LangSmith's share controls as appropriate. The supplied exports were recorded locally because no LangSmith key was available.

## Review files

- `data/training.jsonl` provides ten labeled English and Hindi examples in the form `{"input": "...", "output": {...}}`.
- `evidence/cases.json` includes messages, structured output, disposition, reason and trace ID for each call.
- `evidence/schedule.json` includes the final technician rows and reasons. Two rows are waitlist offers.
- `test_app.py` covers the ten fixture outcomes, trace failure, double-booking prevention, successful rescheduling, consent suppression and vague slot handling.
- The companion MP4 shows the running website with captions and no audio.

The offline demo and unit tests were executed. The database adapter and hosted model and trace paths require configured services, so those paths are supplied with setup steps.

## Interactive website

Install with `python -m pip install -r requirements-ui.txt` and start with `python -m streamlit run ui.py --server.port 8502`.
Choose a mock example, edit its reply and run it, or run all ten assignment cases.
