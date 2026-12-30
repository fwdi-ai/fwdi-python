"""Optional PyTorch distributed benchmark harness helper for `fwdi bench --harness pytorch` (`ENG-10856`).

SDK-only module (zero Python CLI commands per the Rust-only CLI contract `ENG-10290`). Invoked by
native `fwdi bench run --harness pytorch` on GPU hosts where PyTorch is already installed, emitting
canonical `forward.bench.v1` JSON collective metrics with slowest-rank median aggregation.
"""

from __future__ import annotations

import statistics
import time
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class PyTorchCollectivePoint:
    """One ORNN Appendix A §A.2.3 PyTorch NCCL collective sweep measurement."""

    collective: str
    size_bytes: int
    world_size: int
    algbw_gbps: float
    busbw_gbps: float
    median_ms: float
    verified: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_busbw_factor(collective: str, world_size: int) -> float:
    """Return canonical NCCL BusBW scaling factor for `collective` across `world_size` ranks."""
    n = max(int(world_size), 1)
    if n == 1:
        return 1.0
    norm = collective.strip().lower().replace("-", "_")
    if norm == "all_reduce":
        return 2.0 * (n - 1) / n
    if norm in {"all_gather", "reduce_scatter", "alltoall"}:
        return (n - 1) / n
    if norm in {"broadcast", "sendrecv"}:
        return 1.0
    raise ValueError(f"Unsupported collective {collective!r}")


def aggregate_slowest_rank_busbw(
    *,
    collective: str,
    size_bytes: int,
    world_size: int,
    per_rank_durations_ms: list[float],
    verified: bool = True,
) -> PyTorchCollectivePoint:
    """Compute ORNN §A.2.3 slowest-rank median AlgBW and BusBW from per-rank durations."""
    if not per_rank_durations_ms or any(d <= 0 for d in per_rank_durations_ms):
        raise ValueError("per_rank_durations_ms must be non-empty positive durations")
    slowest_ms = max(per_rank_durations_ms)
    median_ms = statistics.median(per_rank_durations_ms)
    algbw_gbps = (float(size_bytes) / (slowest_ms / 1000.0)) / 1e9
    busbw_gbps = algbw_gbps * compute_busbw_factor(collective, world_size)
    return PyTorchCollectivePoint(
        collective=collective,
        size_bytes=int(size_bytes),
        world_size=int(world_size),
        algbw_gbps=round(algbw_gbps, 4),
        busbw_gbps=round(busbw_gbps, 4),
        median_ms=round(median_ms, 4),
        verified=verified,
    )


def run_pytorch_allreduce_probe(
    *,
    size_bytes: int = 67_108_864,
    warmup_iters: int = 3,
    measure_iters: int = 10,
) -> PyTorchCollectivePoint:
    """Run an optional `torch.distributed` NCCL `all_reduce` sweep when PyTorch + CUDA are present."""
    import importlib

    try:
        torch: Any = importlib.import_module("torch")
        dist: Any = importlib.import_module("torch.distributed")
    except ImportError as exc:
        raise RuntimeError(
            "PyTorch harness requested but `torch` is not installed in this Python environment. "
            "Use the native Rust `nccl-tests` harness (`--harness nccl-tests`) or install PyTorch."
        ) from exc

    if not torch.cuda.is_available() or not dist.is_initialized():
        raise RuntimeError("torch.cuda and an initialized torch.distributed process group are required")

    world_size = dist.get_world_size()
    num_elems = max(size_bytes // 2, 1)
    tensor = torch.ones(num_elems, dtype=torch.bfloat16, device="cuda")

    for _ in range(max(warmup_iters, 0)):
        dist.all_reduce(tensor)
    torch.cuda.synchronize()

    samples_ms: list[float] = []
    for _ in range(max(measure_iters, 1)):
        tensor.fill_(1.0)
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        dist.all_reduce(tensor)
        torch.cuda.synchronize()
        samples_ms.append((time.perf_counter() - t0) * 1000.0)

    expected = float(world_size)
    verified = bool(
        torch.allclose(
            tensor[: min(num_elems, 1024)].float(), torch.full((min(num_elems, 1024),), expected, device="cuda")
        )
    )
    return aggregate_slowest_rank_busbw(
        collective="all_reduce",
        size_bytes=num_elems * 2,
        world_size=world_size,
        per_rank_durations_ms=samples_ms,
        verified=verified,
    )
