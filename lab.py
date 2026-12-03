"""Single-presenter verification lab. Distribution records and trust inputs are distinct."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

import sigstore_lab

ASSETS = Path(__file__).resolve().parent / "assets"
MAX_UPLOAD = 2 * 1024 * 1024
SCENARIOS = {
    "clean": ("Original release", "Publish the current developer release.", "Establish the reference result.", [], "The verifier knows the developer key independently.", "Keep the trust record separate from the download site."),
    "artifact": ("Replace artifact only", "Serve an alternate greeting with the original metadata.", "Distribute different bytes.", ["artifact"], "The advertised digest still describes the original release.", "Compare downloaded bytes against authenticated metadata."),
    "checksum": ("Replace artifact and checksum", "Serve alternate bytes and their matching digest.", "Make the same-site checksum comparison pass.", ["artifact", "checksum"], "Whoever controls the website controls the advertised checksum.", "Require an independently trusted signature."),
    "signature": ("Substitute a signature", "Sign the alternate greeting with a different lab key.", "Pass as the developer.", ["artifact", "signature"], "Verification uses the registered developer key.", "Pin the verification key outside the distribution channel."),
    "key": ("Substitute the public key", "Also advertise the alternate signer's public key.", "Change which identity the verifier trusts.", ["artifact", "signature", "key"], "A downloaded key cannot change the independent pin.", "Register and rotate keys through an authenticated channel."),
    "replay": ("Replay release 1.0", "Serve a complete, previously published release.", "Present a genuine older release as current.", ["artifact", "checksum", "signature", "bundle when available"], "Authenticity and inclusion checks do not enforce a minimum version.", "Enforce a separately trusted release or freshness policy."),
    "compromise": ("Use a compromised signing key", "The lab's developer signer signs the alternate greeting.", "Distribute altered bytes bearing a valid developer signature.", ["artifact", "checksum", "signature"], "Possession of the Level 2 key authorizes signatures under that key alone.", "Protect signing keys, rotate compromised keys, and audit signing activity."),
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def result(status, detail, **evidence):
    return dict(status=status, detail=detail, evidence=evidence)

class Lab:
    def __init__(self, root: Path):
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = root / "lab.sqlite3"
        self.db.touch(mode=0o600, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS keys (name TEXT PRIMARY KEY, secret BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS trusted_keys (identity TEXT PRIMARY KEY, public BLOB NOT NULL);
                CREATE TABLE IF NOT EXISTS distribution (id INTEGER PRIMARY KEY, scenario TEXT, artifact BLOB, checksum TEXT, signature BLOB, key BLOB, bundle BLOB, report TEXT);
                CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, date TEXT, scenario TEXT, action TEXT);
            """)
            db.execute("BEGIN IMMEDIATE")
            for name in ("developer", "alternate"):
                db.execute("INSERT OR IGNORE INTO keys VALUES (?,?)", (name, Ed25519PrivateKey.generate().private_bytes_raw()))
            db.execute("INSERT OR IGNORE INTO trusted_keys VALUES (?, ?)",
                       ("developer", self.signer(db, "developer").public_key().public_bytes_raw()))
            if not db.execute("SELECT id FROM distribution").fetchone():
                self.publish(db, "clean")

    def connect(self):
        db = sqlite3.connect(self.db, timeout=40)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def signer(db, name):
        return Ed25519PrivateKey.from_private_bytes(db.execute("SELECT secret FROM keys WHERE name=?", (name,)).fetchone()[0])

    def publish(self, db, scenario):
        version = "1.0" if scenario == "replay" else "2.0"
        release = ASSETS / "releases" / version
        source = (release / "hello.py").read_bytes()
        data = source if scenario in ("replay", "clean") else (ASSETS / "alternate.py").read_bytes()
        developer = self.signer(db, "developer")
        alternate = self.signer(db, "alternate")
        signer = alternate if scenario in ("signature", "key") else developer
        signed = data if scenario in ("signature", "key", "compromise") else source
        key = alternate if scenario == "key" else developer
        checksum = digest(data if scenario in ("checksum", "compromise") else source)
        bundle = release / "bundle.json"
        db.execute("INSERT OR REPLACE INTO distribution VALUES (1,?,?,?,?,?,?,NULL)", (
            scenario, data, checksum, signer.sign(signed), key.public_key().public_bytes_raw(),
            bundle.read_bytes() if bundle.is_file() else None))
        self.record(db, "publish")

    def inspect(self, db, row, data, name):
        scenario = row["scenario"]
        title, desc, objective, modified, assumption, defense = SCENARIOS[scenario]
        current = (ASSETS / "releases/2.0/hello.py").read_bytes()
        old = (ASSETS / "releases/1.0/hello.py").read_bytes()
        version = "2.0" if data == current else "1.0" if data == old else "unrecognized"
        calculated = digest(data)
        pin = db.execute("SELECT public FROM trusted_keys WHERE identity='developer'").fetchone()[0]
        trusted = Ed25519PublicKey.from_public_bytes(pin)
        hash_ok = calculated == row["checksum"]
        try:
            trusted.verify(row["signature"], data)
            signature = result("pass", "The independent developer key verified these exact bytes.", signer="Lab developer")
        except InvalidSignature:
            signature = result("fail", "The downloaded signature does not verify under the registered developer key.")
        transparency = sigstore_lab.verify(data, row["bundle"])
        return dict(scenario=scenario, title=title, description=desc, objective=objective,
                    modified=modified, assumption=assumption, defense=defense,
                    initial_state="Current developer release 2.0 with its original metadata.",
                    artifact_name=name, original_name="hello.py", original_hash=digest(current), downloaded_hash=calculated,
                    published_hash=row["checksum"], trusted_key=digest(trusted.public_bytes_raw()),
                    advertised_key=digest(row["key"]), version=version, developer="Lab developer",
                    results=dict(hash=result("pass" if hash_ok else "fail",
                        "The bytes match the website checksum. Authorship is unknown." if hash_ok else "The bytes differ from the advertised checksum."),
                        signature=signature, sigstore=result(transparency["status"], transparency.get("explanation",transparency.get("detail","")), **transparency.get("evidence",{})),
                        freshness=result("pass" if version=="2.0" else "fail",
                            f"Independent classroom release policy requires the known 2.0 bytes. Identified release: {version}.")))

    def record(self, db, action):
        row = db.execute("SELECT * FROM distribution").fetchone()
        report = self.inspect(db, row, row["artifact"], "hello.py")
        db.execute("UPDATE distribution SET report=?", (json.dumps(report),))
        db.execute("INSERT INTO history(date,scenario,action) VALUES(?,?,?)", (datetime.now(timezone.utc).isoformat(timespec="seconds"),row["scenario"],action))

    def snapshot(self, db):
        row = db.execute("SELECT scenario,report,bundle IS NOT NULL AS bundled FROM distribution").fetchone()
        history = [dict(r) for r in db.execute("SELECT *, date AS timestamp FROM history ORDER BY id DESC LIMIT 50")]
        artifacts = ["artifact","checksum","signature","key"] + (["bundle"] if row["bundled"] else [])
        return dict(scenario=row["scenario"], report=json.loads(row["report"]), history=history, artifacts=artifacts)

    def state(self):
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            return self.snapshot(db)

    def scenario(self, id):
        if id not in SCENARIOS:
            raise KeyError(id)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.publish(db,id)
            return self.snapshot(db)

    def verify(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.record(db,"verify")
            return self.snapshot(db)

    def reset(self):
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM history")
            self.publish(db,"clean")
            return self.snapshot(db)

    def upload(self, data: bytes, name: str):
        if not 0 < len(data) <= MAX_UPLOAD:
            raise ValueError("Choose a nonempty file of at most 2 MiB.")
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM distribution").fetchone()
            return self.inspect(db,row,data,Path(name).name[:160])

    def download(self,item):
        names = dict(artifact="hello.py",checksum="hello.sha256",signature="hello.sig",key="advertised-ed25519.raw",bundle="bundle.json")
        if item not in names:
            raise KeyError(item)
        with closing(self.connect()) as db:
            value = db.execute(f"SELECT {item} FROM distribution").fetchone()[0]
        if value is None:
            raise KeyError(item)
        return names[item], value.encode() if isinstance(value,str) else value
