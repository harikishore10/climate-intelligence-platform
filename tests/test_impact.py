"""Unit tests for the Impact and Disruption Engine module."""

from __future__ import annotations

import unittest
from datetime import datetime

from src.intelligence.impact import (
    HAZARD_SECTORS,
    VALID_SECTORS,
    ImpactAssessment,
    SectorImpact,
    assess_impacts,
    assess_sector_impacts,
)
from src.intelligence.risk import HazardRisk, RiskAssessment, calculate_risk
from src.schemas.climate_schema import ClimateRecord


class ImpactEngineTests(unittest.TestCase):
    def test_relevant_and_irrelevant_sector_mappings(self) -> None:
        # Heat Hazard Relevance
        heat_risk = HazardRisk(
            hazard="heat",
            score=65.0,
            level="HIGH",
            contributing_factors={"current_temperature": 35.0},
            explanation="High temperature observed",
        )
        heat_impacts = assess_sector_impacts(heat_risk)
        heat_sectors = set(imp.sector for imp in heat_impacts)
        self.assertEqual(heat_sectors, set(HAZARD_SECTORS["heat"]))
        self.assertNotIn("transport", heat_sectors)
        self.assertNotIn("infrastructure", heat_sectors)

        # Flood Hazard Relevance
        flood_risk = HazardRisk(
            hazard="flood",
            score=75.0,
            level="HIGH",
            contributing_factors={"rainfall_intensity": 45.0},
            explanation="Heavy rainfall observed",
        )
        flood_impacts = assess_sector_impacts(flood_risk)
        flood_sectors = set(imp.sector for imp in flood_impacts)
        self.assertEqual(flood_sectors, set(HAZARD_SECTORS["flood"]))
        self.assertNotIn("outdoor_activity", flood_sectors)
        self.assertNotIn("ecosystems", flood_sectors)

        # Drought Hazard Relevance
        drought_risk = HazardRisk(
            hazard="drought",
            score=85.0,
            level="CRITICAL",
            contributing_factors={"soil_moisture_deficit": 40.0},
            explanation="Critical soil moisture deficit",
        )
        drought_impacts = assess_sector_impacts(drought_risk)
        drought_sectors = set(imp.sector for imp in drought_impacts)
        self.assertEqual(drought_sectors, set(HAZARD_SECTORS["drought"]))
        self.assertNotIn("transport", drought_sectors)
        self.assertNotIn("infrastructure", drought_sectors)

    def test_normal_risk_scenario(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="TestCity",
            latitude=12.0,
            longitude=77.0,
            temperature=22.0,
            humidity=50.0,
            pressure=1013.25,
            rainfall=0.0,
            wind_speed=3.0,
            wind_direction=180.0,
            aqi=45.0,
            pm25=15.0,
            pm10=25.0,
            soil_moisture=50.0,
        )
        risk_assessment = calculate_risk(record)
        impact_assessment = assess_impacts(risk_assessment)

        self.assertIsInstance(impact_assessment, ImpactAssessment)
        self.assertIn(impact_assessment.overall_impact_level, ("NORMAL", "LOW"))
        self.assertTrue(all(imp.severity in ("NORMAL", "LOW") for imp in impact_assessment.impacts))

    def test_low_and_moderate_risk_scenarios(self) -> None:
        mod_risk = RiskAssessment(
            timestamp="2024-06-01 14:00:00",
            overall_score=45.0,
            overall_level="MODERATE",
            risks={
                "heat": HazardRisk(
                    hazard="heat",
                    score=45.0,
                    level="MODERATE",
                    contributing_factors={"current_temperature": 25.0, "humidity_heat_index": 10.0},
                    explanation="Moderate heat risk",
                )
            },
            explanation="Moderate risk",
        )

        mod_impacts = assess_impacts(mod_risk)
        self.assertEqual(mod_impacts.overall_impact_level, "MODERATE")
        self.assertTrue(any(imp.severity == "MODERATE" for imp in mod_impacts.impacts))
        self.assertTrue(all("Moderate" in imp.impact_description or "elevated" in imp.impact_description.lower() or "increased" in imp.impact_description.lower() for imp in mod_impacts.impacts))

    def test_high_and_critical_risk_scenarios(self) -> None:
        crit_risk = RiskAssessment(
            timestamp="2024-07-20 18:00:00",
            overall_score=90.0,
            overall_level="CRITICAL",
            risks={
                "flood": HazardRisk(
                    hazard="flood",
                    score=90.0,
                    level="CRITICAL",
                    contributing_factors={"rainfall_intensity": 50.0, "soil_saturation": 25.0, "anomaly_signal": 15.0},
                    explanation="Extreme flood risk",
                )
            },
            explanation="Critical flood risk",
        )

        crit_impacts = assess_impacts(crit_risk)
        self.assertEqual(crit_impacts.overall_impact_level, "CRITICAL")
        self.assertTrue(any(imp.severity == "CRITICAL" for imp in crit_impacts.impacts))

        transport_imp = next(imp for imp in crit_impacts.impacts if imp.sector == "transport")
        self.assertEqual(transport_imp.severity, "CRITICAL")
        self.assertIn("submergence", transport_imp.impact_description.lower())

    def test_invalid_inputs(self) -> None:
        # None input
        with self.assertRaises(TypeError):
            assess_impacts(None)

        # Empty dict
        with self.assertRaises(ValueError):
            assess_impacts({})

        # Missing timestamp
        with self.assertRaises(ValueError):
            assess_impacts({"risks": {}})

        # Unsupported hazard in assess_sector_impacts
        invalid_risk = HazardRisk(hazard="volcano", score=50.0, level="MODERATE", contributing_factors={}, explanation="")
        with self.assertRaises(ValueError):
            assess_sector_impacts(invalid_risk)

    def test_output_schema_and_types(self) -> None:
        risk = RiskAssessment(
            timestamp="2024-06-01 12:00:00",
            overall_score=25.0,
            overall_level="LOW",
            risks={
                "heat": HazardRisk("heat", 25.0, "LOW", {"current_temperature": 20.0}, "Low heat"),
                "flood": HazardRisk("flood", 10.0, "NORMAL", {"rainfall_intensity": 5.0}, "Normal rain"),
                "drought": HazardRisk("drought", 15.0, "NORMAL", {"soil_moisture_deficit": 10.0}, "Normal moisture"),
            },
            explanation="Low overall risk",
        )

        assessment = assess_impacts(risk)

        self.assertIsInstance(assessment, ImpactAssessment)
        self.assertIsInstance(assessment.timestamp, str)
        self.assertIsInstance(assessment.overall_impact_level, str)
        self.assertIsInstance(assessment.summary, str)
        self.assertIsInstance(assessment.impacts, list)

        for imp in assessment.impacts:
            self.assertIsInstance(imp, SectorImpact)
            self.assertIn(imp.hazard, ("heat", "flood", "drought"))
            self.assertIn(imp.sector, VALID_SECTORS)
            self.assertIn(imp.severity, ("NORMAL", "LOW", "MODERATE", "HIGH", "CRITICAL"))
            self.assertIsInstance(imp.impact_description, str)
            self.assertIsInstance(imp.contributing_drivers, list)


if __name__ == "__main__":
    unittest.main()
