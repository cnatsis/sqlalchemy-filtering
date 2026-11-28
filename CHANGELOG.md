# Changelog

All notable changes to this project are documented in this file.

## [v0.2.0] — 2026-11-28

### Breaking Changes
- **Python 3.10+ required** — drop support for Python 3.6–3.9 ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1)) [[ecd08a49](https://github.com/cnatsis/sqlalchemy-filtering/commit/ecd08a4901a43999f93073ad02e71438bf625b80)]
- **JSON values are always cast** — comparisons on JSON nodes now cast by value type (text, `NUMERIC(38, 10)`, boolean) on every database, not only when `dialect=POSTGRESQL` was passed; `is_null` on a JSON node matches both a missing key and JSON `null` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- A `node` equal to the field name now addresses that key inside the JSON column, and `"node": null` means no node ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))

### Features and Improvements
- **Filter requests compile into a single clause** — add `build_filter()` (`filter_apply` wraps it), support `and`/`or`/`not` groups nested at any depth, and combine top-level groups with AND ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Add `build_sort()` (`sort_apply` wraps it); `direction` is now optional and defaults to `asc` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- **Portable JSON casting** — use SQLAlchemy's `as_string`/`as_numeric`/`as_boolean`, so the same request works on PostgreSQL, MySQL and SQLite and on generic `JSON` columns; the `dialect` argument is deprecated and ignored ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Share field and node resolution between filtering and sorting (`fields.resolve_field`); remove `SQLAlchemyField` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Support SQLAlchemy 1.4, 2.0 and 2.1 ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))

### Bug Fixes
- Fix conditions leaking between top-level groups, which produced wrong SQL for requests with both `and` and `or` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Fix `is_null` and `is_not_null` raising `TypeError` on every use ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Fix sorting ignoring single-key nodes and never applying `nullsLast` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Fix JSON casting crashing on generic `JSON` columns with PostgreSQL and doing nothing on MySQL ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Stop mutating the caller's request dict, and keep boolean and `None` values instead of stringifying them ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Fix nested filters crashing when the outer filter has no `node` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))

### Dependencies
- Declare `sqlalchemy>=1.4` as a runtime dependency (it was missing); update extras to `psycopg2>=2.9.13`, `mysqlclient>=2.3.2` and build requirements to `setuptools>=84.2.1` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))

### Other
- Add a pytest suite (64 tests) and `GLOSSARY.md` ([#1](https://github.com/cnatsis/sqlalchemy-filtering/pull/1))
- Remove `CASES.md` [[9ca2e1a0](https://github.com/cnatsis/sqlalchemy-filtering/commit/9ca2e1a07ec77e92a2d8f964214f8bffd6161f52)]
