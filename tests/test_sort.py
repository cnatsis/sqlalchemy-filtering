import copy

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Query

from sqlalchemy_filtering.exceptions import FieldNotFoundException
from sqlalchemy_filtering.sort_util import build_sort, sort_apply
from sqlalchemy_filtering.validators import SortRequest
from tests.models import Ratings, UserInfo


def sql(clauses):
    return ", ".join(str(c.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
                     for c in clauses)


def sort(entity, *sorts):
    return sql(build_sort(entity, {"sort": list(sorts)}))


def test_field_without_node_sorts_by_the_column():
    assert sort(Ratings, {"field": "rating", "direction": "desc"}) == "ratings.rating DESC"


def test_single_key_node_sorts_by_the_json_key():
    assert sort(UserInfo, {"field": "details", "node": "height", "direction": "desc"}) == \
        "user_info.details -> 'height' DESC"


def test_dotted_node_walks_the_json_path():
    assert sort(UserInfo, {"field": "details", "node": "a.b", "direction": "asc"}) == \
        "(user_info.details -> 'a') -> 'b' ASC"


@pytest.mark.parametrize("direction", [None, "", "asc", "ASC"])
def test_direction_defaults_to_ascending(direction):
    entry = {"field": "rating"} if direction is None else {"field": "rating", "direction": direction}
    assert sort(Ratings, entry) == "ratings.rating ASC"


def test_nulls_last():
    assert sort(Ratings, {"field": "rating", "direction": "desc", "nullsLast": True}) == \
        "ratings.rating DESC NULLS LAST"


def test_multiple_sorts_keep_their_order():
    assert sort(Ratings, {"field": "rating", "direction": "desc"}, {"field": "movie_name"}) == \
        "ratings.rating DESC, ratings.movie_name ASC"


@pytest.mark.parametrize("request_", [None, {}, {"sort": None}, {"sort": []}, {"filter": []}])
def test_no_sorts_returns_empty_list_and_leaves_query_untouched(request_):
    assert build_sort(Ratings, request_) == []
    query = Query(Ratings)
    assert sort_apply(query, Ratings, request_) is query


def test_sort_apply_applies_the_clauses():
    query = sort_apply(Query(Ratings), Ratings, {"sort": [{"field": "rating", "direction": "desc"}]})
    assert str(query.statement.compile(dialect=postgresql.dialect())).endswith("ORDER BY ratings.rating DESC")


def test_accepts_a_parsed_sort_request():
    assert sql(build_sort(Ratings, SortRequest({"sort": [{"field": "rating"}]}))) == "ratings.rating ASC"


def test_request_dict_is_not_mutated():
    request = {"sort": [{"field": "rating", "direction": "desc", "nullsLast": True}]}
    snapshot = copy.deepcopy(request)
    build_sort(Ratings, request)
    assert request == snapshot


def test_unknown_field_raises():
    with pytest.raises(FieldNotFoundException):
        build_sort(Ratings, {"sort": [{"field": "nope"}]})


def test_invalid_direction_raises():
    with pytest.raises(ValueError):
        build_sort(Ratings, {"sort": [{"field": "rating", "direction": "sideways"}]})
