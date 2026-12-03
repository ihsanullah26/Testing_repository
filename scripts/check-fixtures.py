"""Acceptance checks against real bundles, runnable in a network namespace."""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from sigstore_lab import verify


def expect(blob, bundle, status):
    result = verify(blob, bundle)
    if result["status"] != status:
        raise SystemExit(f"Expected {status}: {result['explanation']} {result['evidence'].get('cosign_diagnostic', '')}")


for version in ("1.0", "2.0"):
    release = PROJECT / "assets/releases" / version
    artifact = (release / "hello.py").read_bytes()
    bundle = (release / "bundle.json").read_bytes()
    expect(artifact, bundle, "pass")
    expect(artifact + b"changed", bundle, "fail")
    with patch.dict(os.environ, LAB_SIGSTORE_IDENTITY="different@example.org"):
        expect(artifact, bundle, "fail")
    with patch.dict(os.environ, LAB_SIGSTORE_ISSUER="https://different.example.org"):
        expect(artifact, bundle, "fail")
    damaged = json.loads(bundle)
    proof = damaged["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]
    proof["rootHash"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    expect(artifact, json.dumps(damaged).encode(), "fail")
    damaged = json.loads(bundle)
    proof = damaged["verificationMaterial"]["tlogEntries"][0]["inclusionProof"]
    checkpoint = proof["checkpoint"]["envelope"].splitlines()
    # Signed-note line 3 is the base64 Merkle root covered by the log signature.
    checkpoint[2] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    proof["checkpoint"]["envelope"] = "\n".join(checkpoint) + "\n"
    expect(artifact, json.dumps(damaged).encode(), "fail")
    print(f"Verified {version} and rejected all five modified cases.")
