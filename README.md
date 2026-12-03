# Software Trust & Integrity Verification Lab

A single-presenter software supply-chain lab for Linux. Serve the same download to three verifiers, change what the distribution server publishes, and inspect which security assumptions still hold. All sample applications are small, downloadable Python greetings. The lab only reads their bytes.

## Install and start

Use Python 3.11 or newer, a browser, and a writable local data directory. Run these commands from the checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The first request creates two local Ed25519 keys and publishes version 2.0. Use one server worker. Set `LAB_DATA_DIR` before startup to change the private SQLite directory (default `.lab/`). Dependencies for running without development tools are in requirements.txt. For level 3, install the pinned Cosign executable, prepare the public trust material, configure the expected signer, and import the two genuine CI bundles following [Sigstore setup](scripts/README.md). Select **Reset lab** after importing them.

## Ten-minute demonstration

| Time | Presenter action | Evidence to discuss |
|---|---|---|
| 0–1 min | Open the lab and start the guided demo. Inspect the original release and download the artifact. | SHA-256 identifies the bytes. The registered key identifies the classroom signer. |
| 1–3 min | Apply artifact replacement, then artifact plus checksum replacement. | Compare original, downloaded and published digests. The second checksum passes for the changed bytes. |
| 3–5 min | Apply the substitute-signature and substitute-public-key scenarios. | The independent fingerprint stays fixed. Neither new signature authenticates the substitute as the developer's release. |
| 5–7 min | Restore the clean release with prepared bundles. Expand transparency evidence. Then replay version 1.0. | Inspect the certificate identity, issuer, tree size, root, and checkpoint. The older authentic release can pass all three levels and fail the release policy. |
| 7–8 min | Apply compromised key. | The developer signature verifies the alternate greeting. This operation grants no authority over the separate CI identity. |
| 8–10 min | Open Merkle explorer. Choose a leaf, examine its siblings, and change the selected entry. | The unchanged proof reconstructs a different root after the edit. Explain why inclusion in one tree does not establish append-only growth between two checkpoints. |

**Run verification** recalculates the evidence. Each scenario starts from the appropriate developer release independently. **Reset lab** republishes 2.0 and clears prior activity while preserving the key pin. **Verify a local file** compares a nonempty upload up to 2 MiB with the current distribution metadata. Downloaded artifacts and uploads never execute. Live signing requires public-signing consent, network access, interactive authentication and separate live identity settings. It signs the built-in release 2.0 and returns a bundle.

## Technology and layout

FastAPI routes call a Python verification engine backed by hashlib, cryptography and SQLite. Jinja2 serves the local interface. Browser JavaScript handles comparisons and computes the educational tree. Cosign separately verifies Sigstore evidence. See [architecture and trust boundaries](ARCHITECTURE.md).

| Location | Responsibility |
|---|---|
| app.py / lab.py | HTTP interface, distribution state, release policy, hashing, Ed25519 and verification reports |
| sigstore_lab.py / scripts / .github/workflows | Real keyless signing, CI preparation and bundle checks |
| assets/releases / assets/alternate.py | Two original releases and the harmless replacement |
| templates / static | Presenter interface, styling, guided mode, Merkle explorer |
| tests | Automated engine, HTTP and Sigstore checks |

## API and tests

The machine-readable API schema is available at **/openapi.json**. POST requests from other browser origins are rejected.

| Method and path | Input or output |
|---|---|
| GET /api/state | Current scenario, latest verification report, available downloads and recent history |
| POST /api/scenarios/{id} | Apply clean, artifact, checksum, signature, key, replay or compromise and return verified state |
| POST /api/verify | Recheck published bytes and record an event |
| POST /api/reset | Restore the initial distribution |
| GET /download/{item} | Attachment for artifact, checksum, signature, key or available bundle |
| POST /api/upload | Multipart field file, returns verification report against current evidence |
| POST /api/live-sign | Start interactive public signing of built-in release, return verified bundle or diagnostic |

Run `python -m pytest -q`. To include the browser walkthrough on Linux, run `python -m playwright install chromium` and then `LAB_BROWSER_TEST=1 python -m pytest -q`. For real Sigstore acceptance use the fixture check documented in [Sigstore setup](scripts/README.md). A skipped fixture or browser test means that specific demonstration still needs verification in its target environment.

## Security considerations and limitations

The attack simulator selects harmless local distribution states. Key compromise is modeled by invoking the classroom signer. The private keys are stored in the local private database and never offered for download. Keep the lab on loopback and protect its workspace and OS account. An operator with filesystem access can modify both trust and distribution data. The lab separates the roles logically within one process.

The release policy compares bytes with a locally known current version. Real deployments need a maintained update and revocation policy. A valid signature says who signed the bytes under the configured trust policy. It gives no assurance about software safety. An inclusion proof supplies audit evidence for one signing event. Auditors must independently monitor checkpoints to detect inconsistent log views over time.

The initial checkout includes the workflow and release bytes. Genuine bundles require an authorized CI run in the selected repository. An absent bundle, executable or trust configuration is displayed as unavailable. Optional future extensions include historical checkpoint monitoring and authenticated multi-student sessions.

Read the [beginner walkthrough](OVERVIEW.md), [contributor guide](CONTRIBUTING.md), and [development journal](progress.md). Technical references include [Python hashlib](https://docs.python.org/3/library/hashlib.html), [Ed25519](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/), [Sigstore documentation](https://docs.sigstore.dev/), and [RFC 6962 Merkle trees](https://www.rfc-editor.org/rfc/rfc6962).
