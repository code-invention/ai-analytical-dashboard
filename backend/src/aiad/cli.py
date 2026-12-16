"""Command line entry point: `aiad seed-synthetic` (REQ-078), `aiad tenant-groups set` (REQ-052),
`aiad excluded-pages import` (REQ-057), `aiad moco-areas show|set` (REQ-086),
`aiad seed-dashboards` (REQ-029), `aiad eval` (REQ-041), `aiad data-status` (REQ-013),
`aiad freshness-report` (REQ-075), `aiad eval-cases import` (REQ-080)."""

import argparse
import asyncio
import json
import logging
import os
import secrets
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from aiad.admin.excluded_pages import add_pages, parse_import
from aiad.agent.compose import build_turn_factory
from aiad.agent.guard import CapGuard
from aiad.ai_provider import PriceTable, build_provider
from aiad.api.chat import TurnFactory
from aiad.config import Settings, get_settings
from aiad.connectors.moco.areas import AREAS, read_area_states, write_area_states
from aiad.dashboards.prebuilt import seed_management_overview
from aiad.eval.cases import Case, load_management, load_synthetic
from aiad.eval.grading import grade
from aiad.eval.import_cases import CaseFileError, parse_cases, replace_cases
from aiad.eval.runner import SetName, SqlResultStore, evaluate, turn_agent
from aiad.ops.data_status import data_status
from aiad.sync.credentials import parse_key, seal
from aiad.sync.freshness_report import format_report, freshness_report, week_start
from aiad.sync.webhook_verify import sealing_source
from aiad.synthetic.generator import (
    DEFAULT_SEED,
    EVAL_TENANT,
    SCALES,
    ScaleName,
    seed_synthetic,
)
from aiad.tenancy.context import TenantContext, tenant_session
from aiad.tenancy.worker import create_worker_engine


async def _seed(tenant: str, months: int, scale: ScaleName, seed: int, never_store: bool) -> None:
    engine = create_worker_engine(get_settings())
    try:
        counts = await seed_synthetic(
            engine, tenant, months, scale, seed=seed, with_never_store=never_store
        )
    finally:
        await engine.dispose()
    for table, rows in counts.items():
        sys.stdout.write(f"{table}: {rows} inserted\n")


FOREIGN_KEY_VIOLATION = "23503"
ROLES = ("management", "admin")


async def set_tenant_group(engine: AsyncEngine, tenant: str, role: str, group_id: str) -> bool:
    """Map an Entra group to (tenant, role); False when the row already existed."""
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                "INSERT INTO app.tenant_group_map (tenant_id, group_object_id, role)"
                " VALUES (:tenant, :group, :role) ON CONFLICT DO NOTHING"
            ),
            {"tenant": tenant, "group": group_id, "role": role},
        )
    return result.rowcount == 1


async def _tenant_groups_set(tenant: str, role: str, group_id: str) -> int:
    # Only aiad_owner can write the map; the API role has SELECT only (ADR-004).
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        created = await set_tenant_group(engine, tenant, role, group_id)
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) != FOREIGN_KEY_VIOLATION:
            raise
        sys.stderr.write(f"unknown tenant: {tenant}\n")
        return 1
    finally:
        await engine.dispose()
    sys.stdout.write(f"{tenant} {role} {group_id}: {'added' if created else 'already set'}\n")
    return 0


WEBHOOK_SOURCES = ("jira", "hubspot")
MIN_WEBHOOK_SECRET = 16
_WEBHOOK_PATH = "/api/webhooks/{source}/{key}"


async def set_webhook_secret(
    engine: AsyncEngine, key: bytes, tenant: str, source: str, secret: str
) -> str | None:
    """Seal and store the secret (a new one replaces the old); the tenant's webhook key, or None
    for an unknown tenant. Only the owner role can write the table (migration 0058)."""
    blob = seal(key, tenant, sealing_source(source), {"secret": secret})
    async with engine.begin() as conn:
        webhook_key = (
            await conn.execute(
                text("SELECT webhook_key FROM app.tenant WHERE tenant_id = :t"), {"t": tenant}
            )
        ).scalar_one_or_none()
        if webhook_key is None:
            return None
        await conn.execute(
            text(
                "INSERT INTO app.webhook_secret (tenant_id, source, ciphertext)"
                " VALUES (:t, :s, :c) ON CONFLICT (tenant_id, source)"
                " DO UPDATE SET ciphertext = excluded.ciphertext, updated_at = now()"
            ),
            {"t": tenant, "s": source, "c": blob},
        )
    return str(webhook_key)


