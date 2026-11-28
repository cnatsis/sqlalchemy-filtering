from sqlalchemy import inspect

from sqlalchemy_filtering.exceptions import FieldNotFoundException


def resolve_field(entity, field, node=None):
    """
    Resolve a Field of an Entity, optionally narrowed by a Node, into a SQLAlchemy column expression.

    :param entity: SQLAlchemy model class.
    :param field: Name of a column on ``entity``.
    :param node: Optional dot-separated path of keys into a JSON column, e.g. ``"nested.field1"``.
    :raises FieldNotFoundException: if ``field`` is not a column of ``entity``.
    :returns: The column attribute, or a JSON index expression when ``node`` is given.
    """
    if field not in inspect(entity).columns.keys():
        raise FieldNotFoundException('Field `{}` not found in model `{}`.'.format(field, entity))

    expression = getattr(entity, field)
    for key in node.split('.') if node else ():
        expression = expression[key]
    return expression
