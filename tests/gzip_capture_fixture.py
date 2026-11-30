"""Create a synthetic future record without enabling a production writer."""

import gzip
import json
from pathlib import Path

from election_guide.evidence.models import evidence_fingerprint


def gzip_copy(manifest_path: Path, official: Path) -> Path:
    record = json.loads(manifest_path.read_bytes())
    original = official / record["storage_reference"]
    record["storage_reference"] += ".gz"
    (official / record["storage_reference"]).write_bytes(
        gzip.compress(original.read_bytes(), mtime=0)
    )
    payload = {key: value for key, value in record.items() if key not in {"id", "availability"}}
    record["id"] = record["id"].rsplit("-", 1)[0] + "-" + evidence_fingerprint(payload)[:12]
    path = manifest_path.with_name(record["id"] + ".json")
    path.write_text(json.dumps(record))
    return path
