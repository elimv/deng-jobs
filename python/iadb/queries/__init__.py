# Import modules to register the queries they define
# These are deliberately imported but unused - have flake8 tolerate the violation
from python.iadb.queries import airbnb, census, general, hotel, sonder  # noqa: F401
from python.iadb.queries.registry import get_query  # noqa: F401
