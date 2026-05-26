# holiday-drug-borrowing-tracker

Holiday Inpatient Pharmacy Drug Borrowing Tracker — a state-machine-driven multi-end tracking tool with electronic signature co-signing support.

## Project Background

Inpatient pharmacies often face the scenario where "nurses urgently need medication but pharmacists are not on duty" during holidays or night shifts. This system provides a complete borrowing-return closed-loop tracking solution, covering three delivery forms: CLI, Web API, and dualform printing. It supports dual-person electronic signature co-signing, suitable for multi-role audit tracing by Information科 (IT), Nursing Department, and Pharmacy Director.

## Core Features

- **State Machine Driven**: pending → borrowed → returned / overdue, with special holiday logic (pharmacist can be empty, confirmed later)
- **REST API**: FastAPI implements all interfaces including borrowing/returning/querying/exporting/signature verification
- **CLI Client**: Command line to initiate borrowing, scan-and-return, query records, export PDF
- **Dualform Printing**: Jinja2 template generates dual printing view, supports browser print-to-PDF
- **Electronic Signature**: Base64 signature field entry and verification, supports dual-person signature co-signing closed loop
- **Overdue Alert**: Timed detection of overdue records, pharmacists can query pending follow-up list

## Tech Stack

- Python (state machine + FastAPI + CLI)
- SQLite (local mock HIS drug流转 table)
- transitions library (state machine)
- Click (CLI)
- Jinja2 + weasyprint (print template and PDF)

## Quick Demo

### Environment Setup

```bash
cd holiday-drug-borrowing-tracker
pip install -r requirements.txt
```

### Start API Server

```bash
cd holiday-drug-borrowing-tracker
uvicorn src.api:app --reload --port 8000
```

API Docs: http://127.0.0.1:8000/docs

### Initiate Borrowing (CLI)

```bash
python -m src.cli borrow --drug-code DRUG001 --quantity 2 --dept 呼吸科 --borrower-no N001
```

### Return Confirmation (CLI)

```bash
python -m src.cli return --borrow-id <borrow_id> --signature <base64_signature>
```

### Query Records (CLI)

```bash
python -m src.cli list --status pending
```

### Export Dualform PDF (CLI)

```bash
python -m src.cli export --borrow-id <borrow_id> --output ./output.pdf --format pdf
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /borrow | Initiate borrowing request |
| POST | /return | Return confirmation |
| GET | /records | Query borrowing records |
| GET | /overdue | Query overdue records |
| POST | /overdue/check | Manually trigger timeout detection |
| POST | /signature/{borrow_id} | Upload signature |
| GET | /signature/{borrow_id} | Query signature status |
| GET | /export/{borrow_id} | Export dualform (HTML/PDF) |
| GET | /stats | Borrowing statistics dashboard |
| GET | /reminders | Overdue reminder list |
| GET | /health | Health check |
| GET | /version | Version info |

## Directory Structure

```
holiday-drug-borrowing-tracker/
├── src/
│   ├── __init__.py
│   ├── api.py          # FastAPI application
│   ├── cli.py          # CLI client
│   ├── models.py       # Data models
│   ├── db.py           # SQLite database operations
│   ├── state_machine.py # State machine engine
│   ├── signature.py    # Electronic signature module
│   └── print_template.py # Dualform template rendering
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_db.py
│   ├── test_state_machine.py
│   ├── test_api.py
│   └── test_cli.py
├── templates/
│   └── borrowing_slip.html
├── data/
│   └── sample.db       # Sample database
├── docs/
│   ├── SAMPLE_DATA.md
│   └── MVP_DEMO.md
├── buymeacoffee.png
├── .gitignore
├── requirements.txt
└── README.md
```

## Minimum Data Contract

| Field | Description |
|-------|-------------|
| borrow_id | Unique borrowing ID (UUID) |
| drug_code | Drug code |
| drug_name | Drug name |
| quantity | Borrowing quantity |
| borrower_dept | Borrowing department |
| borrower_no | Nurse employee number |
| pharmacist_no | Pharmacist employee number (can be empty on holidays) |
| borrow_time | Borrowing time |
| expected_return_time | Expected return time |
| actual_return_time | Actual return time |
| return_status | pending / borrowed / returned / overdue |
| signature_borrower | Nurse signature (Base64) |
| signature_pharmacist | Pharmacist signature (Base64) |

## Applicable Roles

- **Inpatient Pharmacist** (holiday duty)
- **Clinical Nurse** (borrowing/return operations)
- **Pharmacy Director** (audit tracing)