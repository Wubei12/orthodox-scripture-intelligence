from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_app_search_and_collection(tmp_path, monkeypatch):
    monkeypatch.setenv("OSI_DB", str(tmp_path / "ui.sqlite"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py"), default_timeout=120).run(
        timeout=120
    )
    assert not app.exception
    app.radio[0].set_value("Keyword").run()
    app.text_input[0].set_value("ፍቅር").run()
    assert not app.exception
    assert any("results on page" in c.value for c in app.caption)
    app.radio[0].set_value("Topic").run()
    assert not app.exception
    app.radio[0].set_value("Reference").run()
    app.text_input[0].set_value("John 3:16").run()
    assert not app.exception


def test_main_search_actual_amharic():
    root = Path(__file__).resolve().parents[1]
    if not (root / "data/private-archive/bibleorg.sqlite").exists():
        import pytest

        pytest.skip("Private user-provided edition is not distributed")
    app = AppTest.from_file(str(root / "app.py"), default_timeout=45).run()
    app.radio[0].set_value("Keyword").run()
    next(s for s in app.selectbox if s.label == "Display language").set_value("Amharic")
    next(t for t in app.text_input if t.label == "Search Scripture").set_value("ዮሐንስ 3፥16").run()
    assert not app.exception
    assert any("John 3:16" == h.value for h in app.subheader)
    assert any("ወዶአልና" in m.value or "ወዷልና" in m.value for m in app.markdown)
    next(t for t in app.text_input if t.label == "Search Scripture").set_value("ፍቅር").run()
    assert not app.exception
    assert any("Amharic — Bible.org" in c.value and "results on page" in c.value for c in app.caption)


def test_meaning_search_live_index():
    root = Path(__file__).resolve().parents[1]
    if not (root / "data/private-semantic/manifest.json").is_file():
        import pytest

        pytest.skip("Private meaning index is prepared locally, not distributed")
    app = AppTest.from_file(str(root / "app.py"), default_timeout=60).run()
    assert app.radio[0].value == "Meaning"
    next(s for s in app.selectbox if s.label == "Display language").set_value("Amharic")
    next(t for t in app.text_input if t.label == "Search Scripture").set_value("forgiveness").run(timeout=60)
    assert not app.exception
    assert any(h.value.startswith("1. ") for h in app.subheader)
    assert any("possible thematic relationship" in c.value for c in app.caption)
    assert any("ranked suggestions" in c.value for c in app.caption)
