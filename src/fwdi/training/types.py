"""Typed request/response models and error hierarchy for Forward Intelligence Training Primitives."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

PrimitiveBackendId = Literal[
    "in_memory",
    "local_gpu",
    "kueue_gpu",
    "modal_serverless",
    "hybrid_sampler",
    "external_spindle",
]
SamplerBackendId = Literal[
    "in_memory",
    "local",
    "modal_model_api",
    "modal_sglang_lora",
    "gke_vllm_lora",
    "hybrid_sampler",
]
PlacementPolicy = Literal["packed_lora", "dedicated_session"]
TuningMode = Literal["lora", "full"]
VerifierBoundary = Literal["caller_sdk", "forward_sandbox"]
LossFunction = Literal[
    "cross_entropy",
    "importance_sampling",
    "ppo",
    "grpo",
    "dapo",
    "cispo",
    "dro",
    "orpo",
]
SessionStatus = Literal[
    "creating",
    "active",
    "parking",
    "parked",
    "resuming",
    "closing",
    "closed",
    "failed",
    "evicted",
]
FutureOperation = Literal[
    "forward_backward",
    "optim_step",
    "sample",
    "save_state",
    "load_state",
    "save_weights_for_sampler",
    "park",
    "resume",
]
FutureStatus = Literal[
    "queued",
    "running",
    "succeeded",
    "failed",
    "cancelled",
    "dependency_failed",
]

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TOKEN_SECRET_RE = re.compile(r"\b(?:fwk|axk|sk|ak|as)[_-][A-Za-z0-9._-]{6,}\b")
_FORBIDDEN_CODE_KEYS: frozenset[str] = frozenset(
    {
        "python_code",
        "pythonCode",
        "custom_loss_code",
        "customLossCode",
        "loss_callback",
        "lossCallback",
        "exec_script",
        "execScript",
        "pickle",
        "cloudpickle",
        "bytecode",
    }
)
_SUPPORTED_LOSS_FN_INPUT_KEYS: frozenset[str] = frozenset(
    {
        "target_tokens",
        "targetTokens",
        "weights",
        "advantages",
        "logprobs",
        "ref_logprobs",
        "refLogprobs",
        "rejected_input_tokens",
        "rejectedInputTokens",
        "rejected_target_tokens",
        "rejectedTargetTokens",
        "rejected_weights",
        "rejectedWeights",
    }
)


def scrub_secret_text(text: str, *, secrets: Iterable[str] = ()) -> str:
    """Scrub caller credentials and key-shaped tokens before surfacing errors."""
    cleaned = text
    for secret in secrets:
        s = secret.strip()
        if len(s) >= 4:
            cleaned = cleaned.replace(s, "[REDACTED]")
    return _TOKEN_SECRET_RE.sub("[REDACTED]", cleaned)


class ForwardTrainingError(RuntimeError):
    """Base error raised by Forward Intelligence training primitive SDK clients."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str = "training_error",
        future_id: str | None = None,
        secrets: Iterable[str] = (),
    ) -> None:
        super().__init__(scrub_secret_text(message, secrets=secrets))
        self.status_code = status_code
        self.code = code
        self.future_id = future_id


class ForwardPolicyError(ForwardTrainingError):
    """Raised when a sovereignty, tenant isolation, or schema policy rejects a request."""


class ForwardBudgetExceededError(ForwardTrainingError):
    """Raised when a session exceeds its budget, token, or step ceiling (HTTP 402)."""


class ForwardSessionNotFoundError(ForwardTrainingError):
    """Raised when a session, future, or checkpoint is not found (HTTP 404)."""


class ForwardConflictError(ForwardTrainingError):
    """Raised on idempotency conflict or incompatible session lifecycle state (HTTP 409)."""


class ForwardBackendUnavailableError(ForwardTrainingError):
    """Raised when a training or sampling backend is unavailable or busy (HTTP 503)."""


class ForwardDependencyFailedError(ForwardTrainingError):
    """Raised when a pipelined optim_step aborts due to an upstream forward_backward failure."""


class ForwardFutureCancelledError(ForwardTrainingError):
    """Raised when awaiting a cancelled training primitive future."""


