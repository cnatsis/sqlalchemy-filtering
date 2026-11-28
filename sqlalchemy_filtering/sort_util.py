from sqlalchemy import nullslast

from sqlalchemy_filtering.fields import resolve_field
from sqlalchemy_filtering.validators import SortRequest, SortDirection, Sort


def sort_apply(query, entity, obj=None):
    """
    Construct sorting statements on SQLAlchemy query
    :param query: Query object of type :class:`sqlalchemy.orm.Query`.
    :param entity: SQLAlchemy model class.
    :param obj: :class:`SortRequest` object or the raw request dict.

        Example object

        -- Simple request
        obj = {
            "filter": [...],
            "sort": [
                {
                    "field": "demographics",
                    "node": "age",
                    "direction": "asc",
                    "nullsLast": True
                }
            ]
        }

        -- Nested request
        obj = {
            "filter": [...],
            "sort": [
                {
                    "field": "demographics",
                    "node": "nested.field1",
                    "direction": "asc",
                    "nullsLast": True
                }
            ]
        }

    :return: Query object of type :class:`sqlalchemy.orm.Query` with applied sorting statements.
    """
    clauses = build_sort(entity, obj)
    return query.order_by(*clauses) if clauses else query


def build_sort(entity, request=None):
    """
    Compile a sort request into a list of SQLAlchemy ordering clauses.

    ``direction`` defaults to ``asc``; ``nullsLast`` defaults to ``False``.

    :param entity: SQLAlchemy model class.
    :param request: :class:`SortRequest` object or the raw request dict (it is not modified).
    :returns: A list of ordering clauses, empty when the request contains no sorts.
    """
    if not isinstance(request, SortRequest):
        request = SortRequest(request)
    return [_compile_sort(entity, sort) for sort in request.sort]


def _compile_sort(entity, sort: Sort):
    expression = resolve_field(entity, sort.field, sort.node)
    expression = expression.desc() if sort.direction == SortDirection.DESC else expression.asc()
    return nullslast(expression) if sort.nullsLast else expression
