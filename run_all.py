"""Every result in the write-up, from one command. No GPU, about a minute.

  python run_all.py

Scores Patram's saved readings and runs the attack tests. To read the pages again with Patram on a GPU,
add --live bf16 to any evaluation below, for example: python evaluate.py --split fresh --live bf16
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stwin import brands

HERE = Path(__file__).parent
JOBS = [("Second test set: 69 photos labelled before Patram read them", ["evaluate.py", "--split", "fresh"]),
        ("The same photos at 4-bit", ["evaluate.py", "--split", "fresh", "--precision", "4bit"]),
        ("First test set: 38 photos", ["evaluate.py", "--split", "test"]),
        ("35 of the photos made to look like quick phone photos", ["evaluate.py", "--phone"]),
        ("Printed prescriptions", ["evaluate_prescriptions.py"]),
        ("Prescriptions in handwriting-style fonts, phone-photo look", ["evaluate_prescriptions.py", "--hard"]),
        ("Protein labels", ["evaluate_foods.py"]),
        ("Food packs, front against back", ["evaluate_claims.py"]),
        ("Everyday packs: biscuits, a drink, namkeen and cookies", ["evaluate_claims.py", "--everyday"]),
        ("Public benchmark: real handwritten medicine names", ["benchmark_handwriting.py"]),
        ("How each past version of our checks scored", ["scripts/replay_versions.py"]),
        ("Public benchmark: CORD v2 receipts", ["benchmark_cord.py"]),
        ("Attack test: the matcher", ["scripts/stress_match.py"]),
        ("Attack test: the reader", ["scripts/stress_reader.py"]),
        ("What real brands could save", ["scripts/savings.py"])]


def run(job):
    return subprocess.run([sys.executable, *job[1]], cwd=HERE, capture_output=True, text=True, encoding="utf-8")


def main():
    brands.load()                                      # builds the brand table once, before anything runs side by side
    failed = []
    with ThreadPoolExecutor(4) as pool:
        for (title, command), r in zip(JOBS, pool.map(run, JOBS)):
            print(f"\n=== {title}\n    python {' '.join(command)}\n{r.stdout.strip()}", flush=True)
            if r.returncode:
                failed.append(title)
                print(f"FAILED: {r.stderr.strip()[-400:]}")
    print(f"\n{len(JOBS) - len(failed)} of {len(JOBS)} finished" + (f". Failed: {'; '.join(failed)}" if failed else ""))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
