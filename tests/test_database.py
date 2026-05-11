from app.database import connect, init_db


def test_database_schema_creates_required_tables(tmp_path) -> None:
    connection = connect(tmp_path / "schema.db")
    init_db(connection)

    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ).fetchall()
    table_names = {row["name"] for row in rows}

    assert {"users", "cases", "feedback", "memory_store", "events"} <= table_names

