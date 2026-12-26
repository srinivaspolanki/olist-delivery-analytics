"""Build the whole project: python run_all.py

Run python src/set_password.py once first, so the scripts can reach PostgreSQL.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NOTEBOOK = ["-m", "nbconvert", "--to", "notebook", "--execute", "--inplace",
            "--ExecutePreprocessor.timeout=900", "notebooks/olist_analysis.ipynb"]
STEPS = [
    ("Download the data", ["src/download_data.py"]),
    ("Load PostgreSQL and build clean tables", ["src/load_data.py"]),
    ("Run the SQL analysis", ["src/run_sql.py"]),
    ("Run the notebook (about a minute)", NOTEBOOK),
    ("Build the web dashboard", ["src/build_dashboard.py"]),
    ("Export the Power BI tables", ["src/export_powerbi.py"]),
]

if __name__ == "__main__":
    for number, (title, command) in enumerate(STEPS, 1):
        print(f"\n=== {number}/{len(STEPS)} {title} ===", flush=True)
        subprocess.run([sys.executable, *command], cwd=ROOT, check=True)
    print("\nDone. Open dashboard/index.html in your browser.")
