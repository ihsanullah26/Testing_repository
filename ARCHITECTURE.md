# Architecture

```mermaid
flowchart LR
    Presenter --> Browser --> FastAPI
    FastAPI --> Lab
    Originals[Original release bytes] --> Lab
    Keys[Private local signer and registered key] --> Lab
    Lab --> Distribution[Transactional distribution snapshot]
    Distribution --> Checks[SHA-256 and Ed25519]
    Distribution --> Cosign
    Policy[Pinned issuer, identity and root] --> Cosign
    Checks --> Report
    Cosign --> Report
    Report --> Browser
    CI[Release workflow] --> Fulcio
    CI --> Rekor
    CI --> Bundles[Preserved bundles]
    Bundles --> Distribution
```

The developer module reads the local releases and signs using Ed25519. The distribution module publishes one complete snapshot. The scenario module constructs replacement snapshots from named presets. The verifier checks the snapshot inside the same transaction and stores its report. SQLite serializes changes so competing scenario requests cannot publish half a release. Downloads read the current committed state. History records publication and verification activity. Uploads return a one-off report.

## Trust boundaries

The simulated distributor can change the file, checksum, detached signature, advertised public key and bundle. Its API has no operation to change the independently registered verifier key, original release bytes, or expected CI certificate identity. The compromise preset requests a real developer signature through lab code. The simulation does not extract the private key. The verifier hashes raw public key bytes for the fingerprints.

Level 3 uses a separate keyless signer. CI identity comes from the repository workflow. Live signing uses the presenter’s separately configured identity. A verifier checks the blob and bundle against local trust material and exact identity and issuer. The report exposes the proof and checkpoint for inspection. The bundle is public evidence. Its own untrusted contents cannot select the expected signer.

The educational Merkle tree runs locally in the browser. Freshness uses known release bytes. Neither mechanism can manufacture a successful Cosign result. The lab assumes the OS, application, local trust configuration, and cryptographic tools are under presenter control.