async def _webhook_secret_set(tenant: str, source: str, secret: str) -> int:
    settings = get_settings()
    raw = settings.credentials_encryption_key.get_secret_value()
    if not raw:
        sys.stderr.write("CREDENTIALS_ENCRYPTION_KEY is not set\n")
        return 1
    engine = create_async_engine(settings.owner_database_url())
    try:
        webhook_key = await set_webhook_secret(engine, parse_key(raw), tenant, source, secret)
    finally:
        await engine.dispose()
    if webhook_key is None:
        sys.stderr.write(f"unknown tenant: {tenant}\n")
        return 1
    path = _WEBHOOK_PATH.format(source=source, key=webhook_key)
    sys.stdout.write(f"secret stored for {tenant} {source}; webhook path: {path}\n")
    return 0


def _read_import(file: Path) -> list[str] | None:
    try:
        pages = parse_import(file.read_text(encoding="utf-8").splitlines())
    except (OSError, ValueError) as error:
        sys.stderr.write(f"cannot read {file}: {error}\n")
        return None
    if not pages:
        sys.stderr.write(f"no page IDs in {file}\n")
        return None
    return pages


async def _excluded_pages_import(tenant: str, pages: list[str]) -> int:
    # Only the owner role can write the list outside the API (the worker has SELECT only).
    # The owner has BYPASSRLS, so RLS does not scope this insert: the explicit tenant_id
    # in add_pages and the foreign key to app.tenant do. The context only sets app.tenant_id.
    engine = create_async_engine(get_settings().owner_database_url())
    context = TenantContext(tenant, "cli", ("admin",))
    try:
        async with tenant_session(engine, context) as session:
            added = await add_pages(session, tenant, pages)
    except IntegrityError as error:
        if getattr(error.orig, "sqlstate", None) != FOREIGN_KEY_VIOLATION:
            raise
        sys.stderr.write(f"unknown tenant: {tenant}\n")
        return 1
    finally:
        await engine.dispose()
    sys.stdout.write(f"{tenant}: {added} added, {len(pages) - added} already listed\n")
    return 0


def _split_areas(value: str) -> list[str]:
    return [name.strip() for name in value.split(",") if name.strip()]


async def _moco_areas(tenant: str, changes: dict[str, bool] | None) -> int:
    # aiad_owner is the only writer of config.areas; the API never writes it (AIAD-155).
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        async with engine.begin() as conn:
            known = await conn.scalar(
                text("SELECT 1 FROM app.tenant WHERE tenant_id = :t"), {"t": tenant}
            )
            if known is None:
                sys.stderr.write(f"unknown tenant: {tenant}\n")
                return 1
            if changes is None:
                states = await read_area_states(conn, tenant)
            else:
                states = await write_area_states(conn, tenant, changes)
    except ValueError as error:
        sys.stderr.write(f"cannot read the config of {tenant}: {error}\n")
        return 1
    finally:
        await engine.dispose()
    for name, on in states.items():
        sys.stdout.write(f"{name}: {'on' if on else 'off'}\n")
    return 0


async def _seed_dashboards(tenant: str) -> int:
    # aiad_owner creates the system owner user; the API role cannot.
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        shared = {
            "Management Overview": await seed_management_overview(engine, tenant),
        }
    except LookupError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    finally:
        await engine.dispose()
    for title, viewers in shared.items():
        sys.stdout.write(f"{tenant}: {title} shared with {viewers} users\n")
    return 0


async def _data_status() -> int:
    # aiad_owner: the per-tenant tables are under RLS; the command only reads.
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        status = await data_status(engine)
    finally:
        await engine.dispose()
    sys.stdout.write(json.dumps(status, separators=(",", ":")) + "\n")
    return 0


async def _freshness_report(iso_week: str) -> int:
    # aiad_owner: sync_run is under RLS; the command only reads. Exit 1 below the 95% target.
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        report = await freshness_report(engine, iso_week)
    finally:
        await engine.dispose()
    sys.stdout.write(format_report(iso_week, report))
    return 0 if all(row.meets_target for row in report) else 1


