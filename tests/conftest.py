from __future__ import annotations

import dataclasses

import pytest

from analyst.config import Settings
from analyst.db import ReadOnlyDatabase
from analyst.sample_db import build_database
from analyst.tools import AnalystTools


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    return build_database(tmp_path_factory.mktemp("db") / "shop.db")


@pytest.fixture()
def settings(db_path, tmp_path) -> Settings:
    return dataclasses.replace(
        Settings.from_env(),
        db_path=db_path,
        output_dir=tmp_path / "outputs",
        llm_base_url="",
        llm_api_key="",
        llm_model="",
    )


@pytest.fixture()
def db(db_path) -> ReadOnlyDatabase:
    return ReadOnlyDatabase(db_path)


@pytest.fixture()
def core(db, tmp_path) -> AnalystTools:
    return AnalystTools(db, tmp_path / "outputs")
