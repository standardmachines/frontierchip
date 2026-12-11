"""Check Caliptra's published P-384 hardware vectors independently with OpenSSL."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import subprocess
import tempfile
from pathlib import Path

REVISION = "49370266d12cb0c4a8f71b3a0ff7e54ba7d4866e"
VECTOR_PATH = "src/ecc/tb/test_vectors/ecc_drbg_mbedtls.hex"
VECTOR_BLOB = "0349363e84087c99dc10cd18f9361d6a4b2f52ad"
SECP384R1 = bytes.fromhex("06052b81040022")
EC_PUBLIC_KEY = bytes.fromhex("06072a8648ce3d0201")
ORDER = int(
    "ffffffffffffffffffffffffffffffffffffffffffffffff"
    "c7634d81f4372ddf581a0db248b0a77aecec196accc52973",
    16,
)


def der(tag: int, value: bytes) -> bytes:
    n = len(value)
    if n < 128:
        size = bytes([n])
    else:
        raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
        size = bytes([0x80 | len(raw)]) + raw
    return bytes([tag]) + size + value


def encoded_integer(n: int) -> bytes:
    raw = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    return der(2, (b"\0" if raw[0] & 0x80 else b"") + raw)


def private_der(scalar: int) -> bytes:
    return der(
        0x30,
        encoded_integer(1) + der(4, scalar.to_bytes(48, "big")) + der(0xA0, SECP384R1),
    )


def public_der(x: int, y: int) -> bytes:
    point = b"\x04" + x.to_bytes(48, "big") + y.to_bytes(48, "big")
    return der(0x30, der(0x30, EC_PUBLIC_KEY + SECP384R1) + der(3, b"\x00" + point))


def drbg_scalar(first: int, second: int) -> int:
    """Sample a valid P-384 scalar from Caliptra's two 384-bit SHA-384 HMAC-DRBG inputs."""
    seed = first.to_bytes(48, "big") + second.to_bytes(48, "big")
    key, value = bytes(48), bytes([1]) * 48
    for separator in (b"\0", b"\1"):
        key = hmac.digest(key, value + separator + seed, "sha384")
        value = hmac.digest(key, value, "sha384")
    while True:
        value = hmac.digest(key, value, "sha384")
        candidate = int.from_bytes(value, "big")
        if 0 < candidate < ORDER:
            return candidate
        key = hmac.digest(key, value + b"\0", "sha384")
        value = hmac.digest(key, value, "sha384")


def coordinates(scalar: int, openssl: str = "openssl") -> tuple[int, int]:
    generated = subprocess.check_output(
        [openssl, "pkey", "-inform", "DER", "-pubout", "-outform", "DER"],
        input=private_der(scalar),
    )
    x, y = (
        int.from_bytes(generated[-96:-48], "big"),
        int.from_bytes(generated[-48:], "big"),
    )
    if generated != public_der(x, y):
        raise ValueError("unexpected OpenSSL P-384 public key encoding")
    return x, y


def signature(scalar: int, message: int, openssl: str = "openssl") -> tuple[int, int]:
    """Compute Caliptra's deterministic ECDSA result for a SHA-384 message digest."""
    nonce = drbg_scalar(scalar, message % ORDER)
    x, _ = coordinates(nonce, openssl)
    r = x % ORDER
    s = pow(nonce, -1, ORDER) * (message + r * scalar) % ORDER
    if not r or not s:
        raise ValueError("invalid deterministic P-384 signature")
    return r, s


def check(vectors: bytes, openssl: str = "openssl") -> dict:
    lines = vectors.splitlines()
    if not lines or len(lines) % 12:
        raise ValueError("invalid hardware vector framing")
    for i, line in enumerate(lines):
        if i % 12 == 11:
            if line != str(i // 12).encode():
                raise ValueError("unexpected hardware vector index")
        elif not re.fullmatch(rb"[0-9A-Fa-f]{96}", line):
            raise ValueError("expected a 384-bit hardware vector field")
    words = [int(s, 16) for s in lines]
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        data, pub, sig = work / "digest", work / "pub.der", work / "signature.der"
        for case in range(len(words) // 12):
            message, scalar, x, y, seed, nonce, r, s, _, other_scalar, shared, _ = (
                words[12 * case : 12 * (case + 1)]
            )
            data.write_bytes(message.to_bytes(48, "big"))
            key = private_der(scalar)
            if drbg_scalar(seed, nonce) != scalar:
                raise ValueError(
                    f"P-384 seed and nonce do not derive the scalar at vector {case}"
                )
            generated = subprocess.check_output(
                [openssl, "pkey", "-inform", "DER", "-pubout", "-outform", "DER"],
                input=key,
            )
            if generated != public_der(x, y):
                raise ValueError(f"P-384 public key mismatch at vector {case}")
            pub.write_bytes(generated)
            sig.write_bytes(der(0x30, encoded_integer(r) + encoded_integer(s)))
            verify = [
                openssl,
                "pkeyutl",
                "-verify",
                "-pubin",
                "-inkey",
                pub,
                "-keyform",
                "DER",
                "-pkeyopt",
                "digest:sha384",
                "-in",
                data,
                "-sigfile",
                sig,
            ]
            subprocess.run(verify, check=True, capture_output=True)
            if signature(scalar, message, openssl) != (r, s):
                raise ValueError(
                    f"P-384 deterministic signature mismatch at vector {case}"
                )
            sig.write_bytes(der(0x30, encoded_integer(r) + encoded_integer(s ^ 1)))
            if subprocess.run(verify, capture_output=True).returncode != 1:
                raise ValueError(
                    f"mutated signature unexpectedly verified for vector {case}"
                )
            sig.write_bytes(der(0x30, encoded_integer(r) + encoded_integer(s)))
            data.write_bytes((message ^ 1).to_bytes(48, "big"))
            if subprocess.run(verify, capture_output=True).returncode != 1:
                raise ValueError(
                    f"mutated digest unexpectedly verified for vector {case}"
                )
            other = work / "peer.der"
            other.write_bytes(private_der(other_scalar))
            secret = subprocess.check_output(
                [
                    openssl,
                    "pkeyutl",
                    "-derive",
                    "-inkey",
                    other,
                    "-keyform",
                    "DER",
                    "-peerkey",
                    pub,
                    "-peerform",
                    "DER",
                ]
            )
            if secret != shared.to_bytes(48, "big"):
                raise ValueError(f"P-384 ECDH mismatch at vector {case}")
    count = len(words) // 12
    return dict(
        vectors=count,
        derived_private_scalars=count,
        reproduced_signatures=count,
        public_keys=count,
        signatures=count,
        rejected_digest_changes=count,
        rejected_signature_changes=count,
        ecdh_secrets=count,
        vector_sha256=hashlib.sha256(vectors).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    data = subprocess.check_output(
        ["git", "-C", args.checkout, "show", f"{REVISION}:{VECTOR_PATH}"]
    )
    if (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        != VECTOR_BLOB
    ):
        raise ValueError("Caliptra vector source hash mismatch")
    print(json.dumps(check(data), indent=2))
