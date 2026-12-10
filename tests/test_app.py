"""Headless run of the Streamlit app without an LLM: the SQL playground and the guard."""

from streamlit.testing.v1 import AppTest

from analyst.config import ROOT


def test_sql_playground(monkeypatch, db_path):
    for key, value in {"DB_PATH": str(db_path), "LLM_BASE_URL": "", "LLM_API_KEY": "", "LLM_MODEL": ""}.items():
        monkeypatch.setenv(key, value)
    app = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=60)
    app.run()
    assert not app.exception
    assert any("No LLM configured" in info.value for info in app.info)

    app.text_area[0].set_value("SELECT COUNT(*) AS n FROM customers")
    next(b for b in app.button if b.label == "Run query").click().run()
    assert not app.exception
    assert app.dataframe[0].value.iloc[0, 0] == 400

    app.text_area[0].set_value("DROP TABLE customers")
    next(b for b in app.button if b.label == "Run query").click().run()
    assert any("Blocked by the SQL guard" in error.value for error in app.error)
