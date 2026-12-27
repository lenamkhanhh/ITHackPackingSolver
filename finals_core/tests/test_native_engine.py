"""Choosing the native spyrrow build: used when it fits, refused when anything is off."""
from __future__ import annotations

import shutil

import pytest

from finals_core.nesting import engine_info, native_engine
from finals_core.nesting.native_engine import ENGINE, has_avx2, native_dir

pytestmark = pytest.mark.skipif(native_dir() is None, reason="no native build for this Python or processor")


@pytest.fixture
def copy(tmp_path):
    shutil.copytree(ENGINE / "wheels", tmp_path / "wheels")
    return tmp_path


def test_unpacks_once_and_is_what_the_solver_uses(copy, monkeypatch):
    first = native_dir(copy)
    assert (first / "spyrrow" / "__init__.py").is_file() and native_dir(copy) == first
    assert [p.name for p in (copy / "native").iterdir()] == [first.name]
    assert engine_info()["native"]


def test_a_changed_file_is_refused(copy):
    for wheel in (copy / "wheels").glob("*.whl"):
        wheel.write_bytes(wheel.read_bytes() + b"x")
    assert native_dir(copy) is None and not (copy / "native").exists()


def test_refused_without_avx2(copy, monkeypatch):
    monkeypatch.setattr(native_engine, "has_avx2", lambda: False)
    assert has_avx2() and native_dir(copy) is None


def test_missing_folder_is_no_error(tmp_path):
    assert native_dir(tmp_path) is None
