"""What the wheel holds of the memory service beside its code."""

import zipfile
from pathlib import Path

import pytest

PROMPTS = Path("palace/core/prompts")
SOURCE = Path(__file__).resolve().parents[2] / "src" / PROMPTS


def test_the_wheel_holds_every_prompt_of_the_memory_service_as_it_is(
        built_wheel):
    """Byte for byte, since each is proved as it stands."""
    if built_wheel is None:
        pytest.skip("a wheel is built with THEOPHILUS_WHEELHOUSE alone")
    prompts = {f"{PROMPTS.as_posix()}/{path.name}": path.read_bytes()
               for path in SOURCE.iterdir()}
    assert "palace/core/prompts/extract.md" in prompts
    with zipfile.ZipFile(built_wheel) as wheel:
        held = {name: wheel.read(name) for name in wheel.namelist()
                if name.startswith(f"{PROMPTS.as_posix()}/")}
    assert held == prompts
