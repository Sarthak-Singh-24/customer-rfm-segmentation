"""Configuration, domain constants, and RFM segment taxonomy."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = REPO_ROOT / "data" / "processed"
STAR_SCHEMA_DIR = DATA_PROCESSED_DIR / "star_schema"
QUARANTINE_DIR = REPO_ROOT / "data" / "quarantine"
REPORTS_DIR = REPO_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
DEMO_DIR = REPORTS_DIR / "demo"
DOCS_DIAGRAMS_DIR = REPO_ROOT / "docs" / "diagrams"
DASHBOARD_DIR = REPO_ROOT / "dashboard"

# Non-merchandise service, fee, postage, manual, and adjustment codes in UCI Online Retail
NON_MERCHANDISE_STOCK_CODES: frozenset[str] = frozenset(
    {
        "POST",
        "DOT",
        "M",
        "C2",
        "D",
        "S",
        "BANK CHARGES",
        "AMAZONFEE",
        "CRUK",
        "B",
    }
)

COUNTRY_REGION_MAP: dict[str, str] = {
    "United Kingdom": "United Kingdom",
    "EIRE": "Western Europe",
    "France": "Western Europe",
    "Germany": "Western Europe",
    "Netherlands": "Western Europe",
    "Belgium": "Western Europe",
    "Switzerland": "Western Europe",
    "Austria": "Western Europe",
    "Luxembourg": "Western Europe",
    "Channel Islands": "Western Europe",
    "Spain": "Southern Europe",
    "Portugal": "Southern Europe",
    "Italy": "Southern Europe",
    "Greece": "Southern Europe",
    "Cyprus": "Southern Europe",
    "Malta": "Southern Europe",
    "Denmark": "Northern Europe",
    "Sweden": "Northern Europe",
    "Norway": "Northern Europe",
    "Finland": "Northern Europe",
    "Iceland": "Northern Europe",
    "Poland": "Eastern Europe",
    "Czech Republic": "Eastern Europe",
    "Lithuania": "Eastern Europe",
    "Australia": "APAC",
    "Japan": "APAC",
    "Singapore": "APAC",
    "Hong Kong": "APAC",
    "USA": "North America",
    "Canada": "North America",
    "Brazil": "South America",
    "Israel": "Middle East & Africa",
    "United Arab Emirates": "Middle East & Africa",
    "Bahrain": "Middle East & Africa",
    "Lebanon": "Middle East & Africa",
    "Saudi Arabia": "Middle East & Africa",
    "RSA": "Middle East & Africa",
    "European Community": "Other Europe",
    "Unspecified": "Unspecified",
}


@dataclass(frozen=True)
class SegmentSpec:
    segment_code: str
    segment_name: str
    segment_priority: int
    strategy_action: str
    target_channel: str
    color_hex: str


RFM_SEGMENTS: tuple[SegmentSpec, ...] = (
    SegmentSpec(
        segment_code="CHAMPIONS",
        segment_name="Champions",
        segment_priority=1,
        strategy_action="VIP early access, loyalty perks, referral incentives, protect retention",
        target_channel="Account Manager / VIP Email",
        color_hex="#0F766E",
    ),
    SegmentSpec(
        segment_code="LOYAL",
        segment_name="Loyal Customers",
        segment_priority=2,
        strategy_action="Tiered rewards, cross-sell complementary SKUs, annual bundle offers",
        target_channel="Email + Loyalty Portal",
        color_hex="#1D4ED8",
    ),
    SegmentSpec(
        segment_code="POTENTIAL_LOYALIST",
        segment_name="Potential Loyalists",
        segment_priority=3,
        strategy_action="Second-order conversion drip, onboarding discount, category recommendations",
        target_channel="Lifecycle Email / SMS",
        color_hex="#0284C7",
    ),
    SegmentSpec(
        segment_code="AT_RISK",
        segment_name="At Risk",
        segment_priority=4,
        strategy_action="Urgent win-back campaign, personalized incentive, return-friction survey",
        target_channel="Direct Win-Back Email",
        color_hex="#D97706",
    ),
    SegmentSpec(
        segment_code="NEEDS_ATTENTION",
        segment_name="Needs Attention",
        segment_priority=5,
        strategy_action="Time-bound cart/basket nudge, seasonal catalog reminder",
        target_channel="Automated Email",
        color_hex="#6366F1",
    ),
    SegmentSpec(
        segment_code="HIBERNATING",
        segment_name="Hibernating",
        segment_priority=6,
        strategy_action="Low-cost seasonal reactivation blast; suppress if unengaged after 2 touches",
        target_channel="Batch Suppression / Retargeting",
        color_hex="#64748B",
    ),
)

SEGMENT_BY_CODE: dict[str, SegmentSpec] = {s.segment_code: s for s in RFM_SEGMENTS}
