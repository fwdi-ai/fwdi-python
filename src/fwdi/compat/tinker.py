"""Drop-in Tinker-compatible SDK surface backed by Forward Intelligence Training Primitives.

Migrate existing Tinker training scripts with a single import change:

    from fwdi.compat import tinker

    service = tinker.ServiceClient(base_url="https://api.fwdi.ai", api_key="...")
    tc = service.create_lora_training_client(base_model="Qwen/Qwen3.8-27B", rank=32)
    fb = tc.forward_backward(batch, loss_fn="cross_entropy")
    opt = tc.optim_step(tinker.types.AdamParams(learning_rate=1e-4))
    fb_res, opt_res = fb.result(), opt.result()
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from fwdi.training.client import (
    APIFuture,
    AsyncAPIFuture,
    AsyncSamplingClient,
    AsyncTrainingClient,
    SamplingClient,
    TrainingClient,
)
from fwdi.training.client import (
    AsyncServiceClient as _BaseAsyncServiceClient,
)
from fwdi.training.client import (
    ServiceClient as _BaseServiceClient,
)
from fwdi.training.types import (
    AdamParams,
    BatchRef,
    CheckpointInfo,
    Datum,
    ForwardBackendUnavailableError,
    ForwardBackwardResult,
    ForwardBudgetExceededError,
    ForwardConflictError,
    ForwardDependencyFailedError,
    ForwardFutureCancelledError,
    ForwardPolicyError,
    ForwardSessionNotFoundError,
    ForwardTrainingError,
    ForwardTrainingTimeoutError,
    FutureSnapshot,
    ImageRefChunk,
    LoadStateResult,
    LoRAConfig,
    ModelInput,
    OptimStepResult,
    ParkResult,
    ResumeResult,
    SampleResult,
    SampleSequence,
    SamplingParams,
    SaveStateResult,
    SaveWeightsForSamplerResult,
    ServerCapabilities,
    TextTokensChunk,
    TokenUsage,
    TrainingSession,
)

# Tinker naming aliases
EncodedTextChunk = TextTokensChunk
ImageChunk = ImageRefChunk


class ServiceClient(_BaseServiceClient):
    """Tinker-compatible ``ServiceClient`` targeting Forward Intelligence ``/v1/tinker`` or ``/v1/training``."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("route_prefix", "/v1/tinker")
        super().__init__(*args, **kwargs)


class AsyncServiceClient(_BaseAsyncServiceClient):
    """Async Tinker-compatible ``AsyncServiceClient`` targeting Forward Intelligence."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("route_prefix", "/v1/tinker")
        super().__init__(*args, **kwargs)


types = SimpleNamespace(
    AdamParams=AdamParams,
    BatchRef=BatchRef,
    CheckpointInfo=CheckpointInfo,
    Datum=Datum,
    EncodedTextChunk=EncodedTextChunk,
    ForwardBackwardResult=ForwardBackwardResult,
    FutureSnapshot=FutureSnapshot,
    ImageChunk=ImageChunk,
    ImageRefChunk=ImageRefChunk,
    LoRAConfig=LoRAConfig,
    LoadStateResult=LoadStateResult,
    ModelInput=ModelInput,
    OptimStepResult=OptimStepResult,
    ParkResult=ParkResult,
    ResumeResult=ResumeResult,
    SampleResult=SampleResult,
    SampleSequence=SampleSequence,
    SamplingParams=SamplingParams,
    SaveStateResult=SaveStateResult,
    SaveWeightsForSamplerResult=SaveWeightsForSamplerResult,
    ServerCapabilities=ServerCapabilities,
    TextTokensChunk=TextTokensChunk,
    TokenUsage=TokenUsage,
    TrainingSession=TrainingSession,
)

__all__ = [
    "APIFuture",
    "AdamParams",
    "AsyncAPIFuture",
    "AsyncSamplingClient",
    "AsyncServiceClient",
    "AsyncTrainingClient",
    "BatchRef",
    "CheckpointInfo",
    "Datum",
    "EncodedTextChunk",
    "ForwardBackendUnavailableError",
    "ForwardBackwardResult",
    "ForwardBudgetExceededError",
    "ForwardConflictError",
    "ForwardDependencyFailedError",
    "ForwardFutureCancelledError",
    "ForwardPolicyError",
    "ForwardSessionNotFoundError",
    "ForwardTrainingError",
    "ForwardTrainingTimeoutError",
    "FutureSnapshot",
    "ImageChunk",
    "ImageRefChunk",
    "LoRAConfig",
    "LoadStateResult",
    "ModelInput",
    "OptimStepResult",
    "ParkResult",
    "ResumeResult",
    "SampleResult",
    "SampleSequence",
    "SamplingClient",
    "SamplingParams",
    "SaveStateResult",
    "SaveWeightsForSamplerResult",
    "ServerCapabilities",
    "ServiceClient",
    "TextTokensChunk",
    "TokenUsage",
    "TrainingClient",
    "TrainingSession",
    "types",
]
