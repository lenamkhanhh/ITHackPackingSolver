"""OpenSSL sealing, safe tar packing/unpacking, key discovery, and secret redaction."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
from typing import Iterable

from .config import EncryptionConfig, OrchestratorConfig

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class CryptoError(RuntimeError):
    """Raised when encryption, decryption, key loading, or safe extraction fails."""


def hidden_subprocess_kwargs() -> dict[str, int]:
    """Prevent flashing console windows on Windows child processes."""
    if os.name == "nt":
        return {"creationflags": CREATE_NO_WINDOW}
    return {}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def redact_secrets(text: str, secrets: Iterable[str]) -> str:
    """Scrub any known secret strings from logs or error messages."""
    redacted = text
    for secret in secrets:
        if secret and len(secret) >= 4:
            redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


@dataclass(frozen=True)
class KeyMaterial:
    """Resolved artifact key held in memory only (repr never exposes value)."""

    source: str
    value: str

    def __repr__(self) -> str:
        return f"KeyMaterial(source={self.source!r}, value='[REDACTED]')"


def _discover_git_common_dir(start_dir: Path) -> Path | None:
    if not shutil.which("git"):
        return None
    proc = subprocess.run(
        ["git", "-C", str(start_dir), "rev-parse", "--git-common-dir"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        **hidden_subprocess_kwargs(),
    )
    if proc.returncode != 0:
        return None
    raw = proc.stdout.strip()
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_absolute() else (start_dir / p).resolve()


def resolve_key_material(config: OrchestratorConfig) -> KeyMaterial:
    """Resolve the encryption key without ever printing or writing its content."""
    enc = config.encryption

    env_val = os.environ.get(enc.key_env, "").strip()
    if env_val:
        return KeyMaterial(source=f"env:{enc.key_env}", value=env_val)

    env_file = os.environ.get(enc.key_file_env, "").strip()
    if env_file:
        p = Path(env_file).expanduser().resolve()
        if not p.is_file():
            raise CryptoError(f"Key file referenced by {enc.key_file_env} does not exist: {p}")
        val = p.read_text(encoding="utf-8").strip()
        if not val:
            raise CryptoError(f"Key file referenced by {enc.key_file_env} is empty: {p}")
        return KeyMaterial(source=f"env_file:{enc.key_file_env}", value=val)

    if enc.key_file:
        p = config.resolve_path(enc.key_file)
        if not p.is_file():
            raise CryptoError(f"Configured encryption.key_file does not exist: {p}")
        val = p.read_text(encoding="utf-8").strip()
        if not val:
            raise CryptoError(f"Configured encryption.key_file is empty: {p}")
        return KeyMaterial(source=f"file:{p.name}", value=val)

    if enc.auto_discover_git_key:
        for probe_dir in (config.base_dir, Path.cwd()):
            common_dir = _discover_git_common_dir(probe_dir)
            if common_dir:
                candidate = common_dir / enc.git_key_filename
                if candidate.is_file():
                    val = candidate.read_text(encoding="utf-8").strip()
                    if val:
                        return KeyMaterial(
                            source=f"git-common-dir:{enc.git_key_filename}",
                            value=val,
                        )

    raise CryptoError(
        f"Artifact encryption key not found. Set env {enc.key_env}, set env {enc.key_file_env}, "
        f"configure encryption.key_file in a local override, or place {enc.git_key_filename} "
        "in the repository git common directory."
    )


def openssl_crypt(
    payload: bytes,
    key: KeyMaterial,
    enc: EncryptionConfig,
    *,
    decrypt: bool = False,
) -> bytes:
    """Encrypt or decrypt bytes using OpenSSL PBKDF2, passing key only via env."""
    if not shutil.which(enc.openssl_bin):
        raise CryptoError(f"OpenSSL executable not found: {enc.openssl_bin}")

    cmd = [
        enc.openssl_bin,
        "enc",
        f"-{enc.cipher}",
        "-pbkdf2",
        "-iter",
        str(enc.pbkdf2_iter),
        "-pass",
        f"env:{enc.secret_name}",
    ]
    if decrypt:
        cmd.append("-d")

    child_env = dict(os.environ)
    child_env[enc.secret_name] = key.value

    proc = subprocess.run(
        cmd,
        input=payload,
        capture_output=True,
        env=child_env,
        timeout=120,
        **hidden_subprocess_kwargs(),
    )
    if proc.returncode != 0:
        err = redact_secrets(proc.stderr.decode("utf-8", errors="replace"), [key.value])
        mode = "decrypt" if decrypt else "encrypt"
        raise CryptoError(f"OpenSSL {mode} failed (exit {proc.returncode}): {err.strip()[:300]}")
    return proc.stdout


def build_tar_gz(
    files: dict[str, bytes],
    *,
    executable_paths: set[str] | None = None,
    compresslevel: int = 2,
) -> bytes:
    """Build a deterministic in-memory tar.gz archive from {rel_path: bytes}."""
    exe = executable_paths or set()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=compresslevel) as tf:
        for rel_path in sorted(files):
            norm = _normalize_archive_path(rel_path)
            raw = files[rel_path]
            ti = tarfile.TarInfo(norm)
            ti.size = len(raw)
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mode = 0o755 if (rel_path in exe or "/bin/" in norm) else 0o644
            tf.addfile(ti, io.BytesIO(raw))
    return buf.getvalue()


def seal_payload(
    files: dict[str, bytes],
    key: KeyMaterial,
    enc: EncryptionConfig,
    *,
    executable_paths: set[str] | None = None,
) -> bytes:
    """Pack tar.gz, encrypt with OpenSSL, and verify round-trip decryption."""
    raw_tar = build_tar_gz(files, executable_paths=executable_paths)
    encrypted = openssl_crypt(raw_tar, key, enc, decrypt=False)
    verified = openssl_crypt(encrypted, key, enc, decrypt=True)
    if verified != raw_tar:
        raise CryptoError("Round-trip encryption verification failed")
    return encrypted


def safe_extract_out_tar_gz(tar_gz_bytes: bytes, dest_dir: Path) -> dict[str, str]:
    """Safely extract `out/...` files from decrypted result.enc into dest_dir.

    Prevents path traversal, absolute paths, and symlink/special-file extraction.
    Returns {relative_posix_path: sha256_hex} for all extracted regular files.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    resolved_root = dest_dir.resolve()
    extracted_hashes: dict[str, str] = {}

    with tarfile.open(fileobj=io.BytesIO(tar_gz_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise CryptoError(f"Refusing non-regular archive member: {member.name!r}")
            raw_path = Path(member.name)
            if raw_path.is_absolute() or ".." in raw_path.parts:
                raise CryptoError(f"Unsafe archive member path: {member.name!r}")
            parts = raw_path.parts
            if not parts or parts[0] != "out":
                raise CryptoError(
                    f"Archive member outside expected 'out/' prefix: {member.name!r}"
                )
            rel = Path(*parts[1:])
            if not rel.parts:
                continue
            target = (resolved_root / rel).resolve()
            if not target.is_relative_to(resolved_root):
                raise CryptoError(f"Path traversal blocked for archive member: {member.name!r}")
            file_obj = tf.extractfile(member)
            if file_obj is None:
                raise CryptoError(f"Unable to read archive member: {member.name!r}")
            content = file_obj.read()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            extracted_hashes[rel.as_posix()] = sha256_bytes(content)

    return extracted_hashes


def _normalize_archive_path(path_str: str) -> str:
    norm = path_str.replace("\\", "/").lstrip("/")
    p = Path(norm)
    if not norm or p.is_absolute() or ".." in p.parts:
        raise CryptoError(f"Unsafe payload archive path: {path_str!r}")
    return norm