NO_CASES_WARNING = "WARNING: no evaluation cases found, eval skipped"
LOGGER = logging.getLogger(__name__)
# EVAL_CASES_DIR overrides the path; the image sets it to /app/eval/cases. A source checkout
# has eval/cases at the repository root.
SYNTHETIC_CASES = Path(
    os.environ.get("EVAL_CASES_DIR") or Path(__file__).resolve().parents[3] / "eval" / "cases"
)


@asynccontextmanager
async def _memory_saver(_context: TenantContext) -> AsyncIterator[BaseCheckpointSaver[Any]]:
    # Eval threads stay in memory: no answer reaches agent.checkpoints, which has no retention.
    yield InMemorySaver()


def _turn_factory(settings: Settings, engine: AsyncEngine) -> TurnFactory | None:
    """The API's agent (AIAD-301) with an in-memory checkpointer; None when AI_PROVIDER is unset."""
    return build_turn_factory(
        settings, engine, cap_guard=CapGuard(engine), checkpointer_factory=_memory_saver
    )


async def _live_tenant_keys(engine: AsyncEngine) -> list[str]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                # Live means stored access (migration 0061); `app.tenant.status` is not read.
                "SELECT t.tenant_id FROM app.tenant t WHERE NOT t.is_eval AND EXISTS"
                " (SELECT 1 FROM app.connector_credential c WHERE c.tenant_id = t.tenant_id)"
                " ORDER BY 1"
            )
        )
        return [row[0] for row in rows]


async def _print_live_tenant_keys() -> int:
    # aiad_owner: app.tenant is under RLS. Keys only, one per line.
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        keys = await _live_tenant_keys(engine)
    finally:
        await engine.dispose()
    sys.stdout.write("".join(f"{key}\n" for key in keys))
    return 0


async def _eval(set_name: SetName, limit: int | None, only_tenant: str | None) -> int:
    settings = get_settings()
    # Engines open on first use: a run without cases needs no database password (Staging).
    engines: dict[str, AsyncEngine] = {}

    def engine(name: str) -> AsyncEngine:
        if name not in engines:
            engines[name] = {
                "owner": lambda: create_async_engine(settings.owner_database_url()),
                "worker": lambda: create_worker_engine(settings),
                # the agent tools run as aiad_app
                "app": lambda: create_async_engine(settings.database_url()),
            }[name]()
        return engines[name]

    try:
        synthetic: list[Case] = []
        if set_name == "synthetic":
            tenants = [EVAL_TENANT]
            try:
                synthetic = load_synthetic(SYNTHETIC_CASES, limit)
            except FileNotFoundError:
                pass
        elif only_tenant is not None:
            # One named tenant needs no owner role: the Staging deploy lists the live keys in the
            # migrate service and runs one call per key here, where the owner password is absent.
            tenants = [only_tenant]
        else:
            tenants = await _live_tenant_keys(engine("owner"))
        turns: TurnFactory | None = None
        grader: Any = None
        prices: PriceTable | None = None
        code = 0
        for tenant in tenants:
            cases = (
                synthetic
                if set_name == "synthetic"
                else await load_management(engine("worker"), tenant, limit)
            )
            if not cases and only_tenant is not None:
                # A named tenant is a typo or not live: fail, do not skip.
                sys.stderr.write(f"no evaluation cases for tenant {tenant}\n")
                return 1
            if not cases:
                # No case set (AIAD-173) or a tenant without cases: skip loudly and write no
                # run row. A bad case file raises ValueError and still fails the command.
                warning = f"{NO_CASES_WARNING} (tenant {tenant})"
                LOGGER.warning(warning)
                sys.stdout.write(f"{warning}\n")
                continue
            # Built after the cases load, so a skip needs neither a provider nor a database.
            if turns is None or grader is None or prices is None:
                turns = _turn_factory(settings, engine("app"))
                if turns is None:
                    sys.stderr.write("AI_PROVIDER is not set\n")
                    return 1
                if not settings.ai_small_model:
                    sys.stderr.write("AI_SMALL_MODEL is not set\n")
                    return 1
                # The small model grades; the chat model answers (ADR-013).
                grader = build_provider(
                    settings.model_copy(update={"ai_chat_model": settings.ai_small_model})
                )
                prices = PriceTable.parse(settings.ai_price_table)
            price_table, judge = prices, grader
            agent = turn_agent(turns, tenant, partial(price_table.cost_usd, settings.ai_chat_model))
            report = await evaluate(
                tenant,
                set_name,
                cases,
                agent,
                partial(grade, judge),
                SqlResultStore(engine("worker")),
            )
            sys.stdout.write("\n".join(report.lines()) + "\n")
            code = max(code, report.exit_code)
        if not tenants:
            sys.stderr.write("no tenant to evaluate\n")
            return 1
        return code
    finally:
        for opened in engines.values():
            await opened.dispose()


