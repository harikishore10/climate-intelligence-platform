"""Impact and Disruption Engine for sector-level hazard impact assessment."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from src.intelligence.risk import SEVERITY_BANDS, HazardRisk, RiskAssessment, get_severity_level


HAZARD_SECTORS: Dict[str, tuple[str, ...]] = {
    "heat": ("agriculture", "energy", "water", "outdoor_activity", "ecosystems"),
    "flood": ("transport", "infrastructure", "agriculture", "water"),
    "drought": ("agriculture", "water", "energy", "ecosystems"),
}

VALID_SECTORS = tuple(sorted(set(sector for sectors in HAZARD_SECTORS.values() for sector in sectors)))


@dataclass(frozen=True, slots=True)
class SectorImpact:
    """Structured impact assessment for a specific sector and hazard."""

    hazard: str
    sector: str
    severity: str
    impact_description: str
    contributing_drivers: List[str]


@dataclass(frozen=True, slots=True)
class ImpactAssessment:
    """Overall impact assessment containing all sector-level impacts."""

    timestamp: str
    overall_impact_level: str
    impacts: List[SectorImpact]
    summary: str


# Rule-Based Impact Description Matrix: (hazard, sector, severity) -> description template
_IMPACT_TEMPLATES: Dict[tuple[str, str, str], str] = {
    # HEAT
    ("heat", "agriculture", "NORMAL"): "Normal crop thermal range; zero thermal stress on livestock.",
    ("heat", "agriculture", "LOW"): "Mild thermal elevation; minor crop transpiration increase.",
    ("heat", "agriculture", "MODERATE"): "Moderate heat stress; increased crop irrigation needs and livestock discomfort.",
    ("heat", "agriculture", "HIGH"): "Severe crop thermal stress; potential yield reductions and livestock heat strain.",
    ("heat", "agriculture", "CRITICAL"): "Extreme crop thermal damage; widespread wilting and severe livestock heat mortality risk.",

    ("heat", "energy", "NORMAL"): "Standard electricity grid load; normal cooling demand.",
    ("heat", "energy", "LOW"): "Slight increase in cooling electricity demand; grid operating normally.",
    ("heat", "energy", "MODERATE"): "Elevated HVAC electricity load; power grid operating near peak capacity.",
    ("heat", "energy", "HIGH"): "High electricity demand surge; potential transformer thermal overload warnings.",
    ("heat", "energy", "CRITICAL"): "Critical power grid overload; high risk of brownouts or rolling blackouts.",

    ("heat", "water", "NORMAL"): "Normal municipal water consumption and reservoir storage levels.",
    ("heat", "water", "LOW"): "Minor increase in peak residential water usage.",
    ("heat", "water", "MODERATE"): "Moderate increase in municipal water demand; accelerated reservoir drawdown.",
    ("heat", "water", "HIGH"): "High municipal water demand surge; localized water distribution pressure drops.",
    ("heat", "water", "CRITICAL"): "Critical water supply strain; mandatory emergency conservation measures required.",

    ("heat", "outdoor_activity", "NORMAL"): "Safe outdoor working and recreational conditions.",
    ("heat", "outdoor_activity", "LOW"): "Mild discomfort during peak afternoon hours.",
    ("heat", "outdoor_activity", "MODERATE"): "Elevated heat index; hydration advisories recommended for outdoor workers.",
    ("heat", "outdoor_activity", "HIGH"): "Dangerous thermal heat stress; mandatory rest cycles required for outdoor labor.",
    ("heat", "outdoor_activity", "CRITICAL"): "Hazardous heat conditions; suspension of non-essential outdoor physical labor required.",

    ("heat", "ecosystems", "NORMAL"): "Stable terrestrial and aquatic ecosystem thermal conditions.",
    ("heat", "ecosystems", "LOW"): "Low thermal stress on sensitive flora and fauna.",
    ("heat", "ecosystems", "MODERATE"): "Moderate vegetation drying; elevated wildfire vulnerability in forested areas.",
    ("heat", "ecosystems", "HIGH"): "High vegetation desiccation; severe wildfire danger warnings active.",
    ("heat", "ecosystems", "CRITICAL"): "Extreme wildfire outbreak potential; catastrophic ecosystem thermal damage.",

    # FLOOD
    ("flood", "transport", "NORMAL"): "Clear roadways and transit networks; normal traffic flow.",
    ("flood", "transport", "LOW"): "Minor standing water on low-lying road shoulders.",
    ("flood", "transport", "MODERATE"): "Moderate roadway ponding; localized traffic delays and lane closures.",
    ("flood", "transport", "HIGH"): "Severe street flooding; major arterial road inundation and transit line suspensions.",
    ("flood", "transport", "CRITICAL"): "Widespread transport network submergence; structural road washouts and full closure.",

    ("flood", "infrastructure", "NORMAL"): "Urban storm drainage operating within capacity.",
    ("flood", "infrastructure", "LOW"): "Minor storm drain accumulation; no structural risk.",
    ("flood", "infrastructure", "MODERATE"): "Urban drainage capacity strain; localized basement and ground-level flooding.",
    ("flood", "infrastructure", "HIGH"): "Severe drainage inundation; structural flooding of commercial/residential buildings.",
    ("flood", "infrastructure", "CRITICAL"): "Critical infrastructure submergence; electrical grid and sewer inundation failure.",

    ("flood", "agriculture", "NORMAL"): "Optimal soil moisture for field operations.",
    ("flood", "agriculture", "LOW"): "Minor soil wetness; machinery access slightly delayed.",
    ("flood", "agriculture", "MODERATE"): "Waterlogging in low-lying cropland; risk of root hypoxia.",
    ("flood", "agriculture", "HIGH"): "Significant crop field submergence; soil erosion and standing water damage.",
    ("flood", "agriculture", "CRITICAL"): "Complete cropland flooding; severe topsoil washouts and total crop loss.",

    ("flood", "water", "NORMAL"): "Clean raw water intake; normal wastewater processing.",
    ("flood", "water", "LOW"): "Slight increase in runoff turbidity at treatment facilities.",
    ("flood", "water", "MODERATE"): "Elevated turbidity and urban runoff; stormwater overflow risk.",
    ("flood", "water", "HIGH"): "Severe stormwater runoff; contamination of drinking water sources and sewer overflow.",
    ("flood", "water", "CRITICAL"): "Water treatment facility submergence; widespread boil-water advisories and sewage inundation.",

    # DROUGHT
    ("drought", "agriculture", "NORMAL"): "Adequate soil moisture reserves for crop development.",
    ("drought", "agriculture", "LOW"): "Slight soil moisture deficit; minor irrigation adjustments needed.",
    ("drought", "agriculture", "MODERATE"): "Soil moisture depletion; crop growth stunting and reduced biomass.",
    ("drought", "agriculture", "HIGH"): "Severe soil moisture depletion; widespread crop wilting and irrigation cutbacks.",
    ("drought", "agriculture", "CRITICAL"): "Severe drought desiccation; widespread crop failure and agricultural crisis.",

    ("drought", "water", "NORMAL"): "Reservoir levels at or near seasonal capacity.",
    ("drought", "water", "LOW"): "Normal seasonal reservoir drawdown.",
    ("drought", "water", "MODERATE"): "Noticeable reservoir storage decline; voluntary water conservation advisories.",
    ("drought", "water", "HIGH"): "Low reservoir and groundwater levels; mandatory municipal water restrictions.",
    ("drought", "water", "CRITICAL"): "Depleted water supply reserves; emergency water hauling and strict rationing.",

    ("drought", "energy", "NORMAL"): "Full hydroelectric output and normal thermal power plant cooling.",
    ("drought", "energy", "LOW"): "Minor reductions in hydroelectric storage reserves.",
    ("drought", "energy", "MODERATE"): "Hydroelectric generation capacity reduced; power plant cooling constraints.",
    ("drought", "energy", "HIGH"): "Substantial hydroelectric curtailment; forced thermal power plant output reductions.",
    ("drought", "energy", "CRITICAL"): "Severe energy generation shortfall due to cooling water lack and low hydro head.",

    ("drought", "ecosystems", "NORMAL"): "Healthy vegetation and aquatic habitat levels.",
    ("drought", "ecosystems", "LOW"): "Slight vegetation stress in arid zones.",
    ("drought", "ecosystems", "MODERATE"): "Moderate ecological moisture stress; wetland shrinkage and streamflow reduction.",
    ("drought", "ecosystems", "HIGH"): "Severe streamflow depletion; fish mortality risks and dry canopy dieback.",
    ("drought", "ecosystems", "CRITICAL"): "Critical ecosystem collapse; dried riverbeds and severe habitat destruction.",
}


def _extract_hazard_risk(data: Any, hazard_name: str) -> HazardRisk:
    if isinstance(data, HazardRisk):
        return data
    if isinstance(data, dict):
        score = float(data.get("score", 0.0))
        level = str(data.get("level", get_severity_level(score)))
        factors = dict(data.get("contributing_factors", {}))
        explanation = str(data.get("explanation", ""))
        return HazardRisk(
            hazard=hazard_name,
            score=score,
            level=level,
            contributing_factors=factors,
            explanation=explanation,
        )
    raise TypeError(f"Invalid hazard risk object for {hazard_name}: {type(data)}")


def _parse_risk_input(risk_input: Any) -> tuple[str, str, float, Dict[str, HazardRisk]]:
    if isinstance(risk_input, RiskAssessment):
        return (
            risk_input.timestamp,
            risk_input.overall_level,
            risk_input.overall_score,
            risk_input.risks,
        )

    if isinstance(risk_input, dict):
        if "timestamp" not in risk_input or "risks" not in risk_input:
            raise ValueError("risk_input dict must contain 'timestamp' and 'risks' keys")

        timestamp = str(risk_input["timestamp"])
        risks_raw = risk_input["risks"]
        if not isinstance(risks_raw, dict) or not risks_raw:
            raise ValueError("'risks' must be a non-empty mapping of hazard risks")

        parsed_risks: Dict[str, HazardRisk] = {}
        for h_name, h_val in risks_raw.items():
            parsed_risks[h_name] = _extract_hazard_risk(h_val, h_name)

        overall_score = float(risk_input.get("overall_score", max(r.score for r in parsed_risks.values())))
        overall_level = str(risk_input.get("overall_level", get_severity_level(overall_score)))

        return timestamp, overall_level, overall_score, parsed_risks

    raise TypeError(f"Unsupported risk assessment input type: {type(risk_input)}")


def assess_sector_impacts(hazard_risk: HazardRisk) -> List[SectorImpact]:
    """Generate sector-level impact assessments for a specific hazard risk."""

    hazard = hazard_risk.hazard.lower()
    if hazard not in HAZARD_SECTORS:
        raise ValueError(f"Unsupported hazard type: {hazard_risk.hazard}")

    relevant_sectors = HAZARD_SECTORS[hazard]
    severity = hazard_risk.level
    score = hazard_risk.score

    # Extract driver descriptions from contributing factors
    drivers = [
        f"{factor.replace('_', ' ')} (weight={weight:.1f})"
        for factor, weight in hazard_risk.contributing_factors.items()
        if weight > 0
    ]
    if not drivers and hazard_risk.explanation:
        drivers = [hazard_risk.explanation]

    impacts: List[SectorImpact] = []
    for sector in relevant_sectors:
        template_key = (hazard, sector, severity)
        description = _IMPACT_TEMPLATES.get(
            template_key,
            f"{severity} impact on {sector} due to {hazard} risk score of {score:.1f}.",
        )

        impacts.append(
            SectorImpact(
                hazard=hazard,
                sector=sector,
                severity=severity,
                impact_description=description,
                contributing_drivers=list(drivers),
            )
        )

    return impacts


def assess_impacts(risk_input: Any) -> ImpactAssessment:
    """Master function: Generate sector-level impact assessments from a RiskAssessment."""

    timestamp, overall_level, overall_score, risks = _parse_risk_input(risk_input)

    all_sector_impacts: List[SectorImpact] = []
    for hazard_name in ("heat", "flood", "drought"):
        if hazard_name in risks:
            h_risk = risks[hazard_name]
            all_sector_impacts.extend(assess_sector_impacts(h_risk))

    # Highest impact severity across all sector impacts
    max_severity = overall_level
    affected_sectors = sorted(set(imp.sector for imp in all_sector_impacts if imp.severity != "NORMAL"))

    if affected_sectors:
        summary_str = (
            f"Overall impact level is {overall_level} ({overall_score:.1f}/100 score). "
            + f"Key affected sectors: {', '.join(affected_sectors)} across {len(all_sector_impacts)} total sector evaluations."
        )
    else:
        summary_str = f"Overall impact level is {overall_level} ({overall_score:.1f}/100 score). All sectors operating within normal parameters."

    return ImpactAssessment(
        timestamp=timestamp,
        overall_impact_level=overall_level,
        impacts=all_sector_impacts,
        summary=summary_str,
    )
