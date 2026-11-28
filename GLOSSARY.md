# sqlalchemy-filtering

Turns a JSON-shaped description of filtering and sorting into conditions on a SQLAlchemy query, including conditions on values nested inside JSON columns.

## Language

### Requests

**Request**:
The JSON-shaped description a caller supplies, holding an optional set of Filters and an optional list of Sorts.
_Avoid_: query object, payload, obj

**Entity**:
The mapped model class a Request is evaluated against.
_Avoid_: model, table

### Filtering

**Filter**:
A single condition comparing one Field (optionally narrowed by a Node) to a value using a Comparison Operator.
_Avoid_: criterion, condition, expression

**Group**:
An `and`, `or` or `not` applied to a list of Filters and other Groups. A plain list of Filters is an implicit `and` Group, and top-level Groups must all hold.
_Avoid_: filter operator, logical operator, key operator

**Comparison Operator**:
How a Filter compares its Field to its value, such as `==`, `like`, `in` or `@>`.
_Avoid_: operator (unqualified)

**Nested Filter**:
A Filter used as another Filter's value. Its Field and Node extend the outer Filter's Node, and its Comparison Operator and value decide the condition.
_Avoid_: sub-filter, recursive filter

### Addressing values

**Field**:
A column of the Entity that a Filter or Sort targets.
_Avoid_: attribute, column name

**Node**:
A dot-separated path of keys into a JSON Field, such as `nested.field1`. With no Node, the whole Field is used.
_Avoid_: path, nested field, key

**Dialect**:
The database flavour (PostgreSQL or MySQL) that decides how values inside JSON Fields are compared.
_Avoid_: database type, engine

### Sorting

**Sort**:
An ordering on one Field (optionally narrowed by a Node), with a direction and an option to place nulls last.
_Avoid_: order, ordering
