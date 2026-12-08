"""Author dry-mass geometry formulas only; PDF_S=0, no EM implementation."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Any, Mapping, Iterable
KG_M2_TO_MG_HA=10.0
ACTIVE_AGB_BRANCH_INDICES=(1,2,3,4)
SUPPORTED_TRUNK_SIZE_MODES={0.0}
@dataclass(frozen=True)
class AgbComponents:
    trunk_agb_kg_m2: float
    branch_agb_kg_m2: float
    leaf_agb_kg_m2: float
    needle_agb_kg_m2: float
    old_no_needle_agb_kg_m2: float
    total_agb_kg_m2: float
    total_agb_Mg_ha: float
    branch_order_agb_kg_m2: dict[int, float]
    active_branch_indices: tuple[int, ...]
    trunk_size_pdf_mode: float
    trunk_size_pdf_mode_label: str
    include_needle: bool

    @property
    def needle_agb_Mg_ha(self) -> float:
        return self.needle_agb_kg_m2 * KG_M2_TO_MG_HA

    @property
    def old_no_needle_agb_Mg_ha(self) -> float:
        return self.old_no_needle_agb_kg_m2 * KG_M2_TO_MG_HA

    @property
    def needle_fraction_of_final_agb(self) -> float:
        return _safe_fraction(self.needle_agb_kg_m2, self.total_agb_kg_m2)

    def as_flat_dict(self, prefix: str='agb') -> dict[str, Any]:
        row: dict[str, Any] = {f'{prefix}.trunk_kg_m2': self.trunk_agb_kg_m2, f'{prefix}.branch_kg_m2': self.branch_agb_kg_m2, f'{prefix}.leaf_kg_m2': self.leaf_agb_kg_m2, f'{prefix}.total_kg_m2': self.total_agb_kg_m2, f'{prefix}.total_Mg_ha': self.total_agb_Mg_ha, f'{prefix}.trunk_fraction': _safe_fraction(self.trunk_agb_kg_m2, self.total_agb_kg_m2), f'{prefix}.branch_fraction': _safe_fraction(self.branch_agb_kg_m2, self.total_agb_kg_m2), f'{prefix}.leaf_fraction': _safe_fraction(self.leaf_agb_kg_m2, self.total_agb_kg_m2), 'trunk_size_pdf_mode': self.trunk_size_pdf_mode, 'trunk_size_pdf_mode_label': self.trunk_size_pdf_mode_label, 'active_branch_indices': ','.join((str(index) for index in self.active_branch_indices))}
        for index in self.active_branch_indices:
            row[f'{prefix}.branch{index}_kg_m2'] = self.branch_order_agb_kg_m2.get(index, 0.0)
        if self.include_needle:
            row.update({f'{prefix}.needle_kg_m2': self.needle_agb_kg_m2, f'{prefix}.needle_Mg_ha': self.needle_agb_Mg_ha, f'{prefix}.old_no_needle_kg_m2': self.old_no_needle_agb_kg_m2, f'{prefix}.old_no_needle_Mg_ha': self.old_no_needle_agb_Mg_ha, f'{prefix}.needle_fraction_of_final': self.needle_fraction_of_final_agb})
        return row

def compute_agb_components(values: Mapping[str, Any], *, active_branch_indices: Iterable[int]=ACTIVE_AGB_BRANCH_INDICES, include_needle: bool=False) -> AgbComponents:
    """Compute dry above-ground biomass from MIMICS structural inputs.

    The result is a dry-mass areal density. Moisture terms are deliberately
    excluded because MIMICS gravimetric moisture controls dielectric behavior,
    not dry biomass.
    """
    branch_indices = tuple((int(index) for index in active_branch_indices))
    trunk_mode = float(_value(values, 'trunk.size_pdf_mode', default=0.0))
    if trunk_mode not in SUPPORTED_TRUNK_SIZE_MODES:
        raise ValueError(f'Unsupported trunk.size_pdf_mode={trunk_mode:g}; AGB supports only PDF_S=0 or PDF_S=1.')
    trunk_kg_m2 = compute_single_trunk_agb_kg_m2(values)
    trunk_label = 'PDF_S=0 specified single trunk diameter and height'
    branch_by_order = compute_branch_order_agb_kg_m2(values, active_branch_indices=branch_indices)
    branch_kg_m2 = sum(branch_by_order.values())
    leaf_kg_m2 = compute_leaf_agb_kg_m2(values)
    needle_kg_m2 = compute_needle_agb_kg_m2(values) if include_needle else 0.0
    old_no_needle_kg_m2 = trunk_kg_m2 + branch_kg_m2 + leaf_kg_m2
    total_kg_m2 = old_no_needle_kg_m2 + needle_kg_m2
    return AgbComponents(trunk_agb_kg_m2=trunk_kg_m2, branch_agb_kg_m2=branch_kg_m2, leaf_agb_kg_m2=leaf_kg_m2, needle_agb_kg_m2=needle_kg_m2, old_no_needle_agb_kg_m2=old_no_needle_kg_m2, total_agb_kg_m2=total_kg_m2, total_agb_Mg_ha=total_kg_m2 * KG_M2_TO_MG_HA, branch_order_agb_kg_m2=branch_by_order, active_branch_indices=branch_indices, trunk_size_pdf_mode=trunk_mode, trunk_size_pdf_mode_label=trunk_label, include_needle=include_needle)

def compute_single_trunk_agb_kg_m2(values: Mapping[str, Any]) -> float:
    tree_density_m2 = _required_float(values, 'forest.canopy_density')
    diameter_m = cm_to_m(_required_float(values, 'trunk.diameter_cm'))
    height_m = _required_float(values, 'trunk.height_m')
    dry_density_kg_m3 = g_cm3_to_kg_m3(_required_float(values, 'trunk.dry_density'))
    return tree_density_m2 * cylinder_volume_m3(diameter_m, height_m) * dry_density_kg_m3

def compute_branch_order_agb_kg_m2(values: Mapping[str, Any], *, active_branch_indices: Iterable[int]=ACTIVE_AGB_BRANCH_INDICES) -> dict[int, float]:
    crown_volume_m3_m2 = _required_float(values, 'forest.crown_height_m')
    output: dict[int, float] = {}
    for index in active_branch_indices:
        density_m3 = _required_float(values, f'branch{index}.density_m3')
        diameter_m = cm_to_m(_required_float(values, f'branch{index}.diameter_cm'))
        length_m = _required_float(values, f'branch{index}.length_m')
        dry_density_kg_m3 = g_cm3_to_kg_m3(_required_float(values, f'branch{index}.dry_density'))
        volume_density = density_m3 * cylinder_volume_m3(diameter_m, length_m)
        output[int(index)] = crown_volume_m3_m2 * volume_density * dry_density_kg_m3
    return output

def compute_leaf_agb_kg_m2(values: Mapping[str, Any]) -> float:
    crown_volume_m3_m2 = _required_float(values, 'forest.crown_height_m')
    leaf_density_m3 = _required_float(values, 'leaf.density_m3')
    diameter_m = cm_to_m(_required_float(values, 'leaf.diameter_cm'))
    thickness_m = cm_to_m(_required_float(values, 'leaf.thickness_cm'))
    dry_density_kg_m3 = g_cm3_to_kg_m3(_required_float(values, 'leaf.dry_density'))
    leaf_volume_m3 = equivalent_leaf_sheet_volume_m3(diameter_m, thickness_m)
    return crown_volume_m3_m2 * leaf_density_m3 * leaf_volume_m3 * dry_density_kg_m3

def compute_needle_agb_kg_m2(values: Mapping[str, Any]) -> float:
    """Dry needle mass using an equivalent cylinder, not the EM scatterer shape."""
    crown_height_m = _required_float(values, 'forest.crown_height_m')
    needle_density_m3 = _required_float(values, 'needle.density_m3')
    diameter_m = cm_to_m(_required_float(values, 'needle.diameter_cm'))
    length_m = cm_to_m(_required_float(values, 'needle.length_cm'))
    dry_density_kg_m3 = g_cm3_to_kg_m3(_required_float(values, 'needle.dry_density'))
    return crown_height_m * needle_density_m3 * cylinder_volume_m3(diameter_m, length_m) * dry_density_kg_m3

def equivalent_leaf_sheet_volume_m3(diameter_m: float, thickness_m: float) -> float:
    """Leaf volume for the code's equal-area square sheet representation."""
    return math.pi * (diameter_m / 2.0) ** 2 * thickness_m

def cylinder_volume_m3(diameter_m: float, length_m: float) -> float:
    return math.pi * (diameter_m / 2.0) ** 2 * length_m

def g_cm3_to_kg_m3(value: float) -> float:
    return float(value) * 1000.0

def cm_to_m(value: float) -> float:
    return float(value) / 100.0

def _required_float(values: Mapping[str, Any], key: str) -> float:
    value = _value(values, key)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'Parameter {key} must be numeric, got {value!r}') from exc

def _value(values: Mapping[str, Any], key: str, default: Any=None) -> Any:
    if key in values:
        return values[key]
    if default is not None:
        return default
    raise KeyError(f'Missing required AGB parameter: {key}')

def _safe_fraction(value: float, total: float) -> float:
    return value / total if total else 0.0
