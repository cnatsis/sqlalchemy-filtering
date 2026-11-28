import copy

import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects import mysql, postgresql, sqlite
from sqlalchemy.orm import Session
from sqlalchemy.orm import Query

from sqlalchemy_filtering.exceptions import FieldNotFoundException, OperatorNotFoundException
from sqlalchemy_filtering.filter_util import build_filter, filter_apply
from sqlalchemy_filtering.operators import SQLDialect
from sqlalchemy_filtering.validators import FilterRequest
from tests.models import Base, Event, Ratings, UserInfo

RATING_GT_1 = {"field": "rating", "operator": ">", "value": 1}
NAME_IS_X = {"field": "movie_name", "operator": "==", "value": "x"}
NAME_LIKE_Y = {"field": "movie_name", "operator": "like", "value": "%y%"}


def sql(clause, dialect=sqlite):
    return str(clause.compile(dialect=dialect.dialect(), compile_kwargs={"literal_binds": True}))


def pg(entity, filters):
    return sql(build_filter(entity, {"filter": filters}), postgresql)


# --- Groups -----------------------------------------------------------------

def test_plain_list_is_an_implicit_and_group():
    clause = build_filter(Ratings, {"filter": [RATING_GT_1, NAME_IS_X]})
    assert sql(clause) == "ratings.rating > 1 AND ratings.movie_name = 'x'"


def test_top_level_groups_are_combined_with_and():
    clause = build_filter(Ratings, {"filter": {"and": [RATING_GT_1], "or": [NAME_IS_X, NAME_LIKE_Y]}})
    assert sql(clause) == "ratings.rating > 1 AND (ratings.movie_name = 'x' OR ratings.movie_name LIKE '%y%')"


def test_groups_nest_at_any_depth():
    clause = build_filter(Ratings, {"filter": [{"or": [{"and": [RATING_GT_1, NAME_IS_X]}, NAME_LIKE_Y]}]})
    assert sql(clause) == "ratings.rating > 1 AND ratings.movie_name = 'x' OR ratings.movie_name LIKE '%y%'"


def test_not_negates_each_child_and_ands_them():
    clause = build_filter(Ratings, {"filter": {"not": [RATING_GT_1, NAME_IS_X]}})
    assert sql(clause) == "ratings.rating <= 1 AND ratings.movie_name != 'x'"


def test_not_over_a_group_negates_the_whole_group():
    clause = build_filter(Ratings, {"filter": {"not": [{"or": [RATING_GT_1, NAME_IS_X]}]}})
    assert sql(clause) == "NOT (ratings.rating > 1 OR ratings.movie_name = 'x')"


def test_empty_or_group_matches_nothing():
    assert sql(build_filter(Ratings, {"filter": {"or": []}})) == "0 = 1"


# --- No filters -------------------------------------------------------------

@pytest.mark.parametrize("request_", [None, {}, {"filter": None}, {"filter": []}, {"sort": []}])
def test_no_filters_returns_none_and_leaves_query_untouched(request_):
    assert build_filter(Ratings, request_) is None
    query = Query(Ratings)
    assert filter_apply(query, Ratings, request_) is query


# --- JSON paths -------------------------------------------------------------

def test_dotted_node_walks_the_json_path():
    assert pg(UserInfo, [{"field": "details", "node": "a.b", "operator": ">", "value": 176}]) == \
        "CAST(((user_info.details -> 'a') ->> 'b') AS NUMERIC(38, 10)) > 176"


def test_filter_as_value_extends_the_json_path():
    filters = [{"field": "details", "node": "extra",
                "value": {"field": "test", "operator": "==", "value": "value"}}]
    assert pg(UserInfo, filters) == "CAST(((user_info.details -> 'extra') ->> 'test') AS VARCHAR) = 'value'"


def test_filter_as_value_nests_repeatedly():
    filters = [{"field": "details", "node": "a",
                "value": {"field": "b", "value": {"field": "c", "operator": "==", "value": "z"}}}]
    assert pg(UserInfo, filters) == "CAST((((user_info.details -> 'a') -> 'b') ->> 'c') AS VARCHAR) = 'z'"


def test_json_string_value_is_not_cast():
    filters = [{"field": "details", "node": "user_details", "operator": "@>", "value": '[{"skill":"Fighting"}]'}]
    assert pg(UserInfo, filters) == "(user_info.details -> 'user_details') @> '[{\"skill\":\"Fighting\"}]'"


# --- Portable JSON casting --------------------------------------------------

def event(node, operator, value=None):
    f = {"field": "data", "node": node, "operator": operator}
    if value is not None:
        f["value"] = value
    return build_filter(Event, {"filter": [f]})


@pytest.mark.parametrize("clause_args, expected", [
    (("a.b", "==", "x"), {
        postgresql: "CAST(((events.data -> 'a') ->> 'b') AS VARCHAR) = 'x'",
        mysql: "CASE JSON_EXTRACT(JSON_EXTRACT(events.data, '$.\"a\"'), '$.\"b\"') WHEN 'null' THEN NULL "
               "ELSE JSON_UNQUOTE(JSON_EXTRACT(JSON_EXTRACT(events.data, '$.\"a\"'), '$.\"b\"')) END = 'x'",
    }),
    (("h", ">", 7.2), {
        postgresql: "CAST((events.data ->> 'h') AS NUMERIC(38, 10)) > 7.2",
        mysql: "CASE JSON_EXTRACT(events.data, '$.\"h\"') WHEN 'null' THEN NULL "
               "ELSE CAST(JSON_EXTRACT(events.data, '$.\"h\"') AS DECIMAL(38, 10)) END > 7.2",
    }),
    (("f", "==", True), {
        postgresql: "CAST((events.data ->> 'f') AS BOOLEAN) = true",
        mysql: "CASE JSON_EXTRACT(events.data, '$.\"f\"') WHEN 'null' THEN NULL WHEN true THEN true ELSE false END = true",
    }),
    (("t", "in", [1, 2]), {
        postgresql: "CAST((events.data ->> 't') AS NUMERIC(38, 10)) IN (1, 2)",
        mysql: "CASE JSON_EXTRACT(events.data, '$.\"t\"') WHEN 'null' THEN NULL "
               "ELSE CAST(JSON_EXTRACT(events.data, '$.\"t\"') AS DECIMAL(38, 10)) END IN (1, 2)",
    }),
    (("t", "==", "[1]"), {
        postgresql: "(events.data -> 't') = '[1]'",
        mysql: "JSON_EXTRACT(events.data, '$.\"t\"') = '[1]'",
    }),
])
@pytest.mark.parametrize("dialect", [postgresql, mysql])
def test_json_values_are_cast_portably(clause_args, expected, dialect):
    assert sql(event(*clause_args), dialect) == expected[dialect]


def test_empty_list_is_not_cast():
    assert sql(event("t", "in", []), postgresql).startswith("(events.data -> 't') IN")


@pytest.fixture
def sqlite_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine, tables=[Event.__table__])
    with Session(engine) as session:
        session.add_all([
            Event(id=1, data={"a": {"b": "x"}, "h": 7.2, "f": True}),
            Event(id=2, data={"a": {"b": "y"}, "h": 3, "f": False, "t": "z"}),
        ])
        session.commit()
        yield session


@pytest.mark.parametrize("args, expected_ids", [
    (("a.b", "==", "x"), [1]),
    (("h", ">", 5), [1]),
    (("h", "==", 7.2), [1]),
    (("f", "==", True), [1]),
    (("t", "in", ["z"]), [2]),
    (("t", "is_null"), [1]),
    (("t", "is_not_null"), [2]),
])
def test_json_filters_match_rows_on_sqlite(sqlite_session, args, expected_ids):
    rows = sqlite_session.query(Event).filter(event(*args)).order_by(Event.id)
    assert [r.id for r in rows] == expected_ids


# --- Deprecated dialect argument --------------------------------------------

def test_dialect_argument_is_deprecated_and_ignored():
    request = {"filter": [{"field": "details", "node": "h", "operator": ">", "value": 1}]}
    with pytest.warns(DeprecationWarning, match="dialect"):
        with_dialect = build_filter(UserInfo, request, dialect=SQLDialect.MYSQL)
    assert sql(with_dialect, postgresql) == sql(build_filter(UserInfo, request), postgresql)


def test_filter_apply_warns_on_dialect_argument():
    with pytest.warns(DeprecationWarning, match="dialect"):
        filter_apply(Query(Ratings), Ratings, {"filter": [RATING_GT_1]}, dialect=SQLDialect.POSTGRESQL)


# --- Request parsing --------------------------------------------------------

def test_request_dict_is_not_mutated():
    request = {"filter": {"or": [RATING_GT_1, {"and": [NAME_IS_X]}]}}
    snapshot = copy.deepcopy(request)
    build_filter(Ratings, request)
    FilterRequest(request)
    assert request == snapshot


def test_boolean_value_keeps_its_type():
    request = FilterRequest({"filter": [{"field": "rating", "operator": "is", "value": True}]})
    assert request.filter["and"][0].value is True


def test_accepts_a_parsed_filter_request():
    request = FilterRequest({"filter": [RATING_GT_1]})
    assert sql(build_filter(Ratings, request)) == "ratings.rating > 1"


def test_filter_apply_applies_the_compiled_clause():
    query = filter_apply(Query(Ratings), Ratings, {"filter": [RATING_GT_1]})
    assert sql(query.statement).endswith("WHERE ratings.rating > 1")


# --- Errors -----------------------------------------------------------------

def test_unknown_field_raises():
    with pytest.raises(FieldNotFoundException):
        build_filter(Ratings, {"filter": [{"field": "nope", "operator": "==", "value": 1}]})


def test_unknown_comparison_operator_raises():
    with pytest.raises(OperatorNotFoundException):
        build_filter(Ratings, {"filter": [{"field": "rating", "operator": "~~", "value": 1}]})


def test_unknown_group_operator_raises():
    with pytest.raises(OperatorNotFoundException):
        build_filter(Ratings, {"filter": {"xor": [RATING_GT_1]}})


# --- Unary operators --------------------------------------------------------

@pytest.mark.parametrize("operator, expected", [
    ("is_null", "ratings.rating IS NULL"),
    ("is_not_null", "ratings.rating IS NOT NULL"),
])
def test_null_checks_need_no_value(operator, expected):
    assert sql(build_filter(Ratings, {"filter": [{"field": "rating", "operator": operator}]})) == expected


def test_null_check_on_a_json_node():
    assert pg(UserInfo, [{"field": "details", "node": "height", "operator": "is_null"}]) == \
        "CAST((user_info.details ->> 'height') AS VARCHAR) IS NULL"
