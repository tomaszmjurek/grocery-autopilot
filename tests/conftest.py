import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Zapisuje wynik każdej fazy w teście (item.rep_call) – używa tego fixture z zrzutem ekranu w testach live."""
    outcome = yield
    setattr(item, f"rep_{call.when}", outcome.get_result())
