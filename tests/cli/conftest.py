import pytest


@pytest.fixture(autouse=True)
def same_width_everywhere(monkeypatch: pytest.MonkeyPatch) -> None:
    """Draw the screen 100 columns wide, so a laptop and CI see the same output."""
    monkeypatch.setenv("COLUMNS", "100")


@pytest.fixture
def narrow_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    """A terminal only 30 columns wide, narrower than most error messages."""
    monkeypatch.setenv("COLUMNS", "30")
