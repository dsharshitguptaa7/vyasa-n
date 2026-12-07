"""
Central Registry of Operational VYASAᴺ Pillar Report Providers.
Integrates dynamic discovery with planned-module awareness without creating
fake providers or synthetic data for unimplemented modules like Rig Veda.
"""
from typing import Dict, List, Optional
from fastapi import HTTPException, status

from app.schemas.executive_report import PlannedPillarNotice
from app.services.reporting.contracts import BasePillarReportProvider


class PillarReportRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, BasePillarReportProvider] = {}

    def register(self, provider: BasePillarReportProvider) -> None:
        key = provider.pillar_key.strip().lower()
        self._providers[key] = provider

    def get(self, pillar_key: str) -> BasePillarReportProvider:
        key = (pillar_key or "").strip().lower()
        provider = self._providers.get(key)
        if not provider:
            available = ", ".join(sorted(self._providers.keys()))
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Pillar '{pillar_key}' is not registered or has no operational reporting provider. Available pillars: {available}",
            )
        return provider

    def list_providers(self) -> List[BasePillarReportProvider]:
        return sorted(
            self._providers.values(),
            key=lambda p: (p.display_order, p.pillar_key),
        )

    def get_planned_pillar_notices(self) -> List[PlannedPillarNotice]:
        """
        Inspects core VYASA module registry to transparently surface unimplemented/planned
        pillars (e.g. Rig Veda) in discovery without fabricating mock reporting providers.
        """
        notices: List[PlannedPillarNotice] = []
        try:
            from app.core.registry import DEFAULT_VEDA_MODULES

            for desc in DEFAULT_VEDA_MODULES:
                if not desc.is_enabled or desc.status.lower() == "planned":
                    if desc.module_key == "yajur_veda":
                        # Yajur Veda houses active ANUDAAN sub-module which is registered as yajur_veda_anudaan
                        continue
                    notices.append(
                        PlannedPillarNotice(
                            pillar_key=desc.module_key,
                            pillar_name=desc.name,
                            status=desc.status,
                            reason="Planned architectural boundary with zero operational database models or workflow records.",
                        )
                    )
        except Exception:
            pass
        return notices


pillar_report_registry = PillarReportRegistry()


def register_default_providers() -> PillarReportRegistry:
    """Idempotently registers all verified operational pillar providers."""
    from app.services.reporting.providers.nivaran_provider import NivaranReportProvider
    from app.services.reporting.providers.samiksha_provider import SamikshaReportProvider
    from app.services.reporting.providers.anudaan_provider import AnudaanReportProvider
    from app.services.reporting.providers.knowledge_centre_provider import (
        KnowledgeCentreReportProvider,
    )

    for provider_cls in (
        NivaranReportProvider,
        SamikshaReportProvider,
        AnudaanReportProvider,
        KnowledgeCentreReportProvider,
    ):
        provider = provider_cls()
        pillar_report_registry.register(provider)
    return pillar_report_registry