class ForwardTrainingTimeoutError(ForwardTrainingError):
    """Raised when waiting for a training primitive future exceeds the caller timeout."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, allow_inf_nan=False)


class _LenientResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, allow_inf_nan=False)


class TextTokensChunk(_StrictModel):
    """Text token-ID chunk inside a multimodal ``ModelInput``."""

    kind: Literal["tokens"] = "tokens"
    tokens: list[int] = Field(min_length=1)

    @field_validator("tokens")
    @classmethod
    def _validate_tokens(cls, value: list[int]) -> list[int]:
        if any(isinstance(t, bool) or t < 0 for t in value):
            raise ValueError("Token IDs must be non-negative integers")
        return value


class ImageRefChunk(_StrictModel):
    """Tenant-scoped multimodal image reference chunk (gs:// or s3:// + SHA-256)."""

    kind: Literal["image_ref"] = "image_ref"
    image_uri: str = Field(min_length=1, max_length=2048, validation_alias=AliasChoices("image_uri", "imageUri"))
    sha256: str = Field(min_length=64, max_length=64)
    mime_type: Literal["image/png", "image/jpeg", "image/webp"] = Field(
        default="image/png",
        validation_alias=AliasChoices("mime_type", "mimeType"),
    )
    expected_vision_tokens: int = Field(
        default=256,
        ge=1,
        le=65536,
        validation_alias=AliasChoices("expected_vision_tokens", "expectedVisionTokens"),
    )

    @field_validator("sha256")
    @classmethod
    def _validate_sha(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _SHA256_RE.fullmatch(cleaned):
            raise ValueError("sha256 must be a 64-character lowercase hex digest")
        return cleaned

    @field_validator("image_uri")
    @classmethod
    def _validate_uri(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme.lower() not in {"gs", "s3"} or not parsed.netloc:
            raise ValueError("image_uri must be a tenant-scoped gs:// or s3:// URI")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("image_uri must not contain credentials, query strings, or fragments")
        return cleaned


ModelInputChunk = Annotated[TextTokensChunk | ImageRefChunk, Field(discriminator="kind")]


class ModelInput(_StrictModel):
    """Extensible multimodal input supporting text token chunks and vision image references."""

    chunks: list[ModelInputChunk] = Field(min_length=1, max_length=256)

    @classmethod
    def from_ints(cls, tokens: Sequence[int]) -> ModelInput:
        """Create a text-only ``ModelInput`` from a sequence of non-negative token IDs."""
        return cls(chunks=[TextTokensChunk(tokens=[int(t) for t in tokens])])

    @property
    def total_input_tokens(self) -> int:
        return sum(
            len(chunk.tokens) if isinstance(chunk, TextTokensChunk) else chunk.expected_vision_tokens
            for chunk in self.chunks
        )

    @property
    def flat_text_tokens(self) -> list[int]:
        out: list[int] = []
        for chunk in self.chunks:
            if isinstance(chunk, TextTokensChunk):
                out.extend(chunk.tokens)
        return out


def _unwrap_tensor_sequence(raw: Any) -> list[Any]:
    """Coerce list/tuple, TensorData-like dicts (`{'data': [...]}`), or `.tolist()` arrays into a Python list."""
    if isinstance(raw, Mapping) and "data" in raw and isinstance(raw["data"], (list, tuple)):
        return list(raw["data"])
    tolist = getattr(raw, "tolist", None)
    if callable(tolist):
        converted = tolist()
        if isinstance(converted, list):
            return converted
    if isinstance(raw, (list, tuple)):
        return list(raw)
    raise ValueError(f"Expected sequence or TensorData-like value, got {type(raw).__name__}")


def _validate_code_free_mapping(mapping: Mapping[str, Any], *, field_name: str) -> None:
    for key in mapping:
        if str(key) in _FORBIDDEN_CODE_KEYS:
            raise ValueError(
                f"Arbitrary code or callback field {key!r} inside {field_name} is forbidden; "
                "Forward Intelligence executes strictly typed training primitives only"
            )


class Datum(_StrictModel):
    """Typed training datum compatible with both Forward native and Tinker-style `loss_fn_inputs`."""

    input_tokens: list[int] | None = Field(
        default=None,
        min_length=1,
        validation_alias=AliasChoices("input_tokens", "inputTokens"),
    )
    model_input: ModelInput | None = Field(
        default=None,
        validation_alias=AliasChoices("model_input", "modelInput"),
    )
    target_tokens: list[int] | None = Field(
        default=None,
        validation_alias=AliasChoices("target_tokens", "targetTokens"),
    )
    weights: list[float] | None = None
    advantages: list[float] | None = None
    logprobs: list[float] | None = None
    ref_logprobs: list[float] | None = Field(
        default=None,
        validation_alias=AliasChoices("ref_logprobs", "refLogprobs"),
    )
    rejected_input_tokens: list[int] | None = Field(
        default=None,
        min_length=1,
        validation_alias=AliasChoices("rejected_input_tokens", "rejectedInputTokens"),
    )
    rejected_target_tokens: list[int] | None = Field(
        default=None,
        min_length=1,
        validation_alias=AliasChoices("rejected_target_tokens", "rejectedTargetTokens"),
    )
    rejected_weights: list[float] | None = Field(
        default=None,
        validation_alias=AliasChoices("rejected_weights", "rejectedWeights"),
    )
    loss_fn_inputs: Mapping[str, Any] | None = Field(
        default=None,
        exclude=True,
        validation_alias=AliasChoices("loss_fn_inputs", "lossFnInputs"),
    )

    @model_validator(mode="before")
    @classmethod
    def _expand_tinker_loss_fn_inputs(cls, value: Any) -> Any:
        if not isinstance(value, Mapping):
            return value
        data = dict(value)
        _validate_code_free_mapping(data, field_name="datum")
        raw_lfi = data.pop("loss_fn_inputs", None)
        if raw_lfi is None:
            raw_lfi = data.pop("lossFnInputs", None)
        if raw_lfi is not None:
            if not isinstance(raw_lfi, Mapping):
                raise ValueError("loss_fn_inputs must be a mapping")
            _validate_code_free_mapping(raw_lfi, field_name="loss_fn_inputs")
            alias_map = {
                "target_tokens": "target_tokens",
                "targetTokens": "target_tokens",
                "weights": "weights",
                "advantages": "advantages",
                "logprobs": "logprobs",
                "ref_logprobs": "ref_logprobs",
                "refLogprobs": "ref_logprobs",
                "rejected_input_tokens": "rejected_input_tokens",
                "rejectedInputTokens": "rejected_input_tokens",
                "rejected_target_tokens": "rejected_target_tokens",
                "rejectedTargetTokens": "rejected_target_tokens",
                "rejected_weights": "rejected_weights",
                "rejectedWeights": "rejected_weights",
            }
            for k, v in raw_lfi.items():
                key = str(k)
                if key not in _SUPPORTED_LOSS_FN_INPUT_KEYS:
                    raise ValueError(f"Unsupported loss_fn_inputs key: {key!r}")
                canon = alias_map[key]
                unwrapped = _unwrap_tensor_sequence(v)
                if canon in data and data[canon] is not None and data[canon] != unwrapped:
                    raise ValueError(f"Conflicting direct field and loss_fn_inputs[{key!r}]")
                data[canon] = unwrapped
        return data

    @model_validator(mode="after")
    def _validate_shape(self) -> Datum:
        if self.input_tokens is None and self.model_input is None:
            raise ValueError("Supply either input_tokens or model_input")
        if self.input_tokens is not None and self.model_input is not None:
            raise ValueError("Supply either input_tokens or model_input, not both")
        if self.input_tokens is not None and any(isinstance(t, bool) or t < 0 for t in self.input_tokens):
            raise ValueError("input_tokens must contain non-negative integer token IDs")
        seq_len = len(self.input_tokens) if self.input_tokens is not None else self.model_input.total_input_tokens  # type: ignore[union-attr]
        for name, seq in (
            ("target_tokens", self.target_tokens),
            ("weights", self.weights),
            ("advantages", self.advantages),
            ("logprobs", self.logprobs),
            ("ref_logprobs", self.ref_logprobs),
        ):
            if seq is not None and len(seq) != seq_len:
                raise ValueError(f"{name} length ({len(seq)}) must match input length ({seq_len})")
        if self.rejected_input_tokens is None:
            if self.rejected_target_tokens is not None or self.rejected_weights is not None:
                raise ValueError("rejected_target_tokens and rejected_weights require rejected_input_tokens")
        else:
            if any(isinstance(t, bool) or t < 0 for t in self.rejected_input_tokens):
                raise ValueError("rejected_input_tokens must contain non-negative integer token IDs")
            rej_len = len(self.rejected_input_tokens)
            for name, seq in (
                ("rejected_target_tokens", self.rejected_target_tokens),
                ("rejected_weights", self.rejected_weights),
            ):
                if seq is not None and len(seq) != rej_len:
                    raise ValueError(f"{name} length ({len(seq)}) must match rejected_input_tokens length ({rej_len})")
        return self

    def to_wire_dict(self) -> dict[str, Any]:
        """Serialize into the strict Gateway ``PrimitiveDatum`` wire payload."""
        return self.model_dump(mode="json", exclude_none=True)


class BatchRef(_StrictModel):
    """Claim-check reference for large training batches uploaded to tenant GCS/S3."""

    batch_uri: str = Field(min_length=1, max_length=2048)
    batch_sha256: str = Field(min_length=64, max_length=64)
    format: Literal["arrow_ipc", "parquet", "safetensors", "jsonl_zstd"] = "parquet"
    byte_size: int = Field(ge=1, le=2 * 1024 * 1024 * 1024)
    num_datums: int = Field(ge=1, le=65536)
    estimated_input_tokens: int = Field(ge=1, le=64_000_000)
    estimated_target_tokens: int = Field(default=0, ge=0, le=64_000_000)

    @field_validator("batch_sha256")
    @classmethod
    def _validate_sha(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _SHA256_RE.fullmatch(cleaned):
            raise ValueError("batch_sha256 must be a 64-character lowercase hex digest")
        return cleaned


class LoRAConfig(_StrictModel):
    """LoRA adapter configuration for ``create_lora_training_client``."""

    rank: int = Field(default=32, ge=1, le=512)
    alpha: int | None = Field(default=None, ge=1, le=1024)
    dropout: float = Field(default=0.0, ge=0.0, le=0.5)
    seed: int = Field(default=42, ge=0)
    train_mlp: bool = True
    train_attn: bool = True
    train_unembed: bool = False
    freeze_moe_router: bool = True
    max_seq_length: int = Field(default=32768, ge=2, le=1_048_576)
    precision: Literal["auto", "bf16", "fp8", "fp32"] = "auto"
    gradient_checkpointing: bool = True


class AdamParams(_StrictModel):
    """Stateful AdamW hyperparameters for ``optim_step``."""

    learning_rate: float = Field(default=1e-4, gt=0.0)
    beta1: float = Field(default=0.9, ge=0.0, lt=1.0)
    beta2: float = Field(default=0.95, ge=0.0, lt=1.0)
    eps: float = Field(default=1e-8, gt=0.0)
    weight_decay: float = Field(default=0.0, ge=0.0)
    grad_clip_norm: float = Field(default=1.0, ge=0.0)
    lora_plus_lr_ratio: float = Field(default=1.0, ge=1.0, le=64.0)


class SamplingParams(_StrictModel):
    """Sampling decoding configuration for ``SamplingClient.sample``."""

    max_tokens: int = Field(default=256, ge=1, le=131_072)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    top_p: float = Field(default=1.0, gt=0.0, le=1.0)
    top_k: int | None = Field(default=None, ge=-1)
    stop: list[str] = Field(default_factory=list, max_length=16)
    seed: int | None = Field(default=None, ge=0)


class TokenUsage(_LenientResponse):
    """Token-based training & sampling usage telemetry."""

    train_input_tokens: int = 0
    train_target_tokens: int = 0
    sample_prompt_tokens: int = 0
    sample_completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    gpu_seconds_internal: float = 0.0

    @property
    def total_tokens(self) -> int:
        return (
            self.train_input_tokens
            + self.train_target_tokens
            + self.sample_prompt_tokens
            + self.sample_completion_tokens
        )


class AdapterSlotInfo(_LenientResponse):
    """Allocated adapter slot metadata returned on session creation."""

    pool_id: str
    slot_id: str
    placement_policy: PlacementPolicy = "packed_lora"
    base_model: str
    max_rank: int = 32
    vram_budget_mb: int = 512
    isolation_mode: str = "packed_lora_slot_barrier"
    base_weights_cache_mode: str = "read_only"
    shared_rw_tenant_volume: bool = False


class TrainingSession(_LenientResponse):
    """Durable Forward Intelligence training session metadata."""

    session_id: str
    training_client_id: str = ""
    tenant_id: str = ""
    base_model: str
    base_model_revision: str | None = None
    tuning_mode: TuningMode = "lora"
    backend: str
    sampler_backend: str
    placement_policy: PlacementPolicy = "packed_lora"
    verifier_boundary: VerifierBoundary = "caller_sdk"
    region: str = "us-central1"
    sovereign_only: bool = False
    adapter_slot: AdapterSlotInfo | None = None
    status: SessionStatus = "active"
    lora_config: LoRAConfig = Field(default_factory=LoRAConfig)
    next_seq_no: int = 1
    last_applied_seq_no: int = 0
    optimizer_step: int = 0
    lease_epoch: int = 1
    idle_ttl_seconds: int = 300
    max_budget_usd: float = 50.0
    spent_budget_usd: float = 0.0
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    active_checkpoint_uri: str | None = None
    last_sampler_adapter_name: str | None = None
    last_sampler_weights_uri: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: float = 0.0
    updated_at: float = 0.0
    last_activity_at: float = 0.0
    closed_at: float | None = None


class CheckpointInfo(_LenientResponse):
    """Persisted checkpoint or sampler-weight adapter metadata."""

    checkpoint_id: str
    tenant_id: str = ""
    session_id: str = ""
    kind: Literal["state", "sampler_weights", "promoted"] = "state"
    step: int = 0
    adapter_name: str | None = None
    storage_uri: str
    manifest_sha256: str = ""
    dsse_signature_ref: str | None = None
    base_model: str = ""
    base_model_revision: str | None = None
    gc_expires_at: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: float = 0.0


class BackendCapability(_LenientResponse):
    """Advertised capability envelope for one training execution backend."""

    backend_id: str
    display_name: str
    supported_tuning_modes: list[str] = Field(default_factory=list)
    supported_placement_policies: list[str] = Field(default_factory=list)
    supported_loss_fns: list[str] = Field(default_factory=list)
    supports_multimodal_inputs: bool = False
    supports_park_resume: bool = True
    preserves_accumulated_gradients_on_park: bool = False
    supports_lora_packing: bool = True
    is_external_saas: bool = False
    supported_regions: list[str] = Field(default_factory=list)
    max_model_params_billions: float = 754.0
    pricing_unit: str = "tokens"


class ServerCapabilities(_LenientResponse):
    """Response for ``GET /v1/training/capabilities``."""

    api_version: str = "v1"
    brand: str = "Forward Intelligence"
    default_backend: str
    pricing_model: str = "token_based"
    default_placement_policy: str = "packed_lora"
    verifier_boundaries: list[str] = Field(default_factory=list)
    max_inline_batch_bytes: int = 2 * 1024 * 1024
    max_datums_per_step: int = 512
    max_tokens_per_step: int = 1_048_576
    backends: list[BackendCapability] = Field(default_factory=list)


class FutureSnapshot(_LenientResponse):
    """Wire representation of a durable async training primitive future."""

    future_id: str
    tenant_id: str = ""
    session_id: str
    seq_no: int | None = None
    operation: FutureOperation
    idempotency_key: str | None = None
    status: FutureStatus = "queued"
    payload_uri: str | None = None
    payload_sha256: str | None = None
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    created_at: float = 0.0
    started_at: float | None = None
    completed_at: float | None = None

    @property
    def is_terminal(self) -> bool:
        return self.status in {"succeeded", "failed", "cancelled", "dependency_failed"}


class ForwardBackwardResult(_LenientResponse):
    """Typed output resolved from a ``forward_backward`` future."""

    loss: float
    loss_fn: str = "cross_entropy"
    grad_norm: float | None = None
    step: int = 0
    seq_no: int | None = None
    tokens_processed: int = 0
    accumulated_batches: int = 1
    mean_datum_logprobs: list[float] = Field(default_factory=list)
    per_datum_logprobs: list[list[float]] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> ForwardBackwardResult:
        res = dict(snap.result or {})
        raw_loss = res.get("loss")
        if raw_loss is None and isinstance(res.get("metrics"), Mapping):
            raw_loss = res["metrics"].get("loss")
        loss_val = float(raw_loss) if raw_loss is not None and math.isfinite(float(raw_loss)) else 0.0
        raw_gn = res.get("grad_norm")
        grad_norm = float(raw_gn) if raw_gn is not None and math.isfinite(float(raw_gn)) else None
        raw_metrics = res.get("metrics")
        metrics = dict(raw_metrics) if isinstance(raw_metrics, Mapping) else {}
        return cls(
            loss=loss_val,
            loss_fn=str(res.get("loss_fn") or "cross_entropy"),
            grad_norm=grad_norm,
            step=int(res.get("step", 0) or 0),
            seq_no=int(res["seq_no"]) if res.get("seq_no") is not None else snap.seq_no,
            tokens_processed=int(res.get("tokens_processed", snap.token_usage.total_tokens) or 0),
            accumulated_batches=int(res.get("accumulated_batches", 1) or 1),
            mean_datum_logprobs=[float(x) for x in (res.get("mean_datum_logprobs") or [])],
            per_datum_logprobs=[[float(v) for v in row] for row in (res.get("per_datum_logprobs") or [])],
            metrics=metrics,
            token_usage=snap.token_usage,
            raw=res,
        )


class OptimStepResult(_LenientResponse):
    """Typed output resolved from an ``optim_step`` future."""

    optimizer_step: int
    seq_no: int | None = None
    applied_batches: int = 0
    applied_grad_norm: float | None = None
    learning_rate: float | None = None
    weight_hash: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> OptimStepResult:
        res = dict(snap.result or {})
        step_val = res.get("step")
        if step_val is None:
            step_val = res.get("optimizer_step", 0)
        raw_gn = res.get("applied_grad_norm")
        gn = float(raw_gn) if raw_gn is not None and math.isfinite(float(raw_gn)) else None
        raw_lr = res.get("learning_rate")
        lr = float(raw_lr) if raw_lr is not None and math.isfinite(float(raw_lr)) else None
        raw_metrics = res.get("metrics")
        metrics = dict(raw_metrics) if isinstance(raw_metrics, Mapping) else {}
        return cls(
            optimizer_step=int(step_val or 0),
            seq_no=int(res["seq_no"]) if res.get("seq_no") is not None else snap.seq_no,
            applied_batches=int(res.get("applied_batches", 0) or 0),
            applied_grad_norm=gn,
            learning_rate=lr,
            weight_hash=str(res["weight_hash"]) if res.get("weight_hash") is not None else None,
            metrics=metrics,
            token_usage=snap.token_usage,
            raw=res,
        )


class SampleSequence(_LenientResponse):
    """One sampled completion returned by ``SamplingClient.sample``."""

    tokens: list[int] = Field(default_factory=list)
    logprobs: list[float] | None = None
    text: str | None = None
    stop_reason: str = "stop"


class SampleResult(_LenientResponse):
    """Typed output resolved from a ``sample`` future."""

    sequences: list[SampleSequence] = Field(default_factory=list)
    prompt_logprobs: list[float] | None = None
    sampler_backend: str = ""
    adapter_name: str | None = None
    sampler_weights_uri: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> SampleResult:
        res = dict(snap.result or {})
        seqs = [
            SampleSequence.model_validate(item) for item in (res.get("sequences") or []) if isinstance(item, Mapping)
        ]
        raw_plp = res.get("prompt_logprobs")
        prompt_lps = [float(x) for x in raw_plp] if isinstance(raw_plp, list) else None
        return cls(
            sequences=seqs,
            prompt_logprobs=prompt_lps,
            sampler_backend=str(res.get("sampler_backend") or ""),
            adapter_name=str(res["adapter_name"]) if res.get("adapter_name") else None,
            sampler_weights_uri=str(res["sampler_weights_uri"]) if res.get("sampler_weights_uri") else None,
            prompt_tokens=int(res.get("prompt_tokens", snap.token_usage.sample_prompt_tokens) or 0),
            completion_tokens=int(res.get("completion_tokens", snap.token_usage.sample_completion_tokens) or 0),
            token_usage=snap.token_usage,
            raw=res,
        )


class SaveStateResult(_LenientResponse):
    """Typed output resolved from a ``save_state`` future."""

    checkpoint_id: str = ""
    checkpoint_uri: str
    step: int = 0
    manifest_sha256: str = ""
    dsse_signature_ref: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> SaveStateResult:
        res = dict(snap.result or {})
        uri = str(res.get("checkpoint_uri") or res.get("path") or "")
        return cls(
            checkpoint_id=str(res.get("checkpoint_id") or ""),
            checkpoint_uri=uri,
            step=int(res.get("step", 0) or 0),
            manifest_sha256=str(res.get("manifest_sha256") or ""),
            dsse_signature_ref=str(res["dsse_signature_ref"]) if res.get("dsse_signature_ref") else None,
            raw=res,
        )


class LoadStateResult(_LenientResponse):
    """Typed output resolved from a ``load_state`` future."""

    checkpoint_uri: str
    optimizer_step: int = 0
    restore_optimizer: bool = True
    weight_hash: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> LoadStateResult:
        res = dict(snap.result or {})
        return cls(
            checkpoint_uri=str(res.get("checkpoint_uri") or ""),
            optimizer_step=int(res.get("optimizer_step", 0) or 0),
            restore_optimizer=bool(res.get("restore_optimizer", True)),
            weight_hash=str(res["weight_hash"]) if res.get("weight_hash") else None,
            raw=res,
        )


class SaveWeightsForSamplerResult(_LenientResponse):
    """Typed output resolved from a ``save_weights_for_sampler`` future."""

    checkpoint_id: str = ""
    adapter_name: str
    sampler_weights_uri: str
    step: int = 0
    manifest_sha256: str = ""
    dsse_signature_ref: str | None = None
    kind: str = "sampler_weights"
    raw: dict[str, Any] = Field(default_factory=dict)

    @property
    def path(self) -> str:
        """Tinker-compatible alias for ``sampler_weights_uri``."""
        return self.sampler_weights_uri

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> SaveWeightsForSamplerResult:
        res = dict(snap.result or {})
        uri = str(res.get("sampler_weights_uri") or res.get("weights_uri") or res.get("path") or "")
        return cls(
            checkpoint_id=str(res.get("checkpoint_id") or ""),
            adapter_name=str(res.get("adapter_name") or ""),
            sampler_weights_uri=uri,
            step=int(res.get("step", 0) or 0),
            manifest_sha256=str(res.get("manifest_sha256") or ""),
            dsse_signature_ref=str(res["dsse_signature_ref"]) if res.get("dsse_signature_ref") else None,
            kind=str(res.get("kind") or "sampler_weights"),
            raw=res,
        )


class ParkResult(_LenientResponse):
    """Typed output resolved from a ``park`` future."""

    status: str = "parked"
    checkpoint_uri: str = ""
    optimizer_step: int = 0
    manifest_sha256: str = ""
    reason: str = "caller_requested"
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> ParkResult:
        res = dict(snap.result or {})
        return cls(
            status=str(res.get("status") or "parked"),
            checkpoint_uri=str(res.get("checkpoint_uri") or ""),
            optimizer_step=int(res.get("optimizer_step", 0) or 0),
            manifest_sha256=str(res.get("manifest_sha256") or ""),
            reason=str(res.get("reason") or "caller_requested"),
            raw=res,
        )


class ResumeResult(_LenientResponse):
    """Typed output resolved from a ``resume`` future."""

    status: str = "active"
    restored_checkpoint_uri: str | None = None
    optimizer_step: int = 0
    slot_id: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_future(cls, snap: FutureSnapshot) -> ResumeResult:
        res = dict(snap.result or {})
        uri = res.get("restored_checkpoint_uri")
        return cls(
            status=str(res.get("status") or "active"),
            restored_checkpoint_uri=str(uri) if uri else None,
            optimizer_step=int(res.get("optimizer_step", 0) or 0),
            slot_id=str(res["slot_id"]) if res.get("slot_id") else None,
            raw=res,
        )


__all__ = [
    "AdamParams",
    "AdapterSlotInfo",
    "BackendCapability",
    "BatchRef",
    "CheckpointInfo",
    "Datum",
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
    "FutureOperation",
    "FutureSnapshot",
    "FutureStatus",
    "ImageRefChunk",
    "LoRAConfig",
    "LoadStateResult",
    "LossFunction",
    "ModelInput",
    "ModelInputChunk",
    "OptimStepResult",
    "ParkResult",
    "PlacementPolicy",
    "PrimitiveBackendId",
    "ResumeResult",
    "SampleResult",
    "SampleSequence",
    "SamplerBackendId",
    "SamplingParams",
    "SaveStateResult",
    "SaveWeightsForSamplerResult",
    "ServerCapabilities",
    "SessionStatus",
    "TextTokensChunk",
    "TokenUsage",
    "TrainingSession",
    "TuningMode",
    "VerifierBoundary",
    "scrub_secret_text",
]
