"""Cost per call from AI_PRICE_TABLE (JSON text or a path to a JSON file)."""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

# OpenAI bills EU projects at 1.1 times the global rate for models released on or after this date.
EU_UPLIFT_FROM = date(2026, 3, 5)
EU_UPLIFT = Decimal("1.1")
_PER = Decimal(1_000_000)


@dataclass(frozen=True)
class ModelPrice:
    """Global USD rates per 1M tokens and the model's release date."""

    input_per_1m: Decimal
    output_per_1m: Decimal
    released: date

    @property
    def multiplier(self) -> Decimal:
        return EU_UPLIFT if self.released >= EU_UPLIFT_FROM else Decimal(1)


class PriceTable:
    def __init__(self, prices: dict[str, ModelPrice]) -> None:
        self._prices = prices

    @classmethod
    def parse(cls, raw: str) -> "PriceTable":
        text = raw if raw.lstrip().startswith("{") else Path(raw).read_text(encoding="utf-8")
        data = json.loads(text)
        return cls(
            {
                model: ModelPrice(
                    Decimal(str(p["input_per_1m"])),
                    Decimal(str(p.get("output_per_1m", 0))),
                    date.fromisoformat(p["released"]),
                )
                for model, p in data.items()
            }
        )

    def require(self, *models: str) -> None:
        missing = [m for m in models if m and m not in self._prices]
        if missing:
            raise ValueError(f"AI_PRICE_TABLE has no entry for: {', '.join(missing)}")

    def cost_usd(self, model: str, input_tokens: int, output_tokens: int) -> Decimal:
        price = self._prices.get(model)
        if price is None:
            raise KeyError(f"model {model!r} is not in AI_PRICE_TABLE")
        base = price.input_per_1m * input_tokens + price.output_per_1m * output_tokens
        return base / _PER * price.multiplier