async def _replace_cases(tenant: str, cases: list[Case]) -> int:
    engine = create_async_engine(get_settings().owner_database_url())
    try:
        removed = await replace_cases(engine, tenant, cases)
    except SQLAlchemyError as error:
        # The SQLAlchemy message quotes the bound values, which are case text: print the class.
        unknown = getattr(getattr(error, "orig", None), "sqlstate", None) == FOREIGN_KEY_VIOLATION
        sys.stderr.write(
            f"unknown tenant: {tenant}\n"
            if unknown
            else f"database error: {type(error).__name__}\n"
        )
        return 1
    finally:
        await engine.dispose()
    sys.stdout.write(f"{tenant}: {len(cases)} cases imported, {removed} replaced\n")
    return 0


def _eval_cases_import(tenant: str, file: Path) -> int:
    # Staging only: the file holds real management questions (REQ-078). Nothing of it is printed.
    if get_settings().aiad_env != "staging":
        sys.stderr.write("eval-cases import runs only when AIAD_ENV is staging\n")
        return 1
    try:
        cases = parse_cases(file.read_text(encoding="utf-8"))
    except OSError as error:
        sys.stderr.write(f"cannot read the case file: {type(error).__name__}\n")
        return 1
    except CaseFileError as error:
        sys.stderr.write(f"{error}\nnothing imported\n")
        return 1
    return asyncio.run(_replace_cases(tenant, cases))


def _reject(message: str) -> None:
    sys.stderr.write(f"{message}\n")


