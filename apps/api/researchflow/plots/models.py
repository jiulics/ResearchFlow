"""Input contracts shared by the plot preview and every export format."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..parser import MAX_SAFE_INT


class Series(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: int = Field(ge=1, le=MAX_SAFE_INT)
    label: str = Field("", max_length=80)
    group: str = Field("", max_length=80)


Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Format = Literal["svg", "png", "pdf", "tiff", "xlsx"]


class Appearance(BaseModel):
    """Reusable formatting only. Analysis and labels stay with each figure."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    palette: list[Color] = Field(
        default_factory=lambda: [
            "#2855eb",
            "#078779",
            "#c45117",
            "#754ac2",
            "#d14373",
            "#377b9f",
            "#7a6530",
            "#354758",
        ],
        min_length=1,
        max_length=8,
    )
    legend: Literal["top", "inside", "hide"] = "top"
    grid: bool = True
    markers: bool = False
    width: float = Field(7.0, ge=3, le=14)
    height: float = Field(4.3, ge=2, le=10)
    font_family: Literal["auto", "sans", "serif"] = "auto"
    font_size: int = Field(10, ge=7, le=18)
    line_width: float = Field(1.8, ge=0.5, le=5)
    dpi: Literal[96, 150, 300, 600] = 300


class Plot(Appearance):
    series: list[Series] = Field(min_length=1, max_length=8)
    metric: str = Field(min_length=1)
    kind: Literal["line", "scatter", "bar", "box", "heatmap"] = "line"
    normalize: bool = False
    smoothing: int = Field(1, ge=1, le=101)
    grouped: bool = False
    interval: Literal["sd", "sem", "ci95", "none"] = "sd"
    summary: Literal["last", "mean", "min", "max", "epoch"] = "last"
    epoch: int | None = Field(None, ge=0, le=MAX_SAFE_INT)
    title: str = Field("", max_length=120)
    xlabel: str = Field("", max_length=80)
    ylabel: str = Field("", max_length=80)

    @field_validator("series")
    @classmethod
    def distinct(cls, items: list[Series]) -> list[Series]:
        if len({item.id for item in items}) != len(items):
            raise ValueError("每个实验只能选择一次")
        return items

    @property
    def reduced(self) -> bool:
        return self.kind in ("bar", "box")

    @property
    def displayed_interval(self) -> str:
        return self.interval if self.grouped and self.kind in ("line", "bar", "scatter") else "none"

    @model_validator(mode="after")
    def require_epoch(self):
        if self.reduced and self.summary == "epoch" and self.epoch is None:
            raise ValueError("请输入对比轮次")
        return self


class Export(Plot):
    format: Format
