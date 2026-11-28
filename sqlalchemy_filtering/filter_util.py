import json
import warnings

from sqlalchemy import and_
from sqlalchemy.sql.elements import BinaryExpression

from sqlalchemy_filtering.operators import SQLDialect
from sqlalchemy_filtering.fields import resolve_field
from sqlalchemy_filtering.validators import FilterRequest, Filter, Group, _get_numeric_types


def filter_apply(query, entity, obj=None, dialect: SQLDialect = None):
    """
    Construct filters on SQLAlchemy query

    :param query: Query object of type :class:`sqlalchemy.orm.Query`.
    :param entity: SQLAlchemy model class.
    :param obj: :class:`FilterRequest` object or the raw request dict.
    :param dialect: Deprecated and ignored; JSON values are cast portably for every database.

        Example object

        -- Simple request
        obj = {
            "filter": [
                {
                    "field": "demographics",
                    "node": "age",
                    "operator": ">=",
                    "value": 20
                },
                {
                     "field": "demographics",
                     "node": "first_name",
                     "operator": "like",
                     "value": "%Test%"
                }
            ],
            "sort": [...]
        }

        --- Simple request with operators
        obj = {
            "filter": [
                "and": [
                    {
                        "field": "demographics",
                        "node": "age",
                        "operator": ">=",
                        "value": 20
                    },
                    {
                         "field": "demographics",
                         "node": "first_name",
                         "operator": "like",
                         "value": "%Test%"
                    }
                ]
            ],
            "sort": [...]
        }

        -- JSON request
        obj =
            "filter": [
                {
                    "field": "details",
                    "node": "user_details",
                    "operator": "@>",
                    "valueType": "jsonb",
                    "value": "[{\"skill\":\"Fighting\",\"rating\":10}]"
                }
            ],
            "sort": [...]
        }

    :returns: Query object of type :class:`sqlalchemy.orm.Query` with applied filters.
    """
    if dialect is not None:
        _warn_dialect_deprecated()
    clause = build_filter(entity, obj)
    return query if clause is None else query.filter(clause)


def build_filter(entity, request=None, dialect: SQLDialect = None):
    """
    Compile a filter request into a single SQLAlchemy clause.

    Top-level groups are combined with AND. Groups (``{"and" | "or" | "not": [...]}``) may be nested at any depth.
    A Filter whose ``value`` is another Filter extends the JSON path:
    ``{"field": "details", "node": "a", "value": {"field": "b", "operator": "==", "value": 1}}``
    compares ``details -> a -> b`` with ``1``.

    :param entity: SQLAlchemy model class.
    :param request: :class:`FilterRequest` object or the raw request dict (it is not modified).
    :param dialect: Deprecated and ignored; JSON values are cast portably for every database.
    :returns: A SQLAlchemy clause, or ``None`` when the request contains no filters.
    """
    if dialect is not None:
        _warn_dialect_deprecated()
    if not isinstance(request, FilterRequest):
        request = FilterRequest(request)
    if not request.filter:
        return None

    clauses = [_compile_group(entity, Group(key, children)) for key, children in request.filter.items()]
    return clauses[0] if len(clauses) == 1 else and_(*clauses)


def _warn_dialect_deprecated():
    warnings.warn(
        "The `dialect` argument is deprecated and ignored: JSON values are now cast portably for every database.",
        DeprecationWarning,
        stacklevel=3,
    )


def _compile_node(entity, node):
    if isinstance(node, Group):
        return _compile_group(entity, node)
    return _compile_filter(entity, node)


def _compile_group(entity, group: Group):
    return group.operator.execute(*[_compile_node(entity, child) for child in group.children])


def _compile_filter(entity, f: Filter):
    nodes = [f.node]
    leaf = f
    # A Nested Filter (a Filter used as a value) extends the Node of its parent.
    while isinstance(leaf.value, Filter):
        leaf = leaf.value
        nodes += [leaf.field, leaf.node]

    statement = resolve_field(entity, f.field, '.'.join(n for n in nodes if n))
    statement = _cast_json_value(statement, leaf.value)
    return leaf.operator.execute(left=statement, right=leaf.value)


# Exact comparison for JSON numbers; values are rounded at 10 decimal places.
_NUMERIC_PRECISION, _NUMERIC_SCALE = 38, 10


def _cast_json_value(statement, value):
    """
    Cast a JSON Node expression so it compares correctly with ``value`` on every database.

    Plain columns are returned unchanged. For JSON Nodes the cast follows the value's type: booleans compare as
    booleans, numbers as ``NUMERIC(38, 10)``, strings and ``None`` as text. A string that parses as JSON (e.g. the
    operand of ``@>``) is left uncast. Lists are cast by their first element; an empty list is not cast.

    :param statement: Column attribute or JSON index expression from :func:`resolve_field`.
    :param value: The Filter's comparison value.
    """
    if not isinstance(statement, BinaryExpression):
        return statement

    if type(value) is list:
        if not value:
            return statement
        value = value[0]
    elif type(value) is str and _is_json(value):
        return statement

    if value is None:
        # Text cast makes null checks match a missing key or JSON null on every database.
        return statement.as_string()
    if type(value) is bool:
        return statement.as_boolean()
    if type(value) in _get_numeric_types():
        return statement.as_numeric(_NUMERIC_PRECISION, _NUMERIC_SCALE)
    if type(value) is str:
        return statement.as_string()
    return statement


def _is_json(value: str) -> bool:
    try:
        json.loads(value)
        return True
    except ValueError:
        return False
