# EMR Mutual Exclusion Detector

EMR Mutual Exclusion Logic Defect Detection Engine

## Core Features

Models EMR quality control mutual exclusion rules (diagnosis × orders, discharge status × in-hospital orders, surgical records × billing, time contradictions, etc.) as a deterministic rule engine. Accepts input EMR JSON, performs logical inference, and outputs contradiction lists and department remediation checklists.

**Core Modules:**
- Data Adapter Layer (multi-format EMR reading)
- Mutual Exclusion Rule Engine (6 types of exclusion rules)
- Contradiction Detector (classified by patient/severity)
- CLI Color Report Generator
- HTML Printable Remediation Checklist

## Tech Stack

- Python 3.8+
- Rule Engine (deterministic logic, no LLM dependency)
- Rich (CLI color output)
- Jinja2 (HTML report templates)
- pytest (unit testing)

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Single File Detection

```bash
python -m src.cli detect --emr data/emr_violation_diagnosis_001.json
```

### Batch Detection

```bash
python -m src.cli detect --emr data/ --format all --output ./report
```

### Summary Only

```bash
python -m src.cli detect --emr data/ --format cli --summary-only
```

### Filter by Severity

```bash
python -m src.cli detect --emr data/ --format cli --severity-filter critical
```

## Output Examples

### CLI Report

```
╔══════════════════════════════════════════════════════════════╗
║          EMR Mutual Exclusion Logic Defect Detection Report  ║
╚══════════════════════════════════════════════════════════════╝

Summary Statistics:
  Total EMRs: 12
  Total Violations: 8
  - Critical: 3
  - Warning: 4
  - Info: 1

Violation Details:
┏━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ Rule      ┃ Severity  ┃ Patient ID    ┃ Evidence Summary      ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ Rule-001  │ Critical  │ P001          │ Diagnosis "no antibiotics used"... │
└───────────┴───────────┴───────────────┴──────────────────────┘
```

### HTML Report

Generates A4 printable HTML remediation checklist with violation details and remediation suggestions, supports filtering by severity.

## Built-in Mutual Exclusion Rules

| Rule ID | Name | Description |
|---------|------|-------------|
| Rule-001 | Diagnosis & Antibiotic Order Mutual Exclusion | Diagnosis contains "no antibiotics used" but antibiotic order exists |
| Rule-002 | Diagnosis & Surgical Procedure Mutual Exclusion | Diagnosis states "no surgery performed" but surgical record exists |
| Rule-003 | Discharge Status & In-Hospital Order Mutual Exclusion | Discharge time is earlier than an order execution time |
| Rule-004 | Surgical Record & Billing Mutual Exclusion | Surgical record exists but no corresponding billing, or billing exists but no surgical record |
| Rule-005 | Blood Transfusion Volume & Reaction Record Mutual Exclusion | Transfusion volume = 0 but transfusion reaction record exists |
| Rule-006 | Medical Record Writing Time Contradiction | Medical record written before admission time |

## Rule Extension Example

Add new rules in `data/mutual_exclusion_rules.json`:

```json
{
  "rule_id": "Rule-007",
  "name": "Diagnosis & Lab Result Mutual Exclusion",
  "description": "Diagnosis states 'diabetes' but HbA1c lab result is normal",
  "condition": {
    "type": "AND",
    "conditions": [
      {"field_path": "diagnosis.$[name contains 糖尿病]", "operator": "EXISTS"},
      {"field_path": "lab_results.$[name=糖化血红蛋白].value", "operator": "LESS_THAN", "value": 6.5}
    ]
  },
  "action": "flag",
  "severity": "warning"
}
```

## HTML Report Usage

After generating the HTML report, open `report/report.html` in your browser to view the printable remediation checklist.

**Print Operations:**
- Chrome/Edge: Press `Ctrl+P` to open print dialog, select "Save as PDF" to export PDF
- Supports filtering by severity before printing: check the "Critical", "Warning", "Info" checkboxes on the page

## Output Field Reference

### Severity Colors

| Severity | Color | Meaning |
|----------|-------|---------|
| Critical | Red | Mutual exclusion logic errors requiring immediate remediation |
| Warning | Yellow | Mutual exclusion issues requiring attention |
| Info | Blue | Anomalies recommended for review |

### Evidence Field

Each violation record's `evidence` field contains the following key information:

| Field | Description |
|-------|-------------|
| `patient_id` | Patient unique identifier |
| `visit_id` | Inpatient visit number |
| `rule_id` | ID of the triggered rule |
| `matched_fields` | Specific field paths and values that triggered the contradiction |
| `timestamp` | Time of violation detection |

## FAQ

**Q: Why didn't Rule-001 trigger?**
A: Check if the diagnosis name in the EMR JSON contains "no antibiotics used" and whether an order of type "antibiotic" exists.

**Q: How do I add custom rules?**
A: Refer to the "Rule Extension Example" above and add new rules to `data/mutual_exclusion_rules.json` following the Schema.

**Q: The filtering in HTML report doesn't work?**
A: Make sure your browser allows JavaScript execution (modern browsers allow this by default). Refresh the page and try again.

**Q: What data volume does batch detection support?**
A: The rule engine uses deterministic logic; testing showed 100 EMRs can be processed within 5 seconds.

**Q: What if my EMR JSON field names don't exactly match the examples?**
A: The `normalize()` method in `data_adapter.py` automatically maps common field aliases. Refer to the field mapping table in `data_adapter.py` source code to extend it.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
