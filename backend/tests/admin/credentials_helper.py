"""Store connector credentials as test set-up, without the deprecated PUT credentials endpoint."""

from collections.abc import Mapping

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from aiad.model.sync import Connector as ConnectorRow
from aiad.sync.credentials import parse_key, save_credentials
from aiad.sync.factories import fixed_base_url
from aiad.tenancy.context import TenantContext, tenant_session


async def seed_credentials(
    engine: AsyncEngine,
    tenant_id: str,
    source: str,
    values: Mapping[str, str],
    base_url: str | None = None,
) -> None:
    """Seal `values` for `source` (internal name: `notion` for TeamOS). Writes no audit row."""
    # Lazy import: test_credentials.py imports this module.
    from admin.test_credentials import KEY

    async with tenant_session(engine, TenantContext(tenant_id, "u-1", ("admin",))) as session:
        if fixed_base_url(source) is None:
            stmt = insert(ConnectorRow).values(
                tenant_id=tenant_id, source=source, config={"baseUrl": base_url}
            )
            merged = ConnectorRow.config.op("||")(stmt.excluded.config)
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=["tenant_id", "source"],
                    set_={"config": merged, "updated_at": func.now()},
                )
            )
        await save_credentials(session, parse_key(KEY), tenant_id, source, values)


async def seed_moco(engine: AsyncEngine, tenant_id: str = "code-invention") -> None:
    """The MOCO credential that most tests need (the values of `BODY` in test_credentials.py)."""
    await seed_credentials(
        engine,
        tenant_id,
        "moco",
        {"secret": "synthetic-api-token-0001", "account": "svc-readonly"},
        "https://acme.mocoapp.com",
    )
