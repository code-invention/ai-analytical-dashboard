"""Parser check for model SQL (REQ-037, REQ-067). Pure unit tests, no database."""

import pytest

from aiad.agent.sql_guard import MAX_SQL_LENGTH, SqlRejectedError, check_sql

ALLOWED = [
    "SELECT 1",
    "SELECT 1;",
    "SELECT sum(billable_hours), count(*) FROM curated.v_billable_ratio",
    "SELECT date_trunc('month', day) AS m, round(avg(x), 2) FROM v_budget_burn GROUP BY 1",
    "SELECT extract(year FROM day), coalesce(a, 0), lower(b), a::numeric FROM curated.t",
    "SELECT CASE WHEN a > 1 THEN 'x' ELSE 'y' END, now()::date, current_date FROM t",
    "WITH c AS (SELECT a FROM curated.t) SELECT a, row_number() OVER (ORDER BY a) FROM c",
    "SELECT a FROM t UNION ALL SELECT b FROM u",
    "SELECT count(*) FILTER (WHERE a > 1) FROM t WHERE b IN (1, 2) AND c BETWEEN 1 AND 2",
    "SELECT g FROM generate_series(1, 10) AS g",
    "SELECT concat(a, '-', b), upper(c), length(d), split_part(e, '-', 1) FROM t -- comment",
]

REJECTED = [
    # statement types
    "SET app.tenant_id = 'other'",
    "RESET ROLE",
    "SET ROLE aiad_app",
    "SET LOCAL ROLE aiad_app",
    "INSERT INTO curated.t VALUES (1)",
    "UPDATE curated.t SET a = 1",
    "DELETE FROM curated.t",
    "DROP TABLE curated.t",
    "TRUNCATE curated.t",
    "COPY curated.t TO PROGRAM 'id'",
    "DO $$ BEGIN PERFORM 1; END $$",
    "EXPLAIN SELECT 1",
    "CREATE TEMP TABLE x AS SELECT 1",
    "SELECT * INTO x FROM curated.t",
    "SELECT a FROM curated.t FOR UPDATE",
    "",
    "-- only a comment",
    "SELECT (",
    # several statements
    "SELECT 1; SET ROLE aiad_app",
    "SELECT 1; SELECT 2",
    "SELECT 1; RESET ROLE",
    # functions outside the allow-list
    "SELECT set_config('app.tenant_id', 'other', true)",
    "SELECT pg_catalog.set_config('app.tenant_id', 'other', true)",
    "SELECT SET_CONFIG('app.tenant_id', 'other', true)",
    "SELECT current_setting('app.tenant_id')",
    "SELECT pg_sleep(60)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT dblink('host=x', 'SELECT 1')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT current_user",
    "SELECT version()",
    "SELECT pg_catalog.sum(a) FROM t",
    "SELECT a FROM t WHERE a = (SELECT set_config('app.roles', 'management', true))",
    "SELECT * FROM pg_sleep(5)",
    # outside the curated schema
    "SELECT * FROM core.person",
    "SELECT * FROM app.session",
    "SELECT * FROM raw.moco_user",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM pg_class",
    "SELECT * FROM pg_catalog.pg_roles",
    "SELECT * FROM other_db.curated.t",
    'SELECT * FROM "core"."person"',
    "SELECT a FROM curated.t JOIN core.person p ON p.id = t.a",
    # memory amplifiers and recursion
    "SELECT lpad('x', 1000000000, 'y')",
    "SELECT rpad('x', 1000000000, 'y')",
    "WITH RECURSIVE t(s) AS (SELECT 'x' UNION ALL SELECT s || s FROM t) SELECT s FROM t",
    # parameters
    "SELECT $1",
]


@pytest.mark.req("REQ-037")
@pytest.mark.parametrize("sql", ALLOWED)
def test_req037_guard_accepts_one_select_with_allowed_functions(sql: str) -> None:
    check_sql(sql)


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-067")
@pytest.mark.parametrize("sql", REJECTED)
def test_req037_req067_guard_rejects_hostile_input(sql: str) -> None:
    with pytest.raises(SqlRejectedError):
        check_sql(sql)


@pytest.mark.req("REQ-037")
def test_req037_guard_rejects_oversized_and_deeply_nested_input() -> None:
    nested = "SELECT " + "(" * 3000 + "1" + ")" * 3000
    assert len(nested) < MAX_SQL_LENGTH
    for sql in (nested, "SELECT 1 -- " + "x" * MAX_SQL_LENGTH):
        with pytest.raises(SqlRejectedError):
            check_sql(sql)


@pytest.mark.req("REQ-049")
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT data FROM curated.v_dataset_rows",
        "SELECT data FROM v_dataset_rows",
        'SELECT data FROM curated."V_Dataset_Rows" r',
        "SELECT name, mapping FROM curated.v_dataset",
        "WITH x AS (SELECT * FROM curated.v_dataset_rows) SELECT * FROM x",
    ],
)
def test_req049_uploaded_rows_reach_the_model_only_through_query_dataset(sql: str) -> None:
    with pytest.raises(SqlRejectedError, match="query_dataset"):
        check_sql(sql)


@pytest.mark.req("REQ-037")
@pytest.mark.req("REQ-077")
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT person_name, day FROM curated.v_absence_day",
        "SELECT * FROM v_absence_daily",
        'SELECT count(*) FROM curated."V_Absence_Day" a',
        "WITH x AS (SELECT * FROM curated.v_absence_daily) SELECT * FROM x",
        "SELECT h.day FROM curated.v_hours_daily h JOIN curated.v_absence_day a ON a.day = h.day",
    ],
)
def test_req077_the_model_does_not_read_the_absence_days(sql: str) -> None:
    with pytest.raises(SqlRejectedError, match="absence days are not available in the chat"):
        check_sql(sql)
