"""Command line entry point: `aiad seed-synthetic` (REQ-078)."""

import argparse
import asyncio
import sys
from collections.abc import Sequence

from aiad.config import get_settings
from aiad.synthetic.generator import DEFAULT_SEED, SCALES, ScaleName, seed_synthetic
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aiad")
    commands = parser.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed-synthetic", help="fill core with synthetic data")
    seed.add_argument("--tenant", required=True, help="tenant key; the tenant must exist")
    seed.add_argument("--months", type=int, default=24)
    seed.add_argument("--scale", choices=sorted(SCALES), default="small")
    seed.add_argument("--seed", type=int, default=DEFAULT_SEED)
    seed.add_argument("--with-never-store", action="store_true", help="add never-store raw values")
    args = parser.parse_args(argv)
    asyncio.run(_seed(args.tenant, args.months, args.scale, args.seed, args.with_never_store))
    return 0


if __name__ == "__main__":
    sys.exit(main())
