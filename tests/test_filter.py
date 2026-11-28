import copy

import pytest
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Query

from sqlalchemy_filtering.exceptions import FieldNotFoundException, OperatorNotFoundException
from sqlalchemy_filtering.filter_util import build_filter, filter_apply
from sqlalchemy_filtering.operators import SQLDialect
from sqlalchemy_filtering.validators import FilterRequest
from tests.models import Ratings, UserInfo

RATING_GT_1 = {"field": "rating", "operator": ">", "value": 1}
NAME_IS_X = {"field": "movie_name", "operator": "==", "value": "x"}
NAME_LIKE_Y = {"field": "movie_name", "operator": "like", "value": "%y%"}


def sql(clause, dialect=sqlite):
    return str(clause.compile(dialect=dialect.dialect(), compile_kwargs={"literal_binds": True}))


def pg(entity, filters):
    return sql(build_filter(entity, {"filter": filters}, dialect=SQLDialect.POSTGRESQL), postgresql)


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
        "CAST(((user_info.details -> 'a') -> 'b') AS NUMERIC) > 176"


def test_filter_as_value_extends_the_json_path():
    filters = [{"field": "details", "node": "extra",
                "value": {"field": "test", "operator": "==", "value": "value"}}]
    assert pg(UserInfo, filters) == "(((user_info.details -> 'extra')) ->> 'test') = 'value'"


def test_filter_as_value_nests_repeatedly():
    filters = [{"field": "details", "node": "a",
                "value": {"field": "b", "value": {"field": "c", "operator": "==", "value": "z"}}}]
    assert pg(UserInfo, filters) == "((((user_info.details -> 'a') -> 'b')) ->> 'c') = 'z'"


def test_json_string_value_is_not_cast():
    filters = [{"field": "details", "node": "user_details", "operator": "@>", "value": '[{"skill":"Fighting"}]'}]
    assert pg(UserInfo, filters) == "(user_info.details -> 'user_details') @> '[{\"skill\":\"Fighting\"}]'"


def test_no_cast_without_dialect():
    clause = build_filter(UserInfo, {"filter": [{"field": "details", "node": "h", "operator": ">", "value": 1}]})
    assert sql(clause, postgresql) == "(user_info.details -> 'h') > 1"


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
        "(user_info.details -> 'height') IS NULL"
