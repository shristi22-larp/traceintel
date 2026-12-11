"""Tests for SHA-256 integrity helpers."""
from traceintel.integrity import sha256_bytes, sha256_file

# Known SHA-256 of b"abc".
ABC = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_sha256_bytes_known_vector():
    assert sha256_bytes(b"abc") == ABC


def test_sha256_bytes_deterministic():
    assert sha256_bytes(b"evidence") == sha256_bytes(b"evidence")
    assert sha256_bytes(b"evidence") != sha256_bytes(b"evidence ")


def test_sha256_file_matches_bytes(tmp_path):
    p = tmp_path / "f.bin"
    p.write_bytes(b"abc")
    assert sha256_file(p) == ABC
