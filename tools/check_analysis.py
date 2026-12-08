"""Exercise the reader's CLI, including a corrupted endpoint panel and a missing external input."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "analysis" / "figure_statistics.py"


def run(args, expected_error=None):
    result = subprocess.run([sys.executable, "-B", str(ENTRY), *map(str, args)], text=True, capture_output=True)
    if expected_error is not None:
        if result.returncode == 0 or expected_error not in result.stderr:
            raise RuntimeError(f"Expected rejection containing {expected_error!r}: {result.stderr}")
        return
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--stand-ad", type=Path)
    args = parser.parse_args()
    results = {fig: run([fig]) for fig in ("2", "3", "5", "7")}
    run(["3", "--stand-ad", ROOT/'outputs/nonexistent-external-ad.csv'], "Analysis failed")
    with tempfile.TemporaryDirectory() as tmp:
        fig5 = Path(tmp) / "fig05"
        fig5.mkdir()
        source = ROOT / "paper/figures/fig05/paired_endpoints.csv"
        with source.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
        # Keep row count unchanged while replacing one stand/polarization key with another.
        rows[-1] = rows[-2]
        with (fig5 / source.name).open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows(rows)
        run(["5", "--figures", tmp], "Incomplete, unexpected or duplicate keys")
    if args.responses:
        results["2_full"] = run(["2", "--responses", args.responses])
    if args.stand_ad:
        results["3"] = run(["3", "--stand-ad", args.stand_ad])
    print(json.dumps({"analysis": results, "negative_cli_cases_passed": 2}, indent=2))


if __name__ == "__main__":
    main()

