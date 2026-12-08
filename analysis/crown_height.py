"""First-order layer transport with fixed optical operators and variable crown thickness."""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import jax
import jax.numpy as jnp
import numpy as np
from jax.scipy.linalg import expm

jax.config.update("jax_enable_x64", True)

STANDS = ("stand_025", "stand_147", "stand_251", "stand_464")
PATHS = ("DC", "CG", "GC", "GCG", "TG", "GT", "DG", "TOTAL")
POLS = ("HH", "HV", "VH", "VV")
DATA = Path(__file__).resolve().parents[1] / "data" / "crown_height"


class Operators(NamedTuple):
    crown_up: np.ndarray
    crown_down: np.ndarray
    trunk_up: np.ndarray
    trunk_down: np.ndarray
    crown_scattering: np.ndarray
    trunk_scattering: np.ndarray
    reflection: np.ndarray
    ground: np.ndarray
    trunk_height: float
    mu: float
    pi: float


@dataclass(frozen=True)
class CrownCase:
    stand_id: str
    reference_height_m: float
    optics: Operators


def load_case(source):
    """Load a bundled stand ID or a case JSON written in the documented basis."""
    file = DATA / (source + ".json") if isinstance(source, str) and source in STANDS else Path(source)
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    if data.get("schema") != "crown-height-optics-v1" or not isinstance(data.get("stand_id"), str):
        raise ValueError("Expected a crown-height-optics-v1 case with a stand_id")

    def matrix(key, shape=(4, 4)):
        values = np.asarray(data[key], dtype=np.float64)
        if values.shape != shape or not np.isfinite(values).all():
            raise ValueError(f"{key} must be a finite array of shape {shape}")
        values.setflags(write=False)
        return values

    def positive(key):
        value = float(data[key])
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f"{key} must be finite and positive")
        return value

    mu = positive("incidence_cosine")
    if mu > 1:
        raise ValueError("incidence_cosine must be at most one")
    optics = Operators(
        matrix("crown_up_extinction_per_m"), matrix("crown_down_extinction_per_m"),
        matrix("trunk_up_extinction_per_m"), matrix("trunk_down_extinction_per_m"),
        matrix("crown_scattering", (4, 4, 4)), matrix("trunk_scattering", (2, 4, 4)),
        matrix("ground_reflection"), matrix("ground_backscatter"),
        positive("trunk_height_m"), mu, positive("projection_pi"),
    )
    return CrownCase(data["stand_id"], positive("reference_height_m"), optics)


@lru_cache(maxsize=3)
def _quadrature(order):
    if order not in (8, 16, 32):
        raise ValueError("Use 8, 16 or 32 Gauss–Legendre nodes")
    nodes, weights = np.polynomial.legendre.leggauss(order)
    return (nodes + 1) / 2, weights / 2


def _transport(optics, thickness, nodes, weights):
    """Integrate scattering at fractional depths; return linear sigma0[path, polarization]."""
    def propagators(extinction, distance):
        depths = jnp.concatenate((nodes * distance, jnp.reshape(distance, (1,))))
        matrices = jax.vmap(lambda z: expm(-z * extinction / optics.mu))(depths)
        return matrices[:-1], matrices[-1]

    def integral(left, source, right, distance):
        return distance * jnp.einsum("s,sij,jk,skl->il", weights, left, source, right)

    u, U = propagators(optics.crown_up, thickness)
    d, D = propagators(optics.crown_down, thickness)
    t = optics.trunk_height
    tu, TU = propagators(optics.trunk_up, t)
    td, TD = propagators(optics.trunk_down, t)
    reflection = optics.reflection
    r_down_up = TD @ reflection @ TU
    r_up_down = TU @ reflection @ TD
    c = optics.crown_scattering

    # A reversed node array propagates over the complementary distance H-z.
    # The first two Stokes rows are intensities; their direction-reversal signs are +1.
    dc = integral(u, c[3], d, thickness)
    cg = U @ r_up_down @ integral(d[::-1], c[1], d, thickness)
    gc = integral(u[::-1], c[2], u, thickness) @ r_down_up @ D
    gcg = U @ r_down_up @ integral(d, c[0], u, thickness) @ r_up_down @ D
    tg = U @ TU @ reflection @ integral(td[::-1], optics.trunk_scattering[1], td, t) @ D
    gt = U @ integral(tu[::-1], optics.trunk_scattering[0], tu, t) @ reflection @ TD @ D
    dg = U @ TU @ optics.ground @ TD @ D

    terms = jnp.stack((dc, cg, gc, gcg, tg, gt, dg))
    # Receiver row and transmitter column in the V,H intensity block.
    power = 4 * optics.pi * terms[:, (1, 1, 0, 0), (1, 0, 1, 0)]
    return jnp.concatenate((power, power.sum(axis=0, keepdims=True)), axis=0)


_forward = jax.jit(_transport)


@jax.jit
def _forward_jvp(optics, thickness, nodes, weights):
    return jax.jvp(lambda h: _transport(optics, h, nodes, weights),
                   (thickness,), (jnp.ones_like(thickness),))


def _evaluate(case, height_m, order, kernel):
    height = case.reference_height_m if height_m is None else float(height_m)
    if not np.isfinite(height) or height <= 0:
        raise ValueError("Crown thickness in metres must be finite and positive")
    nodes, weights = _quadrature(order)
    cpu = jax.devices("cpu")[0]
    with jax.default_device(cpu):
        args = jax.device_put((case.optics, np.float64(height), nodes, weights), cpu)
        result = jax.tree_util.tree_map(np.asarray, kernel(*args))
    if not all(value.dtype == np.float64 and np.isfinite(value).all() for value in jax.tree_util.tree_leaves(result)):
        raise ArithmeticError("Nonfinite or non-binary64 transport result")
    return result


def forward(case, height_m=None, *, order=16):
    """Evaluate linear sigma0 on CPU. Axes follow PATHS and POLS."""
    return _evaluate(case, height_m, order, _forward)


def forward_jvp(case, height_m=None, *, order=16):
    """Return (linear sigma0, d_sigma0/dH per metre, d_sigma0/d_eta) with H=H0(1+eta)."""
    value, per_m = _evaluate(case, height_m, order, _forward_jvp)
    return value, per_m, case.reference_height_m * per_m
