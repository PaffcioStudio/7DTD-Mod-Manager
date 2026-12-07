"""Lista aktualizacji modów przetrwa restart i nie pokazuje nieaktualnych wpisów."""
import pytest

from backend import update_results


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))


def test_results_survive_and_follow_the_installed_version():
    update_results.save({"a": ("1.0", "1.1"), "b": ("2.0", "")})
    stored = update_results.load()
    assert update_results.new_version_for(stored, "a", "1.0") == "1.1"
    assert update_results.new_version_for(stored, "a", "1.1") == ""   # już zaktualizowany
    assert update_results.new_version_for(stored, "b", "2.0") == ""


def test_failed_check_keeps_the_old_result_and_success_clears_it():
    update_results.save({"a": ("1.0", "1.1"), "b": ("2.0", "2.1")})
    update_results.save({"b": ("2.0", "")})          # "a" nie dało się sprawdzić
    assert set(update_results.load()) == {"a"}
