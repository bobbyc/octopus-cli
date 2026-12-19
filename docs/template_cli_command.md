
# Template: CLI Design Guidelines

This document outlines the standard design patterns for the Octopus CLI (`oc`). All new parser commands should follow these guidelines to ensure consistency and usability.

## Command Structure

The CLI is organized by **Data Source** (e.g., `kcsat`, `ctsa`, `tps`). Each source command group should implement at least two standard subcommands: `ls` and `get`.

### 1. The `ls` Command

Reflects the hierarchical nature of the data source. It should support "drilling down" from the top-level entity (e.g., Meet/Competition) to lower levels (e.g., Level/Division, Event).

**Pattern:** `oc <source> ls [OPTIONS]`

- **No Arguments**: List the top-level entities (e.g., Meets).
- **With Level 1 ID**: List the second-level entities (e.g., Levels/Divisions).
- **With Level 1 & 2 IDs**: List the third-level entities (e.g., Events).

**Example (KCSAT):**

```bash
# Level 0: List all meets
oc kcsat ls

# Level 1: List levels in a specific meet (Implicitly detected)
oc kcsat ls --meet {meet_id}

# Level 2: List events in a specific level (Implicitly detected)
oc kcsat ls --meet {meet_id} --level {level_id}
```

**Implementation Goals:**
- Avoid explicit flags like `--show-levels` or `--show-events` if possible. Infer the user's intent based on the provided IDs.
- Use explicit flags only if the functionality is ambiguous or "drill-down" logic doesn't apply.

### 2. The `get` Command

Fetches and downloads data. It should mirror the hierarchy of the `ls` command, allowing users to fetch the entire dataset or specific subsets.

**Pattern:** `oc <source> get [OPTIONS]`

- **No Arguments**: Fetch the **Default Scope** (usually "All" or "Latest", depending on safety/size).
    - *Current Standard*: Fetch **ALL** top-level entities (e.g., all meets), but ensure this is safe or provide a confirmation if data volume is massive.
- **With Level 1 ID**: Fetch all data for that specific entity (e.g., entire meet).
- **With Level 1 & 2 IDs**: Fetch data for that specific subset (e.g., specific level/event).

**Example (KCSAT):**

```bash
# Fetch ALL meets (Default behavior)
oc kcsat get

# Fetch specific meet (All levels/events within it)
oc kcsat get --meet {meet_id}

# Fetch specific level (All events within it)
oc kcsat get --meet {meet_id} --level {level_id}

# Fetch specific event
oc kcsat get --meet {meet_id} --level {level_id} --event {event_id}
```

### 3. Arguments & Options

- **IDs**: Use consistent naming (e.g., `--meet`, `--level`, `--event`, `--year`, `--competition`).
- **Output**: Always support `--output-dir` to specify where files should be saved. Default to current directory (`.`).
- **Cache**: specific parsers should support `--cache-dir` to enable development/debugging without hitting live servers repeatedly.
- **Aliases**: If a source has multiple common names (e.g., `swim8` vs `tcsa`), register aliases in `main.py` for user convenience.

## Implementation Pattern (Typer)

Use a factory pattern if multiple sources share the same logic (like KCSAT family).

```python
def make_app(source_key: str):
    app = typer.Typer()

    @app.command("ls")
    def list_cmd(meet_id: Optional[str] = ..., level_id: Optional[str] = ...):
        if meet_id and level_id:
            # List Events...
        elif meet_id:
            # List Levels...
        else:
            # List Meets...

    @app.command("get")
    def get_cmd(meet_id: Optional[str] = ..., ...):
        # ... logic
```

### 4. Origin Data Workflow

To support data validation and re-parsing without hitting the network, commands should support an "origin" workflow.

**Purpose:**
-   Save raw data (HTML, JSON) alongside parsed results for verification.
-   Allow re-generating standardized CSVs from local raw data.

**Standard Argument:**
-   `--origin-dir`: Directory to store raw files. Default is typically `origin/`.

**Directory Structure:**
```
{origin_dir}/{MeetName}_{MeetID}/
    {LevelName}_{LevelID}/
        {EventName}_{EventID}/
            metadata.json  # Contains ID, URLs, timestamps
            report.html    # Raw HTML source
            results.csv    # Raw tabular data (as-is from source)
```

**Implementation in `get`:**
1.  **Download Phase**: Fetch raw data and save to `--origin-dir` structure.
2.  **Combine Phase**: Read from `--origin-dir`, parse/normalize, and output final standardized CSV to `--output-dir`.
