"""Define the application ID and version-one library tables."""

APPLICATION_ID = 0x50534C42
SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE person(
  id TEXT PRIMARY KEY CHECK(length(id) BETWEEN 3 AND 42),
  name TEXT, role TEXT CHECK(role IS NULL OR role IN ('me','wife')),
  pos INTEGER NOT NULL);
CREATE TABLE item(
  id TEXT PRIMARY KEY CHECK(length(id) BETWEEN 3 AND 42),
  person TEXT NOT NULL REFERENCES person(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK(kind IN ('signature','initials')),
  label TEXT NOT NULL,
  width INTEGER NOT NULL CHECK(width BETWEEN 600 AND 4000),
  height INTEGER NOT NULL CHECK(height BETWEEN 1 AND 4000),
  source TEXT NOT NULL CHECK(source IN ('typed','scan')),
  hotkey TEXT, created TEXT NOT NULL,
  pos INTEGER NOT NULL,
  png BLOB NOT NULL CHECK(length(png) <= 8000000));
"""

# SQLite records the original CREATE statements without the statement separators.
SCHEMA_STATEMENTS = frozenset(
    statement.strip() for statement in SCHEMA.split(";") if statement.strip()
)
