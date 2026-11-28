import json

from sqlalchemy import Numeric, and_
from sqlalchemy.sql.elements import BinaryExpression

from sqlalchemy_filtering.operators import SQLDialect
from sqlalchemy_filtering.validators import FilterRequest, Filter, Group, _get_numeric_types, SQLAlchemyField


def filter_apply(query, entity, obj=None, dialect: SQLDialect = None):
    """
    Construct filters on SQLAlchemy query

    :param query: Query object of type :class:`sqlalchemy.orm.Query`.
    :param entity: SQLAlchemy model class.
    :param obj: :class:`FilterRequest` object or the raw request dict.
    :param dialect: :class:`SQLDialect` enum object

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
    clause = build_filter(entity, obj, dialect=dialect)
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
    :param dialect: :class:`SQLDialect` enum object, used to cast JSON values.
    :returns: A SQLAlchemy clause, or ``None`` when the request contains no filters.
    """
    if not isinstance(request, FilterRequest):
        request = FilterRequest(request)
    if not request.filter:
        return None

    clauses = [_compile_group(entity, Group(key, children), dialect) for key, children in request.filter.items()]
    return clauses[0] if len(clauses) == 1 else and_(*clauses)


def _compile_node(entity, node, dialect):
    if isinstance(node, Group):
        return _compile_group(entity, node, dialect)
    return _compile_filter(entity, node, dialect)


def _compile_group(entity, group: Group, dialect):
    return group.operator.execute(*[_compile_node(entity, child, dialect) for child in group.children])


def _split_node(node):
    return node.split('.') if node else []


def _compile_filter(entity, f: Filter, dialect):
    path = _split_node(f.node)
    leaf = f
    # A Filter used as a value extends the JSON path of its parent.
    while isinstance(leaf.value, Filter):
        leaf = leaf.value
        if leaf.field:
            path.append(leaf.field)
        path.extend(_split_node(leaf.node))

    statement = _resolve_path(entity, f.field, path)
    statement = _cast_statement(statement, leaf.value, dialect)
    return leaf.operator.execute(left=statement, right=leaf.value)


def _resolve_path(entity, field, path):
    """Resolve a model field plus an optional JSON path (list of keys) into a column expression."""
    statement = SQLAlchemyField(entity, field).get_field()
    for key in path:
        statement = statement[key]
    return statement


def _cast_statement(statement, values, dialect: SQLDialect = None):
    """
    Cast statements to match database field types.

    :param statement:
        SQLAlchemy expression of types
        `sqlalchemy.sql.elements.BinaryExpression` (JSON path expressions)
        or `sqlalchemy.orm.attributes.InstrumentedAttribute` (plain columns, never cast).
    :param values: The filter's comparison value.
    :param dialect: :class:`SQLDialect` enum object
    :return: :class:`sqlalchemy.sql.elements.BinaryExpression` or `sqlalchemy.orm.attributes.InstrumentedAttribute`.
    """
    if isinstance(statement, BinaryExpression) and dialect == SQLDialect.POSTGRESQL:
        value_type = type(values)
        if value_type is list:
            if len(values) != 0:
                element = type(values[0])
                statement = statement.cast(Numeric) if element in _get_numeric_types() else statement.astext
            else:
                return statement
        elif value_type is str:
            try:
                json.loads(values)
                return statement
            except ValueError:
                statement = statement.astext
        elif value_type in _get_numeric_types():
            statement = statement.cast(Numeric)
    return statement
