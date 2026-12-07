"""Use a separate temporary database; never touch application data."""
import os
from pathlib import Path
import subprocess
import sys

import sqlalchemy as sa


def test_sqlite_migration_cycle_and_model_drift(tmp_path):
    database = tmp_path / 'migration-test.db'
    env = os.environ | {'DATABASE_URL': 'sqlite:///' + database.as_posix()}
    root = Path(__file__).resolve().parents[1]
    def alembic(*args):
        result = subprocess.run([sys.executable, '-m', 'alembic', *args], cwd=root,
                                env=env, text=True, capture_output=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
    alembic('upgrade', 'head')
    alembic('check')
    engine = sa.create_engine(env['DATABASE_URL'])
    try:
        assert {'users','auth_sessions','lancamentos','orcamentos'} <= set(sa.inspect(engine).get_table_names())
        assert sa.inspect(engine).get_foreign_keys('lancamentos')[0]['referred_table'] == 'users'
    finally:
        engine.dispose()
    alembic('downgrade', 'base')
    engine = sa.create_engine(env['DATABASE_URL'])
    try:
        assert set(sa.inspect(engine).get_table_names()) == {'alembic_version'}
    finally:
        engine.dispose()
    alembic('upgrade', 'head')
    alembic('check')
