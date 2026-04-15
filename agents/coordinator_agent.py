"""
CoordinatorAgent: global decision maker.
- Aggregates reports from all RegionAgents
- Detects cross-region patterns (upstream surge â†’ downstream risk)
- Uses the terrain graph to propagate risk scores
- Issues system-wide alerts and evacuation recommendations
- Single instance per simulation session
"""
from typing import Dict, List
from core.schemas import (
    RiskLevel, AlertEvent, AlertSeverity,
    CoordinatorDecision, RegionConfig
)
from core.region_registry import registry


RISK_ORDER = [RiskLevel.NONE, RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]


def _risk_index(level: RiskLevel) -> int:
    return RISK_ORDER.index(level)


def _higher(a: RiskLevel, b: RiskLevel) -> RiskLevel:
    return a if _risk_index(a) >= _risk_index(b) else b


class CoordinatorAgent:
    def __init__(self):
        self._last_decision: CoordinatorDecision = None

    def process(self, timestep: int, region_reports: List[dict]) -> CoordinatorDecision:
        region_risks: Dict[str, RiskLevel] = {}
        alerts: List[AlertEvent] = []
        propagation_warnings: List[str] = []

        for report in region_reports:
            region_risks[report["region_id"]] = report["risk_level"]

        self._propagate_risks(region_risks, region_reports, propagation_warnings)

        global_risk = self._compute_global_risk(region_risks)

        alerts = self._generate_alerts(timestep, region_reports, region_risks)

        decision = CoordinatorDecision(
            timestep=timestep,
            global_risk=global_risk,
            region_risks=region_risks,
            alerts_issued=alerts,
            propagation_warnings=propagation_warnings
        )

        self._last_decision = decision
        return decision

    def _propagate_risks(
        self,
        region_risks: Dict[str, RiskLevel],
        reports: List[dict],
        warnings: List[str]
    ):
        high_upstream = [
            r["region_id"] for r in reports
            if r["risk_level"] in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        ]

        for region_id in high_upstream:
            downstream = registry.get_downstream(region_id)
            for ds in downstream:
                current = region_risks.get(ds.region_id, RiskLevel.NONE)
                if _risk_index(current) < _risk_index(RiskLevel.MEDIUM):
                    region_risks[ds.region_id] = RiskLevel.MEDIUM
                    warnings.append(
                        f"propagated_risk:{region_id}->{ds.region_id}"
                    )

    def _compute_global_risk(self, region_risks: Dict[str, RiskLevel]) -> RiskLevel:
        if not region_risks:
            return RiskLevel.NONE
        return max(region_risks.values(), key=lambda r: _risk_index(r))

    def _generate_alerts(
        self,
        timestep: int,
        reports: List[dict],
        region_risks: Dict[str, RiskLevel]
    ) -> List[AlertEvent]:
        alerts = []

        for report in reports:
            rid = report["region_id"]
            risk = region_risks.get(rid, RiskLevel.NONE)

            if risk == RiskLevel.CRITICAL:
                alerts.append(AlertEvent(
                    region_id=rid,
                    severity=AlertSeverity.EMERGENCY,
                    message=f"Critical flood depth {round(report['flood_max_m'], 2)}m in {rid}. Immediate action required.",
                    timestep=timestep
                ))
            elif risk == RiskLevel.HIGH:
                alerts.append(AlertEvent(
                    region_id=rid,
                    severity=AlertSeverity.CRITICAL,
                    message=f"High flood risk in {rid}. Max depth {round(report['flood_max_m'], 2)}m, trend: {report['trend']}.",
                    timestep=timestep
                ))
            elif report.get("rising_fast"):
                alerts.append(AlertEvent(
                    region_id=rid,
                    severity=AlertSeverity.WARNING,
                    message=f"Rapid water rise detected in {rid}. Monitor closely.",
                    timestep=timestep
                ))

        return alerts

    def last_decision(self) -> CoordinatorDecision:
        return self._last_decision


coordinator = CoordinatorAgent()