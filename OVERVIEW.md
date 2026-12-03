# Who made this download?

Suppose a lecturer gives you a program that prints a greeting. Someone changes the copy on the lecturer’s download site. How could you tell?

## Follow a release

1. The **developer** supplies a file. A file is a sequence of bytes. Even one changed character changes the input to every check.
2. The **distribution server** publishes the file and some evidence. In this lab it is a local record you can change with a scenario button. A compromised server means the person controlling what you download can also control the accompanying evidence.
3. The **verifier** reads the download and performs three checks. The comparison cards report each result independently.
4. You inspect the evidence, switch scenarios, and run the checks again. Reset returns to the current developer release. The activity page records classroom operations.

## Three checks

**Checksum.** SHA-256 turns a file into a 64-character hexadecimal digest. Recomputing it can reveal an accidental change during download. Someone who changes the website can also compute the correct digest for their replacement. Both values match, even though someone else supplied the file.

**Digital signature.** A key pair has a private part for signing and a public part for checking. Imagine receiving a known sample of the lecturer’s official seal through a separate channel. The verifier uses its own trusted copy of the public key. A signature made with a different private key fails. The fingerprint shown in the lab is a short way to identify which public key you have, using its SHA-256 digest.

**Sigstore.** In the public signing workflow, a signer authenticates. Fulcio issues a short-lived certificate linking that identity to a public key. Cosign signs the file and collects evidence, including a record in Rekor, a publicly auditable log. Later, Cosign can use the preserved bundle and independent trust material to check the download. The expected identity and identity provider must match. A person can sign a bad release with their own legitimate credentials. The log provides evidence for investigating that event.

## Six changes to try

| Change | What to look for |
|---|---|
| Replace the greeting only | Its bytes no longer match the published checksum or original signatures. |
| Replace greeting and checksum | The checksum passes. Who controlled the website when you downloaded it? |
| Supply a different signer’s signature | It is a genuine signature by the alternate signer. Verification against the developer key fails. |
| Advertise the alternate public key too | Compare advertised and pinned fingerprints. The verifier still uses the independently registered key. |
| Serve the previous release | Genuine old evidence can pass. The separate version policy rejects the older bytes. |
| Use the developer signing key on altered bytes | The Level 2 signature passes. The separate Sigstore identity and the original bundle still refer to a different signing process. |

## How one entry can prove inclusion

Imagine a book of signing receipts. To check a receipt efficiently, a Merkle tree groups entries in pairs and hashes them, repeating until one hash remains.

```text
                  root
               /        \
            H(A,B)     H(C,D)
            /   \       /  \
           A     B     C    D
```

A through D represent hashed entries. To check A, you need B on the right, then H(C,D) on the right. Rebuild the two parent hashes and compare your result with the known root. Those sibling hashes and their positions form an **inclusion proof**. In the explorer, click another leaf and see which siblings change. Toggle the changed entry to break the equality.

A signed checkpoint lets a verifier authenticate the log’s statement of its root and size. A consistency proof addresses a different question: did a later tree preserve the whole earlier sequence while adding entries? The teaching tree uses your browser’s hash function. The transparency card calls the real Cosign verifier.

## Read the screen

**Pass** means the specific check verified. **Fail** means the supplied bytes or evidence failed its requirements. **Unavailable** means a required input or tool is absent. **Error** means the verifier could not finish. Inspect each card individually. For example, the checksum can pass and the independently trusted signature can fail on the very same file.
