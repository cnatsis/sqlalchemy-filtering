import enum

from sqlalchemy import inspect

from sqlalchemy_filtering.exceptions import FieldNotFoundException
from sqlalchemy_filtering.operators import ComparisonOperator, FilterOperator


def _construct_field(obj, field):
    if field in obj:
        value = obj[field]
        # Numbers, booleans and None keep their type; anything else is stringified.
        if value is None or type(value) is bool or type(value) in _get_numeric_types():
            return value
        return str(value)
    else:
        return None


def __cast_value_field(obj, field):
    attr = getattr(obj, field)
    if isinstance(attr, dict):
        return Filter(attr)
    else:
        return attr


def _construct_value_field(obj, field, class_type):
    if field in obj:
        if type(obj[field]) is list:
            # list of dict objects or simple list
            values = []
            for o in obj[field]:
                if type(o) is dict and class_type in (Filter, Sort):
                    values.append(class_type(o))
                else:
                    values.append(o)
            return values
        else:
            # dict or str cases
            if isinstance(obj[field], dict) and class_type in (Filter, Sort):
                return class_type(obj[field])
            else:
                return _construct_field(obj, field)
    else:
        return None


def _is_group(expression):
    """A group is a dict with a single logical operator key mapping to a list, e.g. {"or": [...]}."""
    if not isinstance(expression, dict) or len(expression) != 1:
        return False
    key, children = next(iter(expression.items()))
    return key in FilterOperator.OPERATORS and isinstance(children, list)


def _parse_filter_node(expression):
    if isinstance(expression, (Filter, Group)):
        return expression
    if _is_group(expression):
        key, children = next(iter(expression.items()))
        return Group(key, children)
    return Filter(expression)


def _construct_filter_object(request):
    """
    Parse the request's ``filter`` entry into ``{group_operator: [Filter | Group, ...]}``.

    A plain list is treated as an implicit ``and`` group. Returns ``None`` when there is nothing to filter.
    The input request is never modified.
    """
    if not request:
        return None
    expression = request.get('filter')
    if not expression:
        return None

    if isinstance(expression, list):
        return {'and': [_parse_filter_node(e) for e in expression]}

    groups = {}
    for key, children in expression.items():
        FilterOperator(key)  # validates the operator name
        groups[key] = [_parse_filter_node(e) for e in children]
    return groups


def _get_numeric_types():
    return float, int, complex


class FilterRequest(object):

    def __init__(self, request) -> None:
        super().__init__()
        self.filter: dict = _construct_filter_object(request)


class Group(object):
    """A logical operator (``and`` / ``or`` / ``not``) applied to a list of Filter or Group children."""

    def __init__(self, operator, children) -> None:
        super().__init__()
        self.operator: FilterOperator = FilterOperator(operator)
        self.children: list = [_parse_filter_node(c) for c in children]


class Filter(object):

    def __init__(self, obj) -> None:
        super().__init__()
        self.field: str = _construct_field(obj, 'field')
        self.node: str = _construct_field(obj, 'node')
        self.operator: ComparisonOperator = ComparisonOperator(_construct_field(obj, 'operator'))
        self.value = _construct_value_field(obj, 'value', Filter)

    def _get_values_class(self):
        return type(self.value).__name__


class SortRequest(object):
    def __init__(self, request) -> None:
        super().__init__()
        self.sort: [Sort] = _construct_value_field(request, 'sort', Sort)


class Sort(object):

    def __init__(self, obj) -> None:
        super().__init__()
        self.field: str = _construct_field(obj, 'field')
        self.node: str = _construct_field(obj, 'node')
        self.direction: SortDirection = SortDirection(obj['direction'].upper())
        if 'nullLast' in obj:
            self.nullsLast: bool = bool(_construct_field(obj, 'nullsLast'))
        else:
            self.nullsLast: bool = False


class SortDirection(enum.Enum):
    ASC = 'ASC'
    DESC = 'DESC'


class SQLAlchemyField(object):

    def __init__(self, model, field) -> None:
        super().__init__()
        self.model = model
        self.field = field

    def get_field(self):
        if self.field not in self.get_model_field_names():
            raise FieldNotFoundException('Field `{}` not found in model `{}`.'.format(self.field, self.model))
        return getattr(self.model, self.field)

    def get_model_field_info(self):
        inspect_mapper = inspect(self.model)
        columns = inspect_mapper.columns
        details = [
            {
                "name": c.key,
                "type": c.type.python_type
            }
            for c in columns._all_columns
        ]
        return details

    def get_model_field_names(self):
        return inspect(self.model).columns.keys()
