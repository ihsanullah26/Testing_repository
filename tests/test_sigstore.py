import subprocess
import sys
from pathlib import Path

import pytest
from sigstore_lab import verify


def test_missing_bundle_is_unavailable():
    assert verify(b"release", None)["status"] == "unavailable"


@pytest.mark.parametrize("bundle", [b"", b"garbage", b"{}", b"[]", b'{"messageSignature":"x","verificationMaterial":{}}'])
def test_incomplete_evidence_fails(bundle):
    assert verify(b"release", bundle)["status"] == "fail"


def test_real_release_bundles():
    project = Path(__file__).resolve().parents[1]
    if not any((project / "assets/releases").glob("*/bundle.json")):
        pytest.skip("Requires the two bundles from the authorized CI signing workflow.")
    subprocess.run([sys.executable, str(project / "scripts/check-fixtures.py")], check=True)
