"""Verify the meaning of each result against the independently trusted baseline."""
import pytest

from lab import Lab


@pytest.fixture
def lab(tmp_path):
    return Lab(tmp_path / "lab")


@pytest.mark.parametrize(
    "scenario,checksum,signature",
    [
        ("clean", "pass", "pass"),
        ("artifact", "fail", "fail"),
        ("checksum", "pass", "fail"),
        ("signature", None, "fail"),
        ("key", None, "fail"),
        ("replay", "pass", "pass"),
        ("compromise", None, "pass"),
    ],
)
def test_verification_scenarios(lab, scenario, checksum, signature):
    clean = lab.state()["report"]
    report = lab.scenario(scenario)["report"]
    results = report["results"]
    assert results["signature"]["status"] == signature
    # Derive the expectation even when the scenario doesn't target checksums.
    expected_hash = "pass" if report["published_hash"] == report["downloaded_hash"] else "fail"
    assert results["hash"]["status"] == expected_hash
    if checksum:
        assert expected_hash == checksum
    assert report["trusted_key"] == clean["trusted_key"]
    if scenario == "key":
        assert report["advertised_key"] != clean["trusted_key"]
    if scenario != "clean":
        assert report["downloaded_hash"] != clean["downloaded_hash"]
    if scenario == "replay":
        assert results["freshness"]["status"] == "fail"
    for key in ("hash", "signature", "sigstore", "freshness"):
        assert results[key]["detail"]


def test_repeated_scenarios_and_reset(lab):
    initial = lab.state()["report"]
    substituted = lab.scenario("key")["report"]
    repeated = lab.verify()["report"]
    assert repeated["trusted_key"] == substituted["trusted_key"]
    assert repeated["results"]["signature"]["status"] == "fail"
    clean = lab.reset()["report"]
    assert clean["downloaded_hash"] == initial["downloaded_hash"]
    assert clean["trusted_key"] == initial["trusted_key"]
    assert clean["advertised_key"] == initial["advertised_key"]
    assert clean["results"]["signature"]["status"] == "pass"


def test_alternate_key_can_validate_its_own_signature_but_cannot_change_pin(lab):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    report = lab.scenario("key")["report"]
    _, key_bytes = lab.download("key")
    _, signature = lab.download("signature")
    _, data = lab.download("artifact")
    Ed25519PublicKey.from_public_bytes(key_bytes).verify(signature, data)
    assert report["results"]["signature"]["status"] == "fail"


def test_reopen_preserves_independent_trust_and_scenario(tmp_path):
    initial = Lab(tmp_path)
    state = initial.scenario("key")
    restored = Lab(tmp_path)
    assert restored.state() == state
    assert restored.verify()["report"]["trusted_key"] == state["report"]["trusted_key"]
