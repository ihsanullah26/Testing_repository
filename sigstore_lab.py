"""Verify immutable byte snapshots with Cosign and an operator-owned trust policy."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

VERSION = "v3.1.5"
CI_ISSUER = "https://token.actions.githubusercontent.com"
DEFAULT_ROOT = Path(__file__).parent / "trust" / "trusted_root.json"


def _cosign():
    binary = shutil.which(os.environ.get("LAB_COSIGN", "cosign"))
    if not binary:
        raise RuntimeError(f"Install Cosign {VERSION} to run this check.")
    try:
        version = subprocess.run(
            [binary, "version", "--json"], capture_output=True, timeout=10, check=True
        )
        actual = json.loads(version.stdout)["gitVersion"]
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError("Unable to read the installed Cosign version.") from exc
    if actual != VERSION:
        raise RuntimeError(f"This lab requires Cosign {VERSION}. Installed version: {actual}.")
    return binary


def _policy(live):
    prefix = "LAB_LIVE_" if live else "LAB_SIGSTORE_"
    identity = os.environ.get(prefix + "IDENTITY")
    issuer = os.environ.get(prefix + "ISSUER", "" if live else CI_ISSUER)
    if not identity or not issuer:
        raise RuntimeError(f"Configure the independent {prefix}IDENTITY and issuer first.")
    root = Path(os.environ.get("LAB_TRUSTED_ROOT", DEFAULT_ROOT)).resolve()
    if not root.is_file():
        raise RuntimeError("Prepare the local Sigstore trusted root using scripts/README.md.")
    return identity, issuer, root


def _inspect(bundle):
    if len(bundle) > 1_048_576:
        raise ValueError("Bundle exceeds 1 MiB.")
    doc = json.loads(bundle)
    if not isinstance(doc, dict) or not doc.get("messageSignature"):
        raise ValueError("Expected a Sigstore signed blob bundle.")
    material = doc["verificationMaterial"]
    cert = material["certificate"]["rawBytes"]
    entries = material["tlogEntries"]
    if len(entries) != 1:
        raise ValueError("This experiment requires one unambiguous Rekor entry.")
    entry = entries[0]
    proof = entry["inclusionProof"]
    checkpoint = proof["checkpoint"]["envelope"]
    if not checkpoint or not proof["rootHash"]:
        raise ValueError("Missing logged root or signed checkpoint.")
    return {
        "certificate_der_base64": cert,
        "log_id": entry["logId"]["keyId"],
        "log_index": str(proof.get("logIndex", 0)),
        "tree_size": str(proof["treeSize"]),
        "root_hash": proof["rootHash"],
        "sibling_hashes": proof.get("hashes", []),
        "signed_checkpoint": checkpoint,
    }


def verify(artifact: bytes, bundle: bytes | None, *, live=False) -> dict:
    """Accept only a validated single-entry bundle, using independently configured pins."""
    evidence = {}

    def result(status, explanation):
        return {"status": status, "explanation": explanation, "evidence": evidence}

    if bundle is None:
        return result("unavailable", "No Sigstore bundle accompanies these bytes.")
    try:
        evidence.update(_inspect(bundle))
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        return result("fail", "The bundle lacks a valid blob, certificate or Rekor inclusion proof with checkpoint.")
    try:
        identity, issuer, root = _policy(live)
        binary = _cosign()
        evidence.update(expected_identity=identity, expected_issuer=issuer)
        with TemporaryDirectory(prefix="lab-verify-") as work:
            blob = Path(work) / "artifact"
            proof = Path(work) / "bundle.json"
            blob.write_bytes(artifact)
            proof.write_bytes(bundle)
            check = subprocess.run(
                [binary, "verify-blob", "--trusted-root", str(root), "--bundle", str(proof),
                 "--certificate-identity", identity, "--certificate-oidc-issuer", issuer, str(blob)],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
            )
    except RuntimeError as exc:
        return result("unavailable", str(exc))
    except (OSError, subprocess.SubprocessError):
        return result("error", "The local Cosign verification process could not finish.")
    if check.returncode:
        diagnostic = check.stderr.decode(errors="replace")[-1600:]
        evidence["cosign_diagnostic"] = diagnostic
        if "setting trusted material" in diagnostic:
            return result("error", "Cosign could not load the configured trust material.")
        return result("fail", "Cosign rejected this artifact, signing identity, or bundle evidence.")
    evidence["verified_identity"] = identity
    evidence["verified_issuer"] = issuer
    return result("pass", "Cosign verified the bytes, certificate identity and issuer, and Rekor inclusion evidence.")


def sign_live(artifact: bytes) -> bytes:
    """Open the presenter's browser for interactive authentication; never return OIDC output."""
    _policy(True)
    binary = _cosign()
    try:
        with TemporaryDirectory(prefix="lab-sign-") as work:
            blob = Path(work) / "artifact"
            proof = Path(work) / "bundle.json"
            blob.write_bytes(artifact)
            signed = subprocess.run(
                [binary, "sign-blob", "--yes", "--oidc-disable-ambient-providers",
                 "--fulcio-auth-flow", "normal", "--bundle", str(proof), str(blob)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=180,
            )
            if signed.returncode:
                raise RuntimeError("Public signing failed. Check network connectivity, browser login and Sigstore service availability.")
            bundle = proof.read_bytes()
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Browser authentication or public signing timed out after three minutes.") from exc
    except OSError as exc:
        raise RuntimeError("Cosign could not write the signing bundle.") from exc
    result = verify(artifact, bundle, live=True)
    if result["status"] != "pass":
        raise RuntimeError("Signing completed but local verification failed. " + result["explanation"])
    return bundle
