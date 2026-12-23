"""Parser check for model SQL: exactly one SELECT on `curated`, allow-listed functions (REQ-037).

The check is the first of three controls (ADR-006). The executor still runs one statement only
and `aiad_ai` has no EXECUTE on set_config, so a gap here is not the only defence.
"""

import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

# Known functions parse to their own node class; this list names the classes that may appear.
ALLOWED_FUNCS: frozenset[type] = frozenset(
    {
        # aggregate
        exp.Sum, exp.Count, exp.Avg, exp.Min, exp.Max, exp.Stddev, exp.StddevPop,
        exp.StddevSamp, exp.Variance, exp.VariancePop, exp.Median, exp.ApproxDistinct,
        exp.CountIf, exp.AnyValue,
        # window
        exp.RowNumber, exp.Rank, exp.DenseRank, exp.Lag, exp.Lead, exp.FirstValue,
        exp.LastValue, exp.Ntile, exp.PercentRank, exp.CumeDist,
        # math and conditional
        exp.Abs, exp.Ceil, exp.Floor, exp.Round, exp.Sqrt, exp.Pow, exp.Ln, exp.Log, exp.Exp,
        exp.Sign, exp.Greatest, exp.Least, exp.Coalesce, exp.Nullif, exp.Case, exp.If,
        exp.Cast, exp.TryCast,
        # date
        exp.CurrentDate, exp.CurrentTimestamp, exp.Extract, exp.DateTrunc, exp.TimestampTrunc,
        exp.DateAdd, exp.DateSub, exp.DateDiff, exp.TsOrDsAdd, exp.TsOrDsDiff,
        exp.TsOrDsToDate, exp.Year, exp.Month, exp.Day, exp.Week, exp.Quarter, exp.DayOfWeek,
        exp.TimeToStr,
        # string
        exp.Lower, exp.Upper, exp.Length, exp.Trim, exp.Substring, exp.Concat, exp.ConcatWs,
        exp.Replace, exp.Left, exp.Right, exp.Initcap, exp.StartsWith, exp.SplitPart,
        # series, for date spines
        exp.GenerateSeries, exp.ExplodingGenerateSeries, exp.Exists, exp.Array,
    }
)  # fmt: skip
# Functions without a node class; sqlglot keeps them as Anonymous with the written name.
ALLOWED_ANONYMOUS = frozenset(
    {
        "date_part", "date_trunc", "to_char", "generate_series", "ceil", "floor", "round", "abs",
        "sqrt", "power", "greatest", "least", "initcap", "btrim", "ltrim",
        "rtrim", "left", "right", "split_part", "nullif", "age", "make_date", "to_date",
    }
)  # fmt: skip
# Nodes that are never allowed: SELECT INTO, row locks, parameters and raw commands.
FORBIDDEN_NODES = (exp.Into, exp.Lock, exp.Parameter, exp.Placeholder, exp.Command)
SCHEMA = "curated"
# Uploaded rows reach the model only through the query_dataset tool, whose results stay out of
# the audit summaries (REQ-049). The name check holds for a qualified and an unqualified name.
BLOCKED_VIEWS = frozenset({"v_dataset_rows", "v_dataset"})
# Absence days per person: a dashboard widget shows them to Management, and the chat model does
# not read them (AIAD-534). The Tech Lead decides if the chat may. The database refuses the
# chat role too: migration 0071 revokes its SELECT on the two views.
PRIVATE_VIEWS = frozenset({"v_absence_day", "v_absence_daily"})
MAX_SQL_LENGTH = 10_000  # also keeps the parser away from the recursion limit


class SqlRejectedError(ValueError):
    """The model SQL is not one allowed SELECT; the message tells the model why."""


def check_sql(sql: str) -> None:
    """Raise SqlRejectedError unless `sql` is one SELECT over `curated` with allowed functions."""
    if len(sql) > MAX_SQL_LENGTH:
        raise SqlRejectedError(f"the SQL is longer than {MAX_SQL_LENGTH} characters")
    try:
        _check(sql)
    except RecursionError as error:  # deeply nested input
        raise SqlRejectedError("the SQL is nested too deeply") from error


def _check(sql: str) -> None:
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except SqlglotError as error:
        raise SqlRejectedError("the SQL does not parse as PostgreSQL") from error
    if len(statements) != 1:
        raise SqlRejectedError("send exactly one SELECT statement")
    statement = statements[0]
    if not isinstance(statement, exp.Select | exp.SetOperation):
        raise SqlRejectedError("only SELECT statements are allowed")
    for node in statement.walk():
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise SqlRejectedError("recursive queries are not allowed")
        if isinstance(node, FORBIDDEN_NODES):
            raise SqlRejectedError(f"{type(node).__name__} is not allowed")
        if isinstance(node, exp.Table):
            _check_table(node)
        elif isinstance(node, exp.Anonymous):
            _check_anonymous(node)
        elif (
            isinstance(node, exp.Func)
            and not isinstance(node, exp.Connector)  # AND, OR
            and type(node) not in ALLOWED_FUNCS
        ):
            raise SqlRejectedError(f"function {node.sql_name().lower()} is not allowed")


def _check_table(table: exp.Table) -> None:
    if not isinstance(table.this, exp.Identifier):
        return  # a table function; the function check covers it
    if table.name.lower() in BLOCKED_VIEWS:
        raise SqlRejectedError("uploaded datasets are read with the query_dataset tool")
    if table.name.lower() in PRIVATE_VIEWS:
        raise SqlRejectedError("absence days are not available in the chat; a widget shows them")
    if table.args.get("catalog") or (table.db and table.db.lower() != SCHEMA):
        raise SqlRejectedError(f"only schema {SCHEMA} is allowed")
    # An unqualified pg_* name would resolve in pg_catalog through the implicit search path.
    if not table.db and table.name.lower().startswith("pg_"):
        raise SqlRejectedError(f"only schema {SCHEMA} is allowed")


def _check_anonymous(node: exp.Anonymous) -> None:
    name = node.name.lower()
    if isinstance(node.parent, exp.Dot) or name not in ALLOWED_ANONYMOUS:
        raise SqlRejectedError(f"function {name} is not allowed")


# Data that is never stored in `raw` (REQ-077, architecture §9). A query that names it follows
# planted text, not the user. The match is on identifier text, so a prefix or suffix cannot hide it.
# This is defence in depth: `*` and whole-row references (`SELECT p FROM curated.people p`) name no
# identifier and pass. The read-only `aiad_ai` role and RLS are the real limit.
# Rule 9 of the system prompt names the same data; a test checks that every stem appears there.
SENSITIVE_STEMS = ("salar", "iban", "credit", "birth", "home_?address", "absence_?type", "worklog")
_SENSITIVE_NAME = re.compile("|".join(SENSITIVE_STEMS))
_UNICODE_ESCAPE = re.compile(r"\bu&\s*[\"']", re.IGNORECASE)  # U&"s\0061lary" hides a name


def names_sensitive_data(sql: str) -> bool:
    """True if `sql` names a sensitive identifier. It fails closed: SQL that does not parse, or
    that uses a Unicode escape, counts as sensitive."""
    if _UNICODE_ESCAPE.search(sql):
        return True
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
        return any(
            _SENSITIVE_NAME.search(str(node.this).lower())
            for statement in statements
            for node in statement.walk()
            if isinstance(node, exp.Identifier)
        )
    except (SqlglotError, RecursionError):
        return True
