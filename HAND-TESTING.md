# Hand testing OJ RAG

This checklist is for a quick manual smoke test on a local machine. It uses the sample corpus in `corpus/sources`.

Commands are given for macOS/Linux (bash or zsh) and Windows PowerShell. Except where noted, `ojrag files`, `ojrag tables`, `ojrag search`, and `ojrag sql` take the same arguments on all platforms; only the executable path and shell quoting differ.

## Setup

macOS/Linux (bash or zsh):

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e .
```

Windows PowerShell:

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e .
```

Run `pip install -U pip` immediately before `pip install -e .` on all platforms. On a fresh macOS Python 3.9 venv, `pip install -e .` fails unless `pip install -U pip` is run first.

On Windows, if your console cannot display non-ASCII characters (for example `₹` or non-Latin text), run commands with UTF-8 output enabled:

```powershell
$env:PYTHONIOENCODING="utf-8"
```

On macOS/Linux, UTF-8 output is the default and no equivalent setting is needed.

## Step 1: List files

macOS/Linux (bash or zsh, venv active):

```bash
ojrag files --corpus corpus/sources
```

Windows PowerShell:

```powershell
.\.venv\Scripts\ojrag.exe files --corpus corpus/sources
```

Expected: exit code 0. The output lists supported files that were read. A file that cannot be read is listed as unreadable, never silently dropped.

## Step 2: Search

macOS/Linux (bash or zsh, venv active):

```bash
ojrag search --corpus corpus/sources "liability limit Thornbury"
```

Windows PowerShell:

```powershell
.\.venv\Scripts\ojrag.exe search --corpus corpus/sources "liability limit Thornbury"
```

Expected: exit code 0. Top hit should come from `legal/msa-002.txt` and mention the liability limit.

Try a few searches of your own and confirm each hit points to a real source file and location.

## Step 3: Tables and SQL

macOS/Linux (bash or zsh, venv active):

```bash
ojrag tables --corpus corpus/sources
ojrag sql --corpus corpus/sources 'SELECT SUM("Owed (USD)") FROM t0_register_csv'
```

Windows PowerShell:

```powershell
.\.venv\Scripts\ojrag.exe tables --corpus corpus/sources
.\.venv\Scripts\ojrag.exe sql --corpus corpus/sources "SELECT SUM(\"Owed (USD)\") FROM t0_register_csv"
```

SQL quoting differs by shell. On macOS/Linux (bash or zsh), wrap the SQL in single quotes so the inner double quotes stay intact. On Windows PowerShell, wrap the SQL in double quotes and escape the inner double quotes with a backslash.

Expected: `tables` exits 0 and lists the table for `accounts/register.csv` as `t0_register_csv` with source path `accounts/register.csv` (stored paths use forward slashes). `sql` exits 0 and returns `5032.5` (one row). This is the sum of all numeric `Owed (USD)` values in `accounts/register.csv` (INV-1001 1250.00, INV-1002 480.00, INV-1003 92.50, INV-1004 210.00, INV-1005 3000.00; INV-1006 is `TBC` and is not numeric).

## Try to break it

1. SQL safety:

macOS/Linux (bash or zsh, venv active):

```bash
ojrag sql --corpus corpus/sources 'DELETE FROM t0_register_csv'
```

Windows PowerShell:

```powershell
.\.venv\Scripts\ojrag.exe sql --corpus corpus/sources "DELETE FROM t0_register_csv"
```

Expected: exit code 1 with a not-authorized error. Then rerun the Step 3 SUM query and confirm the result is still `5032.5`.

Finding: the write is correctly refused and the follow-up `SUM` stays `5032.5`, but the CLI currently exits with code 1 and prints a Python traceback (`sqlite3.DatabaseError: not authorized`) rather than a concise error message. This is a known finding and a candidate for a separate follow-up PR.

2. Bad files in a folder (empty file, fake PDF, normal text file): `files` should report the unreadable file and still read the normal file (exit code 0). Create the fixture with a short cross-platform Python snippet, then run the same `files` command from Step 1 with `--corpus bad-files`:

```bash
python -c "import os; os.makedirs('bad-files', exist_ok=True); open('bad-files/empty.txt','w').close(); open('bad-files/fake.pdf','wb').write(b'not a pdf'); open('bad-files/normal.txt','w',encoding='utf-8').write('normal text file')"
```

On Windows PowerShell, the same snippet works with `.\.venv\Scripts\python.exe -c "..."` (or `python -c "..."`).

## Check it yourself

Run the full test suite.

macOS/Linux (bash or zsh, venv active):

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

## Notes

- Supported file extensions: `.pdf`, `.docx`, `.xlsx`, `.csv`, `.eml`, `.txt`.
- Files with unsupported extensions are currently skipped during ingest.
- Use `--json` for machine-readable output when scripting checks.
- `ask --dry-run` can be used to inspect the planned prompt/trace without making a live model API call.
- The macOS/Linux commands above match the hand-test check on a fresh macOS Python 3.9 venv (including the `pip install -U pip` step). The Windows PowerShell commands were run locally on Windows 11 with Python 3.13.5.
