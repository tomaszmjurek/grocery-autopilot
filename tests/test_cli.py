from zakupy.cli import parse_args


def test_args_default():
    args = parse_args([])
    assert (args.login, args.dry_run) == (False, False)


def test_args_flags():
    args = parse_args(["--dry-run", "--login"])
    assert (args.login, args.dry_run) == (True, True)


def test_browser_module_imports():
    # moduł z Playwrightem ładowany w cli.main() dopiero po walidacji – sprawdzamy, że w ogóle się importuje
    import zakupy.auchan  # noqa: F401
