from ig_oas.backtest import evaluate as E


def test_once_only_check_guards_the_test_section(tmp_path):
    default, other, hdr = tmp_path / "09_six_month.md", tmp_path / "other.md", "## Second look, 2020 to latest (scored once)"
    assert E.once_only_check("dev", default, default, hdr) is None  # nothing written yet
    default.write_text("# report\n\n" + hdr + "\n", encoding="utf-8")
    assert "once-only" in E.once_only_check("dev", default, default, hdr)  # dev must not overwrite the test section
    assert E.once_only_check("dev", other, default, hdr) is None  # a rerun goes to another name
    assert "no other report name" in E.once_only_check("test", other, default, hdr)  # test mode never takes another name
    assert "already exists" in E.once_only_check("test", default, default, hdr)
    default.write_text("# report\n", encoding="utf-8")
    assert E.once_only_check("test", default, default, hdr) is None
