# Prepare a real Sigstore demonstration

## Prepare the verifier

On the Linux presenter laptop install **Cosign v3.1.5** using the official release verification procedure. The application checks the binary version before invoking it. Use `LAB_COSIGN` to select an absolute executable path if needed. [Cosign installation](https://docs.sigstore.dev/cosign/system_config/installation/)

With networking enabled, run the following from the project root. Cosign initializes its TUF client with its embedded trust anchor. The script copies the authenticated public trust material into the lab. Rerun it while online to refresh the root before a presentation. Preserve a copy of the root alongside your course materials for reproducing historical checks.

```bash
scripts/prepare-trust.sh
export LAB_SIGSTORE_IDENTITY='https://github.com/OWNER/REPO/.github/workflows/fixtures.yml@refs/heads/main'
```

Replace OWNER/REPO with your independently chosen repository. The CI issuer defaults to `https://token.actions.githubusercontent.com`. The default root path is `trust/trusted_root.json`; set `LAB_TRUSTED_ROOT` for a different operator-controlled path. Use the expected repository and branch from your course setup. Taking either the identity or the trusted root from the download under test would defeat the trust boundary.

## Prepare the release bundles once

1. Put this project's reviewed source on the main branch of a repository you control. Review the two files under `assets/releases` and the workflow before issuing a signing identity.
2. In GitHub Actions select **Sign classroom releases**, then **Run workflow** on main. This publishes two real signing events, including identity and artifact digests. Authentication uses the job's short-lived GitHub OIDC credentials. Fulcio issues certificates, Cosign signs the bytes, and the public Sigstore service records the events.
3. Wait for the offline verification step. It uses a fresh Linux network namespace and exercises positive verification, altered bytes, incorrect identity and issuer, damaged root hash, and a corrupted signed checkpoint for each release.
4. Download the successful run's **classroom-bundles** artifact. Extract its `1.0/bundle.json` and `2.0/bundle.json` into the corresponding `assets/releases` directories. Use exactly the same checkout for both Python artifacts. GitHub artifact retention is finite, so keep the bundles, source revision and root with the presentation.
5. Disconnect networking and run `python3 scripts/check-fixtures.py` from the project root with the environment above. Start the lab from the same environment. The prepared presentation requires only the local binary, artifact, bundle, root and independently configured identity.

Cosign's blob verifier consumes the modern Sigstore bundle and explicit local root. The application requires a certificate, a single Rekor entry, inclusion proof and signed checkpoint. Evidence displayed on a failed check is untrusted. Cosign makes the cryptographic decision. [Sigstore verification](https://docs.sigstore.dev/cosign/verifying/verify/)

## Live signing from the UI

Use a local graphical Linux session with a working default browser. Configure `LAB_LIVE_IDENTITY` and `LAB_LIVE_ISSUER` for the account you intend to authenticate. For example, a Google account can use its email address and `https://accounts.google.com`. Choose the values for the provider you actually use. The live policy is independent of the repository policy. Restart the lab after setting these variables.

The UI's public signing action starts an interactive browser login on the presenter machine. The signer suppresses process output to keep credentials and login URLs out of logs, allows three minutes for authentication, and verifies the resulting bundle against the live policy. The public event survives reset and also survives a subsequent local identity-policy failure. Identity-provider access, public Fulcio, Rekor, timestamp and TUF services, and the desktop browser must be available. Use the prepared bundles for the offline presentation. [Sigstore blob signing](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/)

## Interpreting failures

- **Unavailable** means a required bundle, trusted root, pinned identity, or supported Cosign installation is missing.
- **Fail** means the bundle is structurally unacceptable or Cosign rejected the verification evidence. Inspect its diagnostic and confirm that the correct release was selected.
- **Error** means the verifier could not finish or load its trust configuration.
- **Pass** means this artifact and the selected certificate identity, issuer, and log proof verified. Assess release freshness and authorized software behavior separately.
