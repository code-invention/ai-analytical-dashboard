"""The versioned widget spec (ADR-012, REQ-024, REQ-034).

One model feeds the API validation, `docs/api/widget-spec.schema.json` and the frontend types.
The spec holds no SQL: unknown keys are rejected and every name is a plain identifier. A widget
on an AI query holds only the marker `ai_query`; its SQL is the column `ai_sql` of the widget row,
which only an approved AI proposal writes (REQ-043).
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")]
Period = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_:/.\-]{1,64}$")]
Scalar = str | int | float | bool | None


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class WidgetQuery(_Strict):
    """Metric, dataset or the AI query of the widget, plus allowlisted dimensions and filters.
    Never SQL."""

    metric: Name | None = None
    dataset: (
        Annotated[
            str,
            StringConstraints(
                pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
            ),
        ]
        | None
    ) = Field(default=None, description="Dataset UUID")
    ai_query: Literal[True] | None = Field(
        default=None, description="The rows come from the AI query saved with the widget"
    )
    dimensions: list[Name] = Field(default_factory=list, max_length=8)
    filters: dict[Name, Scalar | list[Scalar]] = Field(default_factory=dict)
    time_range: Period | None = None
    compare_to: Period | None = None
    target: float | None = None

    @model_validator(mode="after")
    def _one_source(self) -> Self:
        sources = (self.metric, self.dataset, self.ai_query)
        if sum(source is not None for source in sources) != 1:
            raise ValueError("set exactly one of metric, dataset or ai_query")
        if self.ai_query and (
            self.dimensions
            or self.filters
            or self.time_range is not None
            or self.compare_to is not None
            or self.target is not None
        ):
            raise ValueError(
                "an AI query takes no dimensions, filters, time_range, compare_to or target"
            )
        return self


class WidgetLayout(_Strict):
    w: int = Field(default=4, ge=1, le=12)
    h: int = Field(default=3, ge=1, le=24)


class WidgetSpec(_Strict):
    spec_version: Literal[1]
    type: Literal["kpi", "line", "bar", "table", "area", "donut"]
    title: str = Field(min_length=1, max_length=200)
    query: WidgetQuery
    options: dict[Name, Scalar] = Field(default_factory=dict)
    layout: WidgetLayout = Field(default_factory=WidgetLayout)

    @model_validator(mode="after")
    def _kpi_only_fields(self) -> Self:
        if self.type != "kpi" and (
            self.query.compare_to is not None or self.query.target is not None
        ):
            raise ValueError("compare_to and target apply to kpi widgets only")
        return self

    @model_validator(mode="after")
    def _chart_options(self) -> Self:
        # The chart reads these two as flags: a text or a number would do nothing, silently.
        for name in ("stacked", "horizontal"):
            if name in self.options and not isinstance(self.options[name], bool):
                raise ValueError(f"options.{name} must be true or false")
        return self
