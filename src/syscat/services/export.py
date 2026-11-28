import csv
import json
import tempfile
from pathlib import Path


def export_session(repository, session_id: str, path: Path):
    if path.suffix.lower() not in {".csv", ".json"}:
        raise ValueError("Use a .csv or .json destination")
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".syscat-export-", delete=False
    ) as handle:
        temp = Path(handle.name)
    try:
        with temp.open("w", encoding="utf-8", newline="") as f:
            if path.suffix.lower() == ".csv":
                writer = csv.writer(f)
                writer.writerow(["timestamp_unix", "metric", "provider", "value_json"])
                for payload in repository.samples(session_id):
                    r = json.loads(payload)
                    writer.writerow(
                        [
                            r["timestamp"],
                            r["metric"],
                            r["provider"],
                            json.dumps(r["value"], ensure_ascii=False),
                        ]
                    )
            else:
                f.write("[\n")
                first = True
                for payload in repository.samples(session_id):
                    if not first:
                        f.write(",\n")
                    f.write(payload)
                    first = False
                f.write("\n]\n")
        temp.replace(path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
