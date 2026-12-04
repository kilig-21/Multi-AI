from app.db.models import TaskRun, User


def test_metadata_contains_both_tables() -> None:
    assert set(User.metadata.tables) == {"users", "task_runs"}


def test_user_columns() -> None:
    table = User.__table__

    assert table.c.username.nullable is False
    assert table.c.username.unique is True
    assert table.c.password_hash.nullable is False
    assert list(table.primary_key.columns) == [table.c.id]


def test_task_run_columns() -> None:
    table = TaskRun.__table__

    assert table.c.goal.nullable is False
    assert table.c.owner_id.nullable is False
    assert list(table.primary_key.columns) == [table.c.id]


def test_task_run_owner_foreign_key() -> None:
    foreign_keys = list(TaskRun.__table__.c.owner_id.foreign_keys)

    assert len(foreign_keys) == 1
    assert foreign_keys[0].target_fullname == "users.id"


def test_relationships_are_paired() -> None:
    assert User.runs.property.back_populates == "owner"
    assert TaskRun.owner.property.back_populates == "runs"
    assert User.runs.property.mapper.class_ is TaskRun
    assert TaskRun.owner.property.mapper.class_ is User


def test_uuid_defaults_are_callables() -> None:
    assert callable(User.__table__.c.id.default.arg)
    assert callable(TaskRun.__table__.c.id.default.arg)