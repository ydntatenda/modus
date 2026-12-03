"""The Alembic history is one straight line ending at the newest revision."""
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND = Path(__file__).resolve().parent.parent


def test_migrations_form_a_single_chain() -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == ["0008_people_and_org_artifacts"]
    chain = [rev.revision for rev in script.walk_revisions()]
    assert chain[:2] == ["0008_people_and_org_artifacts", "0007_source_modalities"]
    assert chain[-1].startswith("0001")
