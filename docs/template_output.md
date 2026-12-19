# Template: Parser Output 

This document provides a standard template for designing the output of new parser implementations in the Octopus CLI (`oc`). Adhering to this design ensures consistency across different data sources (e.g., CTSA, KCSAT, TPESA) and enables uniform downstream data processing.

## 1. Events Output (CLI `ls` Command)

When listing events (e.g., `oc <source> ls --meet {id}`), the output should be a rich text table that provides a clear overview of the schedule and data availability.

### Table Structure

Use `rich.table.Table` with the following standard columns:

| Column Name | Header Style | Justify | Description | Sample Value |
| :--- | :--- | :--- | :--- | :--- |
| **#** | `cyan` | `right` | Event Order / Sequence Number | `1` |
| **Time** | `magenta` | `left` | Scheduled Time (HH:MM or HH:MM:SS) | `08:30` |
| **Event** (項目) | `white` | `left` | Full Event Name | `50公尺自由式` |
| **Type** (賽制) | `green` | `left` | Match Type / Stage | `預賽`, `決賽`, `計時決賽` |
| **Report?** | `blue` | `center` | Data Availability Status | `Yes`/`No` or `✔`/`✘` |

### Implementation Example

```python
from rich.table import Table
from rich.console import Console

console = Console()

def print_events_table(events: List[EventModel]):
    table = Table(title=f"Events for Meet {meet_id}")
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Time", style="magenta")
    table.add_column("Event", style="white")
    table.add_column("Type", style="green")
    table.add_column("Report?", justify="center")

    for event in events:
        # Determine status style
        has_report = "Yes" if event.has_report else "No"
        status_style = "green" if event.has_report else "red"
        
        table.add_row(
            str(event.order),
            str(event.time),
            event.name,
            event.match_type or "", # e.g. "預賽"
            f"[{status_style}]{has_report}[/{status_style}]"
        )

    console.print(table)
```

## 2. Event Metadata Output (Origin / API)

When fetching event details (e.g., `oc <source> get ...` or internal API usage), structured metadata should be captured to support the "Origin Data Workflow".

### Metadata Schema (`metadata.json`)

Each event in the origin directory should be accompanied by a `metadata.json` file containing:

```json
{
  "id": "event_unique_id",
  "meet_id": "meet_unique_id",
  "name": "Event Name (Original)",
  "standard_name": "Event Name (Normalized)",
  "match_type": "Stage (e.g., Prelims/Finals)",
  "gender": "M/F/Mixed",
  "distance": 50,
  "stroke": "Freestyle",
  "is_relay": false,
  "date": "YYYY-MM-DD",
  "time": "HH:MM",
  "meet_record": "00:00:00.00",
  "national_record": "00:00:00.00",
  "url": "https://source.url/event/123",
  "downloaded_at": "ISO8601 Timestamp"
}
```

### Standardized Fields

| Field | Description | Standard Values |
| :--- | :--- | :--- |
| **match_type** | Stage of competition (賽制) | `預賽` (Prelims), `決賽` (Finals), `計時決賽` (Timed Finals) |
| **stroke** | Swimming style | `Freestyle` (自由式), `Backstroke` (仰式), `Breaststroke` (蛙式), `Butterfly` (蝶式), `Medley` (混合式) |
| **is_relay** | Relay event flag | `true` / `false` |
| **meet_record** | Meet record time | `HH:MM:SS.ss` (or `MM:SS.ss`) |
| **national_record** | National record time | `HH:MM:SS.ss` (or `MM:SS.ss`) |

## 3. Standard CSV Output

The final output of the `get` command (after combining origin data) must adhere to the project's standard CSV schema.

### Column Order & Naming

```csv
名次,歲級,項目,姓名,單位名稱,比賽成績,備註,賽事,賽制
```

| Column | Chinese | Description | Notes |
| :--- | :--- | :--- | :--- |
| **Rank** | `名次` | Final ranking in the event | Integer or `DQ`/`DNS` (if applicable) |
| **Group/Age** | `歲級` | Age group or division | e.g., `10歲級`, `國小中年級` |
| **Event** | `項目` | Event Name | Normalized (e.g., `50公尺自由式`) |
| **Name** | `姓名` | Swimmer Name |  |
| **Team** | `單位名稱` | Team / School |  |
| **Time** | `比賽成績` | Result Time | Format: `HH:MM:SS.ss` (or `MM:SS.ss`) |
| **Note** | `備註` | Remarks / DQ Codes | e.g., `DQ`, `破大會` |
| **Meet** | `賽事` | Meet Name |  |
| **Type** | `賽制` | Match Type | **Critical**: Must separate `預賽` from `決賽` to avoid duplicate entries for the same event distance. |

### Parsing Logic for "Type" (`賽制`)

- **Extract from Name**: If the raw event name is "50公尺自由式預賽", parse:
    - `項目`: "50公尺自由式"
    - `賽制`: "預賽"
- **Default**: If no type is specified, default to `計時決賽` (Timed Finals) or leave empty if unknown, but prefer explicit typing.

---

**Note**: All future parsers must implement this `賽制` column to ensure correct record keeping and personal best (PB) tracking.
