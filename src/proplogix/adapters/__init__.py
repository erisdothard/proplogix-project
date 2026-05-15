"""County adapters and the registry that maps county_code to adapter class."""

from __future__ import annotations

from proplogix.adapters.base import Adapter
from proplogix.adapters.miami_dade import MiamiDadeAdapter
from proplogix.adapters.sarasota import SarasotaAdapter

ADAPTER_REGISTRY: dict[str, type[Adapter]] = {
    "sarasota_fl": SarasotaAdapter,
    "miami_dade_fl": MiamiDadeAdapter,
}


def get_adapter(county_code: str) -> Adapter:
    """Look up and instantiate the adapter for a given county code."""
    if county_code not in ADAPTER_REGISTRY:
        raise ValueError(
            f"No adapter registered for county_code={county_code!r}. "
            f"Available: {sorted(ADAPTER_REGISTRY)}",
        )
    return ADAPTER_REGISTRY[county_code]()


__all__ = ["ADAPTER_REGISTRY", "Adapter", "get_adapter"]