def _area_changes(on: str, off: str) -> dict[str, bool] | None:
    """The requested states, or None after a message on stderr."""
    turn_on, turn_off = _split_areas(on), _split_areas(off)
    if not turn_on and not turn_off:
        _reject("give --on or --off")
        return None
    unknown = sorted({*turn_on, *turn_off} - AREAS.keys())
    if unknown:
        _reject(f"unknown areas: {', '.join(unknown)} (known: {', '.join(AREAS)})")
        return None
    both = sorted(set(turn_on) & set(turn_off))
    if both:
        _reject(f"areas in both --on and --off: {', '.join(both)}")
        return None
    return {**dict.fromkeys(turn_on, True), **dict.fromkeys(turn_off, False)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aiad")
    commands = parser.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed-synthetic", help="fill core with synthetic data")
    seed.add_argument("--tenant", required=True, help="tenant key; the tenant must exist")
    seed.add_argument("--months", type=int, default=24)
    seed.add_argument("--scale", choices=sorted(SCALES), default="small")
    seed.add_argument("--seed", type=int, default=DEFAULT_SEED)
    seed.add_argument("--with-never-store", action="store_true", help="add never-store raw values")
    groups = commands.add_parser("tenant-groups", help="manage the Entra group map")
    group_commands = groups.add_subparsers(dest="action", required=True)
    set_group = group_commands.add_parser("set", help="map a group object ID to a tenant role")
    set_group.add_argument("tenant")
    set_group.add_argument("role", choices=ROLES)
    set_group.add_argument("group_object_id")
    webhook = commands.add_parser(
        "webhook-secret", help="set the signing secret of a tenant's Jira or HubSpot webhook"
    )
    webhook_commands = webhook.add_subparsers(dest="action", required=True)
    webhook_set = webhook_commands.add_parser(
        "set", help="read the secret from stdin (one line) or make a new one with --generate"
    )
    webhook_set.add_argument("tenant")
    webhook_set.add_argument("source", choices=WEBHOOK_SOURCES)
    webhook_set.add_argument("--generate", action="store_true", help="make a random secret")
    excluded = commands.add_parser("excluded-pages", help="manage the TeamOS excluded pages")
    excluded_commands = excluded.add_subparsers(dest="action", required=True)
    import_pages = excluded_commands.add_parser(
        "import", help="load page IDs from a file, one `<pageId>` per line"
    )
    import_pages.add_argument("tenant")
    import_pages.add_argument("file", type=Path)
    moco = commands.add_parser("moco-areas", help="show or set the MOCO areas of a tenant")
    moco_commands = moco.add_subparsers(dest="action", required=True)
    moco_show = moco_commands.add_parser("show", help="list every area with on or off")
    moco_show.add_argument("tenant")
    moco_set = moco_commands.add_parser("set", help="switch areas on or off")
    moco_set.add_argument("tenant")
    moco_set.add_argument("--on", default="", help="comma-separated areas to switch on")
    moco_set.add_argument("--off", default="", help="comma-separated areas to switch off")
    dashboards = commands.add_parser(
        "seed-dashboards", help="load the prebuilt dashboards for a tenant"
    )
    dashboards.add_argument("tenant")
    tenants_parser = commands.add_parser("tenants", help="list tenants")
    tenants_commands = tenants_parser.add_subparsers(dest="action", required=True)
    tenants_commands.add_parser(
        "live-keys", help="print the keys of the live tenants without the eval tenant"
    )
    commands.add_parser("data-status", help="print sync and data status as one JSON line")
    freshness = commands.add_parser(
        "freshness-report", help="weekly freshness per polled source; exit 1 under 95% (REQ-075)"
    )
    freshness.add_argument("--week", required=True, help="ISO week such as 2026-W49")
    evaluation = commands.add_parser("eval", help="run the AI evaluation set (REQ-041)")
    sets = ("synthetic", "management")
    evaluation.add_argument("--set", dest="set_name", choices=sets, default="synthetic")
    evaluation.add_argument(
        "--cases", type=int, default=0, help="run only the first N cases; 0 runs them all"
    )
    evaluation.add_argument("--tenant", help="management set: only this tenant")
    eval_cases = commands.add_parser(
        "eval-cases", help="manage the management evaluation cases (Staging only)"
    )
    eval_cases_commands = eval_cases.add_subparsers(dest="action", required=True)
    import_eval = eval_cases_commands.add_parser(
        "import", help="replace the management cases of a tenant with the cases of a YAML file"
    )
    import_eval.add_argument("--tenant", required=True)
    import_eval.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    if args.command == "eval-cases":
        if not args.tenant.strip():
            parser.error("tenant must not be empty")
        return _eval_cases_import(args.tenant, args.file)
    if args.command == "tenants":
        return asyncio.run(_print_live_tenant_keys())
    if args.command == "data-status":
        return asyncio.run(_data_status())
    if args.command == "freshness-report":
        try:
            week_start(args.week)
        except ValueError as error:
            parser.error(str(error))
        return asyncio.run(_freshness_report(args.week))
    if args.command == "eval":
        if args.cases < 0:
            parser.error("--cases must be 0 (all cases) or more")
        if args.tenant is not None and args.set_name != "management":
            parser.error("--tenant needs --set management")
        return asyncio.run(_eval(args.set_name, args.cases or None, args.tenant))
    if args.command == "seed-dashboards":
        if not args.tenant.strip():
            parser.error("tenant must not be empty")
        return asyncio.run(_seed_dashboards(args.tenant))
    if args.command == "moco-areas":
        if not args.tenant.strip():
            parser.error("tenant must not be empty")
        changes = _area_changes(args.on, args.off) if args.action == "set" else None
        if args.action == "set" and changes is None:
            return 1
        return asyncio.run(_moco_areas(args.tenant, changes))
    if args.command == "webhook-secret":
        if not args.tenant.strip():
            parser.error("tenant must not be empty")
        # Never an argument: a command line ends up in the shell history and the process list.
        secret = secrets.token_urlsafe(32) if args.generate else sys.stdin.readline().strip()
        if len(secret) < MIN_WEBHOOK_SECRET:
            parser.error(f"the secret needs at least {MIN_WEBHOOK_SECRET} characters")
        if args.generate:
            sys.stdout.write(f"secret (shown once): {secret}\n")
        return asyncio.run(_webhook_secret_set(args.tenant, args.source, secret))
    if args.command == "tenant-groups" and not args.group_object_id.strip():
        parser.error("group_object_id must not be empty")
    if args.command == "excluded-pages":
        if not args.tenant.strip():
            parser.error("tenant must not be empty")
        pages = _read_import(args.file)
        return 1 if pages is None else asyncio.run(_excluded_pages_import(args.tenant, pages))
    if args.command == "tenant-groups":
        return asyncio.run(_tenant_groups_set(args.tenant, args.role, args.group_object_id))
    asyncio.run(_seed(args.tenant, args.months, args.scale, args.seed, args.with_never_store))
    return 0


if __name__ == "__main__":
    sys.exit(main())
