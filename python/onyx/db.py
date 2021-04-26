import atexit
import contextlib
from functools import wraps
from inspect import signature
from snowflake.sqlalchemy import URL
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.orm.session import Session as SASession
from typing import Callable, Optional, TypeVar

from python.onyx.utils import get_snowflake_secret_name
from python.utils.hook_adapter import get_conn_args

# borrowed from airflow/utils/db.py

engine: Optional[Engine] = None
Session: Optional[SASession] = None


def get_conn_url():
    secret_name = get_snowflake_secret_name()
    conn_args = get_conn_args(secret_name=secret_name)
    sqlalchemy_url = URL(
        user=conn_args["user"],
        password=conn_args["password"],
        account=conn_args["account"],
        database=conn_args["database"],
        role=conn_args["role"],
        warehouse=conn_args["warehouse"],
    )
    return sqlalchemy_url


def configure_orm():
    global Session
    global engine

    conn_url = get_conn_url()
    engine = create_engine(conn_url)

    Session = scoped_session(
        sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
            expire_on_commit=False,
        )
    )


def dispose_orm():
    global engine
    global Session

    if Session:
        Session.remove()
        Session = None
    if engine:
        engine.dispose()
        engine = None


@contextlib.contextmanager
def create_session():
    """Contextmanager that will create and teardown a session."""
    session = Session
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


RT = TypeVar("RT")


def provide_session(func: Callable[..., RT]) -> Callable[..., RT]:
    """
    Function decorator that provides a session if it isn't provided.
    If you want to reuse a session or run the function as part of a
    database transaction, you pass it to the function, if not this wrapper
    will create one and close it for you.
    """
    func_params = signature(func).parameters
    try:
        # func_params is an ordered dict -- this is the "recommended" way of getting the position
        session_args_idx = tuple(func_params).index("session")
    except ValueError:
        raise ValueError(f"Function {func.__qualname__} has no `session` argument") from None
    # We don't need this anymore -- ensure we don't keep a reference to it by mistake
    del func_params

    @wraps(func)
    def wrapper(*args, **kwargs) -> RT:
        if "session" in kwargs or session_args_idx < len(args):
            return func(*args, **kwargs)
        else:
            with create_session() as session:
                return func(*args, session=session, **kwargs)

    return wrapper


def initialize():
    configure_orm()
    atexit.register(dispose_orm)
