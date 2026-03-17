"""Pydantic模型结构化表示"""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional, Dict, Any
try:
    from pydantic import BaseModel, Field
    PYDANTIC_AVAILABLE = True
except ImportError:
    from dataclasses import dataclass, field, asdict
    PYDANTIC_AVAILABLE = False
def _clean_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in data.items() if v is not None}
if PYDANTIC_AVAILABLE:
    class FundMeta(BaseModel):
        code: str
        name: Optional[str] = None
        fund_type: Optional[str] = None
        company: Optional[str] = None
        establish_date: Optional[date] = None
        manager: Optional[str] = None
        benchmark: Optional[str] = None
        purchase_rate: Optional[str] = None
        redemption_rate: Optional[str] = None
        min_purchase_amount: Optional[str] = None
        raw: Dict[str, Any] = Field(default_factory=dict)
        def to_dict(self) -> Dict[str, Any]:
            data = self.model_dump()
            data["fund_code"] = self.code
            data["fund_name"] = self.name
            data["raw"] = self.raw
            return _clean_dict(data)
else:
    @dataclass
    class FundMeta:
        code: str
        name: Optional[str] = None
        fund_type: Optional[str] = None
        company: Optional[str] = None
        establish_date: Optional[date] = None
        manager: Optional[str] = None
        benchmark: Optional[str] = None
        purchase_rate: Optional[str] = None
        redemption_rate: Optional[str] = None
        min_purchase_amount: Optional[str] = None
        raw: Dict[str, Any] = field(default_factory=dict)

        def to_dict(self) -> Dict[str, Any]:
            data = asdict(self)
            data["fund_code"] = self.code
            data["fund_name"] = self.name
            data["raw"] = self.raw
            return _clean_dict(data)
if PYDANTIC_AVAILABLE:
    class FundTimeSeries(BaseModel):
        code: str
        dates: List[str]
        navs: List[float]
        ac_navs: Optional[List[float]] = None

        def to_dict(self) -> Dict[str, Any]:
            return _clean_dict(self.model_dump())
else:
    @dataclass
    class FundTimeSeries:
        code: str
        dates: List[str]
        navs: List[float]
        ac_navs: Optional[List[float]] = None

        def to_dict(self) -> Dict[str, Any]:
            return _clean_dict(asdict(self))
if PYDANTIC_AVAILABLE:
    class FundIndicators(BaseModel):
        code: str
        ret_1m: Optional[float] = None
        ret_3m: Optional[float] = None
        ret_6m: Optional[float] = None
        ret_1y: Optional[float] = None
        vol_1y: Optional[float] = None
        maxdd_1y: Optional[float] = None
        benchmark_ret_1y: Optional[float] = None
        raw: Dict[str, Any] = Field(default_factory=dict)

        def to_dict(self) -> Dict[str, Any]:
            data = self.model_dump()
            data["annualized_volatility"] = self.vol_1y
            data["max_drawdown"] = self.maxdd_1y
            data["raw"] = self.raw
            return _clean_dict(data)
else:
    @dataclass
    class FundIndicators:
        code: str
        ret_1m: Optional[float] = None
        ret_3m: Optional[float] = None
        ret_6m: Optional[float] = None
        ret_1y: Optional[float] = None
        vol_1y: Optional[float] = None
        maxdd_1y: Optional[float] = None
        benchmark_ret_1y: Optional[float] = None
        raw: Dict[str, Any] = field(default_factory=dict)

        def to_dict(self) -> Dict[str, Any]:
            data = asdict(self)
            data["annualized_volatility"] = self.vol_1y
            data["max_drawdown"] = self.maxdd_1y
            data["raw"] = self.raw
            return _clean_dict(data)


if PYDANTIC_AVAILABLE:
    class FundNewsItem(BaseModel):
        id: str
        title: str
        time: str
        source: str
        url: str
        summary: Optional[str] = None
        theme: Optional[str] = None
        def to_dict(self) -> Dict[str, Any]:
            return _clean_dict(self.model_dump())
else:
    @dataclass
    class FundNewsItem:
        id: str
        title: str
        time: str
        source: str
        url: str
        summary: Optional[str] = None
        theme: Optional[str] = None
        def to_dict(self) -> Dict[str, Any]:
            return _clean_dict(asdict(self))
if PYDANTIC_AVAILABLE:
    class FundHealthReport(BaseModel):
        code: str
        score: int
        risk_level: str
        tags: List[str]
        performance_comment: str
        structure_comment: str
        news_comment: str
        summary: str
        indicators: Optional[FundIndicators] = None
        def to_dict(self) -> Dict[str, Any]:
            data = self.model_dump()
            if self.indicators:
                data["indicators"] = self.indicators.to_dict()
            return _clean_dict(data)
else:
    @dataclass
    class FundHealthReport:
        code: str
        score: int
        risk_level: str
        tags: List[str]
        performance_comment: str
        structure_comment: str
        news_comment: str
        summary: str
        indicators: Optional[FundIndicators] = None
        def to_dict(self) -> Dict[str, Any]:
            data = asdict(self)
            if self.indicators:
                data["indicators"] = self.indicators.to_dict()
            return _clean_dict(data)