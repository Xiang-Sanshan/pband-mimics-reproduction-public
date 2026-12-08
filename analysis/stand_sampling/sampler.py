"""Author constrained LHS sampler, isolated from physical model and input cards.
Adapted from pinned author realistic_stands.py; see SAMPLING.md for exact scope.
"""
from __future__ import annotations
import math
import random
from dataclasses import dataclass
from typing import Any, Mapping
from .mass import (ACTIVE_AGB_BRANCH_INDICES,cm_to_m,compute_agb_components,
                   compute_single_trunk_agb_kg_m2,cylinder_volume_m3,g_cm3_to_kg_m3)
from .quantization import quantize
ACTIVE_TEMPERATE_BRANCH_INDICES=ACTIVE_AGB_BRANCH_INDICES

def _base_values(base_values):
    values=dict(base_values or {})
    values.update(TEMPERATE_ACTIVE_INPUT_OVERRIDES)
    return values

def _quantize_parameter_value(param_id,value):
    return quantize(param_id,value)

TRUNK_SIZE_PDF_MODE_SINGLE = 0.0
TEMPERATE_ACTIVE_INPUT_OVERRIDES: dict[str, float] = {'leaf.enabled': 1.0, 'trunk.dielectric_mode': 1.0, 'ground.dielectric_mode': 0.0, 'trunk.size_pdf_mode': TRUNK_SIZE_PDF_MODE_SINGLE}

@dataclass(frozen=True)
class DiameterClassConfig:
    name: str
    diameter_cm_range: tuple[float, float]
    trees_per_ha_range: tuple[float, float]
    clear_bole_height_m_range: tuple[float, float]
    live_crown_ratio_range: tuple[float, float]
    total_height_m_bounds: tuple[float, float]
    lai_range: tuple[float, float]
    leaf_thickness_cm_range: tuple[float, float]
    leaf_lma_kg_m2_range: tuple[float, float]
    weight: float

@dataclass(frozen=True)
class TemperateStandConfig:
    basal_area_m2_ha_bounds: tuple[float, float] = (10.0, 45.0)
    diameter_classes: tuple[DiameterClassConfig, ...] = (DiameterClassConfig('pole_young', (12.0, 20.0), (700.0, 1400.0), (6.0, 12.0), (0.35, 0.6), (8.0, 22.0), (2.0, 5.0), (0.02, 0.045), (0.04, 0.095), 0.25), DiameterClassConfig('mature_medium', (20.0, 32.0), (350.0, 900.0), (8.0, 16.0), (0.3, 0.55), (14.0, 30.0), (3.5, 6.8), (0.025, 0.055), (0.045, 0.12), 0.55), DiameterClassConfig('large_tree', (32.0, 45.0), (150.0, 500.0), (10.0, 20.0), (0.25, 0.5), (18.0, 35.0), (3.0, 6.5), (0.03, 0.06), (0.05, 0.12), 0.2))
    trunk_dry_density_g_cm3_range: tuple[float, float] = (0.42, 0.64)
    leaf_diameter_cm_range: tuple[float, float] = (4.0, 9.0)
    leaf_dry_density_g_cm3_bounds: tuple[float, float] = (0.08, 0.4)
    branch_woody_fraction_range: tuple[float, float] = (0.08, 0.2)
    agb_total_Mg_ha_bounds: tuple[float, float] = (55.0, 470.0)
TEMPERATE_STAND_CONFIG = TemperateStandConfig()
BRANCH_ORDER_MASS_FRACTIONS = {1: 0.45, 2: 0.3, 3: 0.17, 4: 0.08}
DIRECT_DIAMETER_SAMPLING = 'direct_diameter_temperate_broadleaf_stand'
AGB_STRATIFIED_500_SAMPLING = 'agb_stratified_500'
AGB_STRATA: tuple[tuple[str, float, float], ...] = (('agb_055_100', 55.0, 100.0), ('agb_100_160', 100.0, 160.0), ('agb_160_230', 160.0, 230.0), ('agb_230_320', 230.0, 320.0), ('agb_320_470', 320.0, 470.0))
AGB_STRATIFIED_500_QUOTAS: dict[str, dict[str, int]] = {'agb_055_100': {'pole_young': 85, 'mature_medium': 15, 'large_tree': 0}, 'agb_100_160': {'pole_young': 35, 'mature_medium': 55, 'large_tree': 10}, 'agb_160_230': {'pole_young': 5, 'mature_medium': 75, 'large_tree': 20}, 'agb_230_320': {'pole_young': 0, 'mature_medium': 70, 'large_tree': 30}, 'agb_320_470': {'pole_young': 0, 'mature_medium': 60, 'large_tree': 40}}
_LHS_DIMENSIONS = ('trunk_diameter_cm', 'trees_per_ha', 'clear_bole_height_m', 'live_crown_ratio', 'leaf_diameter_cm', 'leaf_thickness_cm', 'leaf_lma_kg_m2', 'lai', 'target_branch_fraction', 'trunk_dry_density')
STAND_SOURCES = ('MIMICS model paper: Ulaby et al. 1990, Michigan microwave canopy scattering model; user-provided PDF.', 'MIMICS legacy trunk/crown input semantics: mimics1_5a_user_friendly/data/trunk_and_gross_canopy.input', 'FAO Global Forest Resources Assessments: https://www.fao.org/forest-resources-assessment/en/', 'rFIA/FIA forest inventory context: https://arxiv.org/abs/1911.06302', 'ForestFit tree diameter distribution modeling: https://arxiv.org/abs/1911.11002', 'Vanclay diameter-height-stocking relationship: https://arxiv.org/abs/0904.1215', 'Basal area definition: https://en.wikipedia.org/wiki/Basal_area', 'Leaf area index definition: https://en.wikipedia.org/wiki/Leaf_area_index', 'Specific leaf area and LMA definition: https://en.wikipedia.org/wiki/Specific_leaf_area', 'Global wood density database: https://datadryad.org/stash/dataset/doi:10.5061/dryad.234', 'GEDI/SAR AGB context: https://arxiv.org/abs/2311.03067')

def build_temperate_stand_samples(sample_count: int=72, seed: int=20260619, *, base_values: Mapping[str, float] | None=None, config: TemperateStandConfig=TEMPERATE_STAND_CONFIG, sampling_strategy: str=DIRECT_DIAMETER_SAMPLING) -> list[dict[str, Any]]:
    """Build constrained temperate broadleaf/mixed stand samples for MIMICS.

    The sampler draws a MIMICS-equivalent trunk diameter directly from broad
    stand classes, then derives basal area only as a consistency check. This
    keeps diameter, tree density, crown layer height, leaf density, branch
    density, and dry AGB on a common stand-structure basis without using an
    unsupported height-diameter formula.
    """
    if sample_count < 1:
        raise ValueError('sample_count must be positive.')
    base = _base_values(base_values)
    rng = random.Random(seed)
    if sampling_strategy == AGB_STRATIFIED_500_SAMPLING:
        return _build_agb_stratified_500_samples(sample_count, seed, base, rng, config)
    if sampling_strategy != DIRECT_DIAMETER_SAMPLING:
        raise ValueError(f'Unsupported sampling strategy: {sampling_strategy}')
    rows: list[dict[str, Any]] = []
    attempts = 0
    max_attempts = max(2000, sample_count * 400)
    while len(rows) < sample_count and attempts < max_attempts:
        attempts += 1
        candidate = _draw_candidate(base, rng, config)
        if candidate is None:
            continue
        row = _accepted_sample_row(candidate, seed=seed, sample_index=len(rows) + 1, config=config, sampling_strategy=DIRECT_DIAMETER_SAMPLING)
        if row is None:
            continue
        rows.append(row)
    if len(rows) < sample_count:
        raise RuntimeError(f'Could only draw {len(rows)} valid temperate stand samples after {attempts} attempts.')
    return rows

def _build_agb_stratified_500_samples(sample_count: int, seed: int, base_values: dict[str, float], rng: random.Random, config: TemperateStandConfig) -> list[dict[str, Any]]:
    expected = sum((sum(class_quotas.values()) for class_quotas in AGB_STRATIFIED_500_QUOTAS.values()))
    if sample_count != expected:
        raise ValueError(f'{AGB_STRATIFIED_500_SAMPLING} requires sample_count={expected}.')
    classes = {item.name: item for item in config.diameter_classes}
    strata = {name: (low, high) for name, low, high in AGB_STRATA}
    rows: list[dict[str, Any]] = []
    for stratum_name, low, high in AGB_STRATA:
        for class_name, quota in AGB_STRATIFIED_500_QUOTAS[stratum_name].items():
            if quota == 0:
                continue
            accepted = _draw_lhs_quota_rows(base_values, rng, config, classes[class_name], quota, low, high, stratum_name, seed, len(rows) + 1)
            rows.extend(accepted)
    if len(rows) != expected:
        raise RuntimeError(f'Could only draw {len(rows)} of {expected} quota-constrained temperate stand samples.')
    return rows

def _draw_lhs_quota_rows(base_values: dict[str, float], rng: random.Random, config: TemperateStandConfig, diameter_class: DiameterClassConfig, quota: int, low: float, high: float, stratum_name: str, seed: int, first_sample_index: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    batch_index = 0
    while len(rows) < quota and batch_index < 24:
        batch_index += 1
        proposal_count = max(128, (quota - len(rows)) * 60)
        for unit_values in _latin_hypercube_unit_rows(proposal_count, _LHS_DIMENSIONS, rng):
            candidate = _draw_candidate(base_values, rng, config, diameter_class=diameter_class, unit_values=unit_values)
            row = _accepted_sample_row(candidate, seed=seed, sample_index=first_sample_index + len(rows), config=config, sampling_strategy=AGB_STRATIFIED_500_SAMPLING, agb_stratum=stratum_name, lhs_batch=batch_index)
            if row is None:
                continue
            total_agb = float(row['agb.total_Mg_ha'])
            in_stratum = low <= total_agb < high or (high == AGB_STRATA[-1][2] and low <= total_agb <= high)
            if not in_stratum:
                continue
            rows.append(row)
            if len(rows) == quota:
                return rows
    raise RuntimeError(f'Could not satisfy quota {quota} for {stratum_name}/{diameter_class.name}.')

def _latin_hypercube_unit_rows(count: int, dimensions: tuple[str, ...], rng: random.Random) -> list[dict[str, float]]:
    rows = [{dimension: 0.0 for dimension in dimensions} for _ in range(count)]
    for dimension in dimensions:
        strata = list(range(count))
        rng.shuffle(strata)
        for index, stratum in enumerate(strata):
            rows[index][dimension] = (stratum + rng.random()) / count
    return rows

def _accepted_sample_row(candidate: tuple[dict[str, float], dict[str, float]] | None, *, seed: int, sample_index: int, config: TemperateStandConfig, sampling_strategy: str, agb_stratum: str='', lhs_batch: int=0) -> dict[str, Any] | None:
    if candidate is None:
        return None
    values, stand = candidate
    components = compute_agb_components(values, active_branch_indices=ACTIVE_TEMPERATE_BRANCH_INDICES)
    if not _within(components.total_agb_Mg_ha, config.agb_total_Mg_ha_bounds):
        return None
    branch_woody_fraction = _safe_fraction(components.branch_agb_kg_m2, components.trunk_agb_kg_m2 + components.branch_agb_kg_m2)
    if not _within(branch_woody_fraction, config.branch_woody_fraction_range):
        return None
    quantized_basal_area = values['forest.canopy_density'] * 10000.0 * math.pi * (values['trunk.diameter_cm'] / 200.0) ** 2
    if not _within(quantized_basal_area, config.basal_area_m2_ha_bounds):
        return None
    return {'stand_sample_id': f'stand_{sample_index:03d}', 'seed': seed, 'sample_index': sample_index, 'sampling_strategy': sampling_strategy, 'stand.agb_stratum': agb_stratum, 'stand.lhs_batch': lhs_batch, 'sampling_sources': ' | '.join(STAND_SOURCES), 'active_branch_indices': ','.join((str(item) for item in ACTIVE_TEMPERATE_BRANCH_INDICES)), 'active_input_mode': 'leaf_enabled_trunk_ground_computed_dielectric_pdf_s0', 'stand.diameter_class': stand['diameter_class'], 'stand.trunk_diameter_cm': stand['trunk_diameter_cm'], 'stand.basal_area_m2_ha': stand['basal_area_m2_ha'], 'stand.mimics_basal_area_m2_ha': quantized_basal_area, 'stand.trees_per_ha': stand['trees_per_ha'], 'stand.clear_bole_height_m': stand['clear_bole_height_m'], 'stand.live_crown_ratio': stand['live_crown_ratio'], 'stand.crown_to_bole_ratio': stand['crown_to_bole_ratio'], 'stand.total_height_m': stand['total_height_m'], 'stand.crown_height_m': stand['crown_height_m'], 'stand.crown_ratio': stand['crown_height_m'] / stand['total_height_m'], 'stand.LAI': stand['LAI'], 'stand.leaf_area_m2': stand['leaf_area_m2'], 'stand.leaf_LMA_kg_m2': stand['leaf_LMA_kg_m2'], 'stand.derived_leaf_density_m3': stand['derived_leaf_density_m3'], 'stand.leaf_density_quantization_error_m3': values['leaf.density_m3'] - stand['derived_leaf_density_m3'], 'stand.target_branch_woody_fraction': stand['target_branch_woody_fraction'], 'stand.branch_woody_fraction': branch_woody_fraction, **_parameter_snapshot(values, _sample_parameter_ids()), **components.as_flat_dict()}

def _draw_candidate(base_values: dict[str, float], rng: random.Random, config: TemperateStandConfig, *, diameter_class: DiameterClassConfig | None=None, unit_values: Mapping[str, float] | None=None) -> tuple[dict[str, float], dict[str, float]] | None:
    diameter_class = diameter_class or _draw_diameter_class(rng, config)
    unit_values = unit_values or {}
    trunk_diameter_cm = _sample_uniform(unit_values, 'trunk_diameter_cm', rng, *diameter_class.diameter_cm_range)
    trees_per_ha = _sample_log_uniform(unit_values, 'trees_per_ha', rng, *diameter_class.trees_per_ha_range)
    trunk_height = _sample_uniform(unit_values, 'clear_bole_height_m', rng, *diameter_class.clear_bole_height_m_range)
    live_crown_ratio = _sample_uniform(unit_values, 'live_crown_ratio', rng, *diameter_class.live_crown_ratio_range)
    total_height = trunk_height / (1.0 - live_crown_ratio)
    if not _within(total_height, diameter_class.total_height_m_bounds):
        return None
    crown_height = total_height * live_crown_ratio
    crown_to_bole_ratio = live_crown_ratio / (1.0 - live_crown_ratio)
    basal_area = trees_per_ha * math.pi * (trunk_diameter_cm / 200.0) ** 2
    if not _within(basal_area, config.basal_area_m2_ha_bounds):
        return None
    leaf_diameter_cm = _sample_uniform(unit_values, 'leaf_diameter_cm', rng, *config.leaf_diameter_cm_range)
    leaf_thickness_cm = _sample_uniform(unit_values, 'leaf_thickness_cm', rng, *diameter_class.leaf_thickness_cm_range)
    leaf_lma = _sample_uniform(unit_values, 'leaf_lma_kg_m2', rng, *diameter_class.leaf_lma_kg_m2_range)
    leaf_thickness_m = cm_to_m(leaf_thickness_cm)
    leaf_dry_density_g_cm3 = leaf_lma / leaf_thickness_m / 1000.0
    if not _within(leaf_dry_density_g_cm3, config.leaf_dry_density_g_cm3_bounds):
        return None
    lai = _sample_uniform(unit_values, 'lai', rng, *diameter_class.lai_range)
    leaf_area_m2 = math.pi * (cm_to_m(leaf_diameter_cm) / 2.0) ** 2
    leaf_density_m3 = lai / (crown_height * leaf_area_m2)
    target_branch_fraction = _sample_uniform(unit_values, 'target_branch_fraction', rng, *config.branch_woody_fraction_range)
    trunk_dry_density = _sample_uniform(unit_values, 'trunk_dry_density', rng, *config.trunk_dry_density_g_cm3_range)
    values = dict(base_values)
    values.update(TEMPERATE_ACTIVE_INPUT_OVERRIDES)
    values.update({'forest.canopy_density': trees_per_ha / 10000.0, 'forest.crown_height_m': crown_height, 'trunk.diameter_cm': trunk_diameter_cm, 'trunk.height_m': trunk_height, 'trunk.dry_density': trunk_dry_density, 'leaf.density_m3': leaf_density_m3, 'leaf.diameter_cm': leaf_diameter_cm, 'leaf.thickness_cm': leaf_thickness_cm, 'leaf.dry_density': leaf_dry_density_g_cm3})
    if not _solve_branch_density_values(values, rng, target_branch_fraction):
        return None
    _quantize_values_for_mimics_input(values)
    quantized_leaf_area_m2 = math.pi * (cm_to_m(values['leaf.diameter_cm']) / 2.0) ** 2
    quantized_derived_leaf_density_m3 = lai / (values['forest.crown_height_m'] * quantized_leaf_area_m2)
    values['leaf.density_m3'] = _quantize_parameter_value('leaf.density_m3', quantized_derived_leaf_density_m3)
    stand = {'diameter_class': diameter_class.name, 'trunk_diameter_cm': trunk_diameter_cm, 'basal_area_m2_ha': basal_area, 'trees_per_ha': trees_per_ha, 'clear_bole_height_m': trunk_height, 'live_crown_ratio': live_crown_ratio, 'crown_to_bole_ratio': crown_to_bole_ratio, 'total_height_m': total_height, 'crown_height_m': crown_height, 'LAI': lai, 'leaf_area_m2': quantized_leaf_area_m2, 'leaf_LMA_kg_m2': leaf_lma, 'derived_leaf_density_m3': quantized_derived_leaf_density_m3, 'target_branch_woody_fraction': target_branch_fraction}
    return (values, stand)

def _solve_branch_density_values(values: dict[str, float], rng: random.Random, target_branch_fraction: float) -> bool:
    trunk_kg_m2 = compute_single_trunk_agb_kg_m2(values)
    target_branch_kg_m2 = trunk_kg_m2 * target_branch_fraction / (1.0 - target_branch_fraction)
    trunk_diameter_cm = values['trunk.diameter_cm']
    total_height = values['trunk.height_m'] + values['forest.crown_height_m']
    crown_height = values['forest.crown_height_m']
    trunk_density = values['trunk.dry_density']
    geometry = {1: (rng.uniform(0.11, 0.18), rng.uniform(0.16, 0.26)), 2: (rng.uniform(0.055, 0.095), rng.uniform(0.08, 0.16)), 3: (rng.uniform(0.025, 0.05), rng.uniform(0.035, 0.08)), 4: (rng.uniform(0.012, 0.03), rng.uniform(0.018, 0.05))}
    for index in ACTIVE_TEMPERATE_BRANCH_INDICES:
        diameter_factor, length_factor = geometry[index]
        diameter_cm = max(0.08, trunk_diameter_cm * diameter_factor)
        length_m = max(0.05, total_height * length_factor)
        dry_density = _clamp(trunk_density * rng.uniform(0.85, 1.05), 0.3, 0.8)
        order_target_kg_m2 = target_branch_kg_m2 * BRANCH_ORDER_MASS_FRACTIONS[index]
        per_branch_kg_m3 = cylinder_volume_m3(cm_to_m(diameter_cm), length_m) * g_cm3_to_kg_m3(dry_density)
        if per_branch_kg_m3 <= 0.0:
            return False
        density_m3 = order_target_kg_m2 / (crown_height * per_branch_kg_m3)
        if density_m3 <= 0.0 or density_m3 > 10000.0:
            return False
        values[f'branch{index}.density_m3'] = density_m3
        values[f'branch{index}.length_m'] = length_m
        values[f'branch{index}.diameter_cm'] = diameter_cm
        values[f'branch{index}.dry_density'] = dry_density
    return True

def _draw_diameter_class(rng: random.Random, config: TemperateStandConfig) -> DiameterClassConfig:
    total_weight = sum((max(0.0, item.weight) for item in config.diameter_classes))
    if total_weight <= 0.0:
        raise ValueError('diameter class weights must sum to a positive value.')
    threshold = rng.random() * total_weight
    cumulative = 0.0
    for item in config.diameter_classes:
        cumulative += max(0.0, item.weight)
        if threshold <= cumulative:
            return item
    return config.diameter_classes[-1]

def _sample_parameter_ids() -> tuple[str, ...]:
    return ('forest.canopy_density', 'forest.crown_height_m', 'trunk.diameter_cm', 'trunk.height_m', 'trunk.dry_density', 'trunk.size_pdf_mode', 'leaf.enabled', 'leaf.density_m3', 'leaf.diameter_cm', 'leaf.thickness_cm', 'leaf.dry_density', 'trunk.dielectric_mode', 'ground.dielectric_mode', *tuple((f'branch{index}.density_m3' for index in ACTIVE_TEMPERATE_BRANCH_INDICES)), *tuple((f'branch{index}.length_m' for index in ACTIVE_TEMPERATE_BRANCH_INDICES)), *tuple((f'branch{index}.diameter_cm' for index in ACTIVE_TEMPERATE_BRANCH_INDICES)), *tuple((f'branch{index}.dry_density' for index in ACTIVE_TEMPERATE_BRANCH_INDICES)))

def _parameter_snapshot(values: Mapping[str, float], parameter_ids: tuple[str, ...]) -> dict[str, float]:
    return {f'param.{param_id}': float(values[param_id]) for param_id in parameter_ids if param_id in values}

def _quantize_values_for_mimics_input(values: dict[str, float]) -> None:
    for param_id in _sample_parameter_ids():
        if param_id in values:
            values[param_id] = _quantize_parameter_value(param_id, float(values[param_id]))

def _log_uniform(rng: random.Random, low: float, high: float) -> float:
    return math.exp(rng.uniform(math.log(low), math.log(high)))

def _sample_uniform(unit_values: Mapping[str, float], name: str, rng: random.Random, low: float, high: float) -> float:
    unit = unit_values.get(name)
    if unit is None:
        return rng.uniform(low, high)
    return low + _clamp(float(unit), 0.0, 1.0) * (high - low)

def _sample_log_uniform(unit_values: Mapping[str, float], name: str, rng: random.Random, low: float, high: float) -> float:
    unit = unit_values.get(name)
    if unit is None:
        return _log_uniform(rng, low, high)
    return math.exp(math.log(low) + _clamp(float(unit), 0.0, 1.0) * (math.log(high) - math.log(low)))

def _within(value: float, bounds: tuple[float, float]) -> bool:
    return bounds[0] <= value <= bounds[1]

def _clamp(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)

def _safe_fraction(value: float, total: float) -> float:
    return value / total if total else 0.0
