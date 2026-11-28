from sqlalchemy.dialects import postgresql


def make_dialect(module):
    """Build a dialect for compiling SQL in tests without a database connection."""
    dialect = module.dialect()
    if module is postgresql:
        # SQLAlchemy 2.x renders JSONB subscripts (col['a']) unless it has connected to a PostgreSQL < 14 server.
        # Behave as if connected to PostgreSQL 13 so expected SQL is identical across SQLAlchemy 1.4, 2.0 and 2.1.
        dialect.server_version_info = (13, 0)
        dialect._supports_jsonb_subscripting = False
    return dialect


def compile_sql(clause, module):
    return str(clause.compile(dialect=make_dialect(module), compile_kwargs={"literal_binds": True}))
