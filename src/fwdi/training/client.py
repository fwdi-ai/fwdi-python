"""Official Forward Intelligence Training Primitives Python SDK (sync + async).

Supports identical user training scripts across local GPUs (`http://127.0.0.1:8080`)
and hosted Forward Intelligence (`https://api.fwdi.ai`), with non-blocking pipelined
``APIFuture`` submission (`forward_backward` + `optim_step`), cooperative cancellation,
and zero arbitrary code execution inside training containers.
"""

from __future__ import annotations

import asyncio
import math
import os
import time
from collections.abc import Callable, Generator, Mapping, Sequence
from typing import Any, Generic, Literal, Self, TypeVar

import httpx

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
    LoadStateResult,
    LoRAConfig,
    LossFunction,
    ModelInput,
    OptimStepResult,
    ParkResult,
    PlacementPolicy,
    PrimitiveBackendId,
    ResumeResult,
    SamplerBackendId,
    SampleResult,
    SamplingParams,
    SaveStateResult,
    SaveWeightsForSamplerResult,
    ServerCapabilities,
    SessionStatus,
    TrainingSession,
    TuningMode,
    VerifierBoundary,
    scrub_secret_text,
)

T = TypeVar("T")

RoutePrefix = Literal["/v1/training", "/v1/tinker"]


def _normalize_base_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    if cleaned.endswith("/v1"):
        cleaned = cleaned[:-3].rstrip("/")
    if not cleaned:
        raise ValueError("base_url must be a non-empty HTTP(S) URL")
    return cleaned


def _resolve_default_base_url(base_url: str | None) -> str:
    if base_url is not None and base_url.strip():
        return _normalize_base_url(base_url)
    for env_key in ("FWDI_BASE_URL", "FORWARD_API_BASE", "FORWARD_BASE_URL", "TINKER_API_BASE"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return _normalize_base_url(val)
    return "https://api.fwdi.ai"


def _resolve_default_api_key(api_key: str | None) -> str:
    if api_key is not None and api_key.strip():
        return api_key.strip()
    for env_key in ("FWDI_API_KEY", "FORWARD_API_KEY", "FORLEX_API_KEY", "TINKER_API_KEY"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return val
    return ""


def _resolve_default_org_id(org_id: str | None) -> str | None:
    if org_id is not None and org_id.strip():
        return org_id.strip()
    for env_key in ("FWDI_ORG_ID", "FORWARD_ORG_ID"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return val
    return None


def _build_headers(api_key: str, org_id: str | None) -> dict[str, str]:
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if org_id:
        headers["X-Organization-Id"] = org_id
        headers["X-Forward-Org-Id"] = org_id
    return headers


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return response.text[:500] or f"HTTP {response.status_code}"
    if isinstance(payload, Mapping):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()
        if isinstance(detail, list) and detail:
            return str(detail[0])
        if isinstance(payload.get("error"), Mapping):
            err_msg = payload["error"].get("message")
            if isinstance(err_msg, str) and err_msg.strip():
                return err_msg.strip()
        if isinstance(payload.get("message"), str) and payload["message"].strip():
            return payload["message"].strip()
    return response.text[:500] or f"HTTP {response.status_code}"


def _raise_for_http_error(response: httpx.Response, *, secrets: tuple[str, ...]) -> None:
    if 200 <= response.status_code < 300:
        return
    if 300 <= response.status_code < 400:
        raise ForwardPolicyError(
            f"Unexpected HTTP redirect ({response.status_code}); redirects are disabled to protect credentials",
            status_code=response.status_code,
            code="redirect_blocked",
            secrets=secrets,
        )
    detail = _extract_error_detail(response)
    code_num = response.status_code
    if code_num == 402:
        raise ForwardBudgetExceededError(detail, status_code=code_num, code="budget_exceeded", secrets=secrets)
    if code_num in {403, 422}:
        raise ForwardPolicyError(detail, status_code=code_num, code="policy_violation", secrets=secrets)
    if code_num == 404:
        raise ForwardSessionNotFoundError(detail, status_code=code_num, code="not_found", secrets=secrets)
    if code_num == 409:
        raise ForwardConflictError(detail, status_code=code_num, code="conflict", secrets=secrets)
    if code_num == 503:
        raise ForwardBackendUnavailableError(
            detail,
            status_code=code_num,
            code="backend_unavailable",
            secrets=secrets,
        )
    raise ForwardTrainingError(
        f"Training primitive API request failed (HTTP {code_num}): {detail}",
        status_code=code_num,
        code=f"http_{code_num}",
        secrets=secrets,
    )


def _raise_for_terminal_future_error(snap: FutureSnapshot, *, secrets: tuple[str, ...]) -> None:
    err = snap.error or {}
    msg = str(err.get("message") or f"Future {snap.future_id} ended with status={snap.status}")
    err_code = str(err.get("code") or snap.status)
    if snap.status == "dependency_failed":
        raise ForwardDependencyFailedError(msg, code=err_code, future_id=snap.future_id, secrets=secrets)
    if snap.status == "cancelled":
        raise ForwardFutureCancelledError(msg, code=err_code, future_id=snap.future_id, secrets=secrets)
    if snap.status == "failed":
        if err_code in {"budget_exceeded", "token_cap_exceeded", "step_cap_exceeded"}:
            raise ForwardBudgetExceededError(msg, code=err_code, future_id=snap.future_id, secrets=secrets)
        if err_code in {
            "cross_tenant_adapter",
            "cross_tenant_storage_uri",
            "sovereign_backend_forbidden",
            "sovereign_sampler_forbidden",
            "invalid_adapter_signature",
            "unsigned_adapter_manifest",
            "policy_violation",
        }:
            raise ForwardPolicyError(msg, code=err_code, future_id=snap.future_id, secrets=secrets)
        raise ForwardTrainingError(msg, code=err_code, future_id=snap.future_id, secrets=secrets)


def _validate_timeout(timeout: float | None) -> float | None:
    if timeout is None:
        return None
    if isinstance(timeout, bool) or not math.isfinite(timeout) or timeout < 0.0:
        raise ValueError("timeout must be a non-negative finite number of seconds or None")
    return float(timeout)


def _coerce_datum(item: Datum | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(item, Datum):
        return item.to_wire_dict()
    if isinstance(item, Mapping):
        return Datum.model_validate(item).to_wire_dict()
    raise TypeError(f"Expected Datum or mapping, got {type(item).__name__}")


def _build_create_session_payload(
    *,
    base_model: str,
    base_model_revision: str | None = None,
    tuning_mode: TuningMode = "lora",
    rank: int | None = None,
    alpha: int | None = None,
    lora_config: LoRAConfig | Mapping[str, Any] | None = None,
    backend: PrimitiveBackendId | None = None,
    sampler_backend: SamplerBackendId | None = None,
    placement_policy: PlacementPolicy | None = None,
    verifier_boundary: VerifierBoundary = "caller_sdk",
    checkpoint_uri: str | None = None,
    region: str = "us-central1",
    sovereign_only: bool = False,
    idle_ttl_seconds: int = 300,
    max_budget_usd: float = 50.0,
    max_total_tokens: int | None = None,
    max_steps: int | None = None,
    gpu_type: str | None = None,
    gpu_count: int | None = None,
    operation_id: str | None = None,
    metadata: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "base_model": base_model,
        "tuning_mode": tuning_mode,
        "verifier_boundary": verifier_boundary,
        "region": region,
        "sovereign_only": sovereign_only,
        "idle_ttl_seconds": idle_ttl_seconds,
        "max_budget_usd": max_budget_usd,
    }
    if base_model_revision is not None:
        payload["base_model_revision"] = base_model_revision
    if lora_config is not None:
        cfg = lora_config if isinstance(lora_config, LoRAConfig) else LoRAConfig.model_validate(lora_config)
        payload["lora_config"] = cfg.model_dump(mode="json", exclude_none=True)
    if rank is not None:
        payload["rank"] = int(rank)
    if alpha is not None:
        payload["alpha"] = int(alpha)
    if backend is not None:
        payload["backend"] = backend
    if sampler_backend is not None:
        payload["sampler_backend"] = sampler_backend
    if placement_policy is not None:
        payload["placement_policy"] = placement_policy
    if checkpoint_uri is not None:
        payload["checkpoint_uri"] = checkpoint_uri
    if max_total_tokens is not None:
        payload["max_total_tokens"] = int(max_total_tokens)
    if max_steps is not None:
        payload["max_steps"] = int(max_steps)
    if gpu_type is not None:
        payload["gpu_type"] = gpu_type
    if gpu_count is not None:
        payload["gpu_count"] = int(gpu_count)
    if operation_id is not None:
        payload["operation_id"] = operation_id
    if metadata:
        from fwdi.training.types import _validate_code_free_mapping

        _validate_code_free_mapping(metadata, field_name="metadata")
        payload["metadata"] = {str(k): str(v) for k, v in metadata.items()}
    return payload


def _build_forward_backward_payload(
    *,
    data: Sequence[Datum | Mapping[str, Any]] | None = None,
    batch_ref: BatchRef | Mapping[str, Any] | None = None,
    loss_fn: LossFunction = "cross_entropy",
    loss_fn_config: Mapping[str, float | int | bool | str] | None = None,
    operation_id: str | None = None,
) -> dict[str, Any]:
    if data is None and batch_ref is None:
        raise ValueError("Supply either inline 'data' or claim-check 'batch_ref'")
    if data is not None and batch_ref is not None:
        raise ValueError("Supply either inline 'data' or 'batch_ref', not both")
    payload: dict[str, Any] = {"loss_fn": loss_fn}
    if data is not None:
        payload["data"] = [_coerce_datum(item) for item in data]
    if batch_ref is not None:
        ref_model = batch_ref if isinstance(batch_ref, BatchRef) else BatchRef.model_validate(batch_ref)
        payload["batch_ref"] = ref_model.model_dump(mode="json", exclude_none=True)
    if loss_fn_config:
        from fwdi.training.types import _validate_code_free_mapping

        _validate_code_free_mapping(loss_fn_config, field_name="loss_fn_config")
        payload["loss_fn_config"] = dict(loss_fn_config)
    if operation_id is not None:
        payload["operation_id"] = operation_id
    return payload


def _build_sample_payload(
    *,
    prompt: Sequence[int] | ModelInput,
    num_samples: int = 1,
    sampling_params: SamplingParams | Mapping[str, Any] | None = None,
    compute_logprobs: bool = False,
    sampler_backend: SamplerBackendId | None = None,
    adapter_name: str | None = None,
    model_path: str | None = None,
    sampler_weights_uri: str | None = None,
    after_seq_no: int | None = None,
    operation_id: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "num_samples": int(num_samples),
        "compute_logprobs": bool(compute_logprobs),
    }
    if isinstance(prompt, ModelInput):
        payload["model_input"] = prompt.model_dump(mode="json", exclude_none=True)
    else:
        prompt_list = [int(t) for t in prompt]
        if not prompt_list or any(t < 0 for t in prompt_list):
            raise ValueError("prompt must be a non-empty sequence of non-negative integer token IDs")
        payload["prompt_tokens"] = prompt_list
    if sampling_params is not None:
        sp = (
            sampling_params
            if isinstance(sampling_params, SamplingParams)
            else SamplingParams.model_validate(sampling_params)
        )
        payload["sampling_params"] = sp.model_dump(mode="json", exclude_none=True)
    if sampler_backend is not None:
        payload["sampler_backend"] = sampler_backend
    if adapter_name is not None:
        payload["adapter_name"] = adapter_name
    if model_path is not None:
        payload["model_path"] = model_path
    if sampler_weights_uri is not None:
        payload["sampler_weights_uri"] = sampler_weights_uri
    if after_seq_no is not None:
        payload["after_seq_no"] = int(after_seq_no)
    if operation_id is not None:
        payload["operation_id"] = operation_id
    return payload


def _parse_prompt_logprobs(snap: FutureSnapshot) -> list[float]:
    parsed = SampleResult.from_future(snap)
    if parsed.prompt_logprobs is None:
        raise ForwardTrainingError(
            f"compute_logprobs future {snap.future_id!r} succeeded without returning prompt_logprobs",
            code="missing_prompt_logprobs",
            future_id=snap.future_id,
        )
    return list(parsed.prompt_logprobs)


def _collection_paths(route_prefix: RoutePrefix) -> tuple[str, str, str]:
    """Return ``(sessions_path, futures_path, capabilities_path)`` for the selected API prefix."""
    if route_prefix == "/v1/tinker":
        return "/v1/tinker/clients", "/v1/tinker/futures", "/v1/tinker/capabilities"
    return "/v1/training/sessions", "/v1/training/futures", "/v1/training/capabilities"


# ---------------------------------------------------------------------------
# Synchronous Futures & Clients
# ---------------------------------------------------------------------------


class APIFuture(Generic[T]):  # noqa: UP046
    """Handle for a durable asynchronous training primitive step (supports `.result()`, `.cancel()`, and `await`)."""

    def __init__(
        self,
        *,
        service: ServiceClient,
        snapshot: FutureSnapshot,
        parser: Callable[[FutureSnapshot], T],
    ) -> None:
        self._service = service
        self._snapshot = snapshot
        self._parser = parser
        self._resolved: bool = False
        self._cached_value: T | None = None
        self._cached_error: BaseException | None = None

    @property
    def future_id(self) -> str:
        return self._snapshot.future_id

    @property
    def session_id(self) -> str:
        return self._snapshot.session_id

    @property
    def seq_no(self) -> int | None:
        return self._snapshot.seq_no

    @property
    def operation(self) -> str:
        return self._snapshot.operation

    @property
    def snapshot(self) -> FutureSnapshot:
        return self._snapshot

    def status(self) -> FutureSnapshot:
        """Fetch the latest non-blocking snapshot of this future from the server."""
        self._snapshot = self._service._get_future(self.future_id, wait_seconds=0.0)
        return self._snapshot

    def cancel(self) -> FutureSnapshot:
        """Request cooperative cancellation of this queued or running future."""
        self._snapshot = self._service._cancel_future(self.future_id)
        return self._snapshot

    def result(self, timeout: float | None = None) -> T:
        """Block until the future reaches a terminal status and return its typed result."""
        max_wait = _validate_timeout(timeout)
        if self._resolved:
            if self._cached_error is not None:
                raise self._cached_error
            assert self._cached_value is not None
            return self._cached_value

        deadline = (time.monotonic() + max_wait) if max_wait is not None else None
        snap = self._snapshot
        while not snap.is_terminal:
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    raise ForwardTrainingTimeoutError(
                        f"Timed out after {max_wait}s waiting for future {self.future_id!r} "
                        f"(operation={self.operation}, status={snap.status})",
                        code="future_timeout",
                        future_id=self.future_id,
                    )
                req_wait = min(self._service._wait_seconds, remaining, 30.0)
            else:
                req_wait = min(self._service._wait_seconds, 30.0)

            started = time.monotonic()
            snap = self._service._get_future(self.future_id, wait_seconds=req_wait)
            self._snapshot = snap
            if snap.is_terminal:
                break
            elapsed = time.monotonic() - started
            if elapsed < self._service._poll_interval:
                sleep_for = self._service._poll_interval - elapsed
                if deadline is not None:
                    sleep_for = min(sleep_for, max(0.0, deadline - time.monotonic()))
                if sleep_for > 0.0:
                    time.sleep(sleep_for)

        try:
            _raise_for_terminal_future_error(snap, secrets=self._service._secrets)
            value = self._parser(snap)
        except BaseException as exc:
            self._resolved = True
            self._cached_error = exc
            raise
        self._resolved = True
        self._cached_value = value
        return value

    async def result_async(self, timeout: float | None = None) -> T:
        """Await this synchronous future from inside an asyncio event loop without blocking the loop."""
        return await asyncio.to_thread(self.result, timeout)

    def __await__(self) -> Generator[Any, None, T]:
        return self.result_async().__await__()

    def __repr__(self) -> str:
        return (
            f"APIFuture(future_id={self.future_id!r}, session_id={self.session_id!r}, "
            f"operation={self.operation!r}, seq_no={self.seq_no!r}, status={self._snapshot.status!r})"
        )


class SamplingClient:
    """Synchronous client for policy/reference sampling and prompt logprob computation."""

    def __init__(
        self,
        *,
        service: ServiceClient,
        session: TrainingSession,
        adapter_name: str | None = None,
        sampler_weights_uri: str | None = None,
        model_path: str | None = None,
        sampler_backend: SamplerBackendId | None = None,
        owns_session: bool = False,
    ) -> None:
        self._service = service
        self._session = session
        self.adapter_name = adapter_name
        self.sampler_weights_uri = sampler_weights_uri
        self.model_path = model_path
        self.sampler_backend: SamplerBackendId | None = sampler_backend
        self._owns_session = owns_session
        self._closed = False

    @property
    def session_id(self) -> str:
        return self._session.session_id

    @property
    def base_model(self) -> str:
        return self._session.base_model

    def sample(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        num_samples: int = 1,
        sampling_params: SamplingParams | Mapping[str, Any] | None = None,
        compute_logprobs: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[SampleResult]:
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=num_samples,
            sampling_params=sampling_params,
            compute_logprobs=compute_logprobs,
            sampler_backend=sampler_backend if sampler_backend is not None else self.sampler_backend,
            adapter_name=adapter_name if adapter_name is not None else self.adapter_name,
            model_path=model_path if model_path is not None else self.model_path,
            sampler_weights_uri=(sampler_weights_uri if sampler_weights_uri is not None else self.sampler_weights_uri),
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=SampleResult.from_future)

    def compute_logprobs(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[list[float]]:
        """Compute per-token prompt logprobs using ``sample(..., compute_logprobs=True)``."""
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=1,
            sampling_params=SamplingParams(max_tokens=1, temperature=0.0, top_p=1.0),
            compute_logprobs=True,
            sampler_backend=sampler_backend if sampler_backend is not None else self.sampler_backend,
            adapter_name=adapter_name if adapter_name is not None else self.adapter_name,
            model_path=model_path if model_path is not None else self.model_path,
            sampler_weights_uri=(sampler_weights_uri if sampler_weights_uri is not None else self.sampler_weights_uri),
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=_parse_prompt_logprobs)

    def close(self) -> None:
        if self._closed:
            return
        if self._owns_session:
            self._service._close_session_quiet(self.session_id)
        self._closed = True

    def __enter__(self) -> SamplingClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class TrainingClient:
    """Synchronous handle for a Forward Intelligence native training session."""

    def __init__(self, *, service: ServiceClient, session: TrainingSession) -> None:
        self._service = service
        self._session = session
        self._closed = False

    @property
    def session_id(self) -> str:
        return self._session.session_id

    @property
    def training_client_id(self) -> str:
        return self._session.training_client_id or self._session.session_id

    @property
    def base_model(self) -> str:
        return self._session.base_model

    @property
    def backend(self) -> str:
        return self._session.backend

    @property
    def sampler_backend(self) -> str:
        return self._session.sampler_backend

    @property
    def session(self) -> TrainingSession:
        return self._session

    def get_session(self) -> TrainingSession:
        """Refresh and return the latest durable ``TrainingSession`` metadata."""
        self._session = self._service.get_session(self.session_id)
        return self._session

    def list_checkpoints(self) -> list[CheckpointInfo]:
        """List durable state checkpoints and sampler weight snapshots for this session."""
        return self._service._list_checkpoints(self.session_id)

    def forward_backward(
        self,
        data: Sequence[Datum | Mapping[str, Any]] | None = None,
        loss_fn: LossFunction = "cross_entropy",
        *,
        batch_ref: BatchRef | Mapping[str, Any] | None = None,
        loss_fn_config: Mapping[str, float | int | bool | str] | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[ForwardBackwardResult]:
        payload = _build_forward_backward_payload(
            data=data,
            batch_ref=batch_ref,
            loss_fn=loss_fn,
            loss_fn_config=loss_fn_config,
            operation_id=operation_id,
        )
        snap = self._service._submit_step(
            self.session_id,
            "forward_backward",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=ForwardBackwardResult.from_future)

    def optim_step(
        self,
        adam_params: AdamParams | Mapping[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[OptimStepResult]:
        payload: dict[str, Any] = {}
        if adam_params is not None:
            params = adam_params if isinstance(adam_params, AdamParams) else AdamParams.model_validate(adam_params)
            payload["adam_params"] = params.model_dump(mode="json", exclude_none=True)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(
            self.session_id,
            "optim_step",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=OptimStepResult.from_future)

    def sample(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        num_samples: int = 1,
        sampling_params: SamplingParams | Mapping[str, Any] | None = None,
        compute_logprobs: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[SampleResult]:
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=num_samples,
            sampling_params=sampling_params,
            compute_logprobs=compute_logprobs,
            sampler_backend=sampler_backend,
            adapter_name=adapter_name,
            model_path=model_path,
            sampler_weights_uri=sampler_weights_uri,
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=SampleResult.from_future)

    def save_state(
        self,
        name: str | None = None,
        *,
        include_optimizer: bool = True,
        dataset_policy_hash: str | None = None,
        gc_ttl_seconds: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[SaveStateResult]:
        payload: dict[str, Any] = {"include_optimizer": bool(include_optimizer)}
        if name is not None:
            payload["name"] = name
        if dataset_policy_hash is not None:
            payload["dataset_policy_hash"] = dataset_policy_hash
        if gc_ttl_seconds is not None:
            payload["gc_ttl_seconds"] = int(gc_ttl_seconds)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(
            self.session_id,
            "save_state",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=SaveStateResult.from_future)

    def load_state(
        self,
        checkpoint_uri: str,
        *,
        restore_optimizer: bool = True,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[LoadStateResult]:
        payload: dict[str, Any] = {
            "checkpoint_uri": checkpoint_uri,
            "restore_optimizer": bool(restore_optimizer),
        }
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(
            self.session_id,
            "load_state",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=LoadStateResult.from_future)

    def save_weights_for_sampler(
        self,
        name: str | None = None,
        *,
        gc_ttl_seconds: int | None = None,
        promote: bool = False,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[SaveWeightsForSamplerResult]:
        payload: dict[str, Any] = {"promote": bool(promote)}
        if name is not None:
            payload["name"] = name
        if gc_ttl_seconds is not None:
            payload["gc_ttl_seconds"] = int(gc_ttl_seconds)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(
            self.session_id,
            "save_weights_for_sampler",
            payload,
            idempotency_key=idempotency_key,
        )
        return APIFuture(service=self._service, snapshot=snap, parser=SaveWeightsForSamplerResult.from_future)

    def save_weights_and_get_sampling_client(
        self,
        name: str | None = None,
        *,
        gc_ttl_seconds: int | None = None,
        promote: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        timeout: float | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> SamplingClient:
        """Export current LoRA weights for sampling and return a pinned ``SamplingClient``."""
        exported = self.save_weights_for_sampler(
            name=name,
            gc_ttl_seconds=gc_ttl_seconds,
            promote=promote,
            idempotency_key=idempotency_key,
            operation_id=operation_id,
        ).result(timeout=timeout)
        return SamplingClient(
            service=self._service,
            session=self._session,
            adapter_name=exported.adapter_name or None,
            sampler_weights_uri=exported.sampler_weights_uri or None,
            sampler_backend=sampler_backend,
            owns_session=False,
        )

    def park(
        self,
        reason: str = "caller_requested",
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[ParkResult]:
        payload: dict[str, Any] = {"reason": reason}
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(self.session_id, "park", payload, idempotency_key=idempotency_key)
        return APIFuture(service=self._service, snapshot=snap, parser=ParkResult.from_future)

    def resume(
        self,
        checkpoint_uri: str | None = None,
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> APIFuture[ResumeResult]:
        payload: dict[str, Any] = {}
        if checkpoint_uri is not None:
            payload["checkpoint_uri"] = checkpoint_uri
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = self._service._submit_step(self.session_id, "resume", payload, idempotency_key=idempotency_key)
        return APIFuture(service=self._service, snapshot=snap, parser=ResumeResult.from_future)

    def close(self) -> TrainingSession | None:
        if self._closed:
            return None
        closed = self._service._close_session_quiet(self.session_id)
        self._closed = True
        if closed is not None:
            self._session = closed
        return closed

    def __enter__(self) -> TrainingClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class ServiceClient:
    """Synchronous entry point for Forward Intelligence Training Primitives."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        *,
        org_id: str | None = None,
        timeout: float = 600.0,
        route_prefix: RoutePrefix = "/v1/training",
        transport: httpx.BaseTransport | None = None,
        client: httpx.Client | None = None,
        poll_interval: float = 0.05,
        wait_seconds: float = 15.0,
    ) -> None:
        self.base_url = _resolve_default_base_url(base_url)
        resolved_key = _resolve_default_api_key(api_key)
        self._secrets: tuple[str, ...] = (resolved_key,) if resolved_key else ()
        self._org_id = _resolve_default_org_id(org_id)
        self._route_prefix: RoutePrefix = route_prefix
        self._sessions_path, self._futures_path, self._capabilities_path = _collection_paths(route_prefix)
        self._poll_interval = max(0.005, float(poll_interval))
        self._wait_seconds = max(0.0, min(float(wait_seconds), 30.0))
        self._owns_http_client = client is None
        self._client = (
            client
            if client is not None
            else httpx.Client(
                base_url=self.base_url,
                headers=_build_headers(resolved_key, self._org_id),
                timeout=timeout,
                transport=transport,
                follow_redirects=False,
            )
        )

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        try:
            resp = self._client.request(method, path, json=json_body, params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise ForwardBackendUnavailableError(
                f"Transport error calling {method} {path}: {exc}",
                code="transport_error",
                secrets=self._secrets,
            ) from exc
        _raise_for_http_error(resp, secrets=self._secrets)
        try:
            parsed = resp.json()
        except ValueError as exc:
            raise ForwardTrainingError(
                f"Non-JSON response from {method} {path}",
                status_code=resp.status_code,
                code="invalid_response",
                secrets=self._secrets,
            ) from exc
        if not isinstance(parsed, dict):
            raise ForwardTrainingError(
                f"Unexpected non-object JSON response from {method} {path}",
                status_code=resp.status_code,
                code="invalid_response",
                secrets=self._secrets,
            )
        return parsed

    def get_server_capabilities(self) -> ServerCapabilities:
        """Query server backend capabilities, limits, and pricing metadata."""
        return ServerCapabilities.model_validate(self._request_json("GET", self._capabilities_path))

    def list_sessions(
        self,
        *,
        status: SessionStatus | None = None,
        limit: int = 50,
    ) -> list[TrainingSession]:
        params: dict[str, Any] = {"limit": int(limit)}
        if status is not None:
            params["status"] = status
        body = self._request_json("GET", self._sessions_path, params=params)
        return [TrainingSession.model_validate(item) for item in (body.get("sessions") or [])]

    def get_session(self, session_id: str) -> TrainingSession:
        return TrainingSession.model_validate(self._request_json("GET", f"{self._sessions_path}/{session_id}"))

    def create_training_client(
        self,
        base_model: str,
        *,
        base_model_revision: str | None = None,
        tuning_mode: TuningMode = "lora",
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        placement_policy: PlacementPolicy | None = None,
        verifier_boundary: VerifierBoundary = "caller_sdk",
        checkpoint_uri: str | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        idle_ttl_seconds: int = 300,
        max_budget_usd: float = 50.0,
        max_total_tokens: int | None = None,
        max_steps: int | None = None,
        gpu_type: str | None = None,
        gpu_count: int | None = None,
        operation_id: str | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> TrainingClient:
        payload = _build_create_session_payload(
            base_model=base_model,
            base_model_revision=base_model_revision,
            tuning_mode=tuning_mode,
            rank=rank,
            alpha=alpha,
            lora_config=lora_config,
            backend=backend,
            sampler_backend=sampler_backend,
            placement_policy=placement_policy,
            verifier_boundary=verifier_boundary,
            checkpoint_uri=checkpoint_uri,
            region=region,
            sovereign_only=sovereign_only,
            idle_ttl_seconds=idle_ttl_seconds,
            max_budget_usd=max_budget_usd,
            max_total_tokens=max_total_tokens,
            max_steps=max_steps,
            gpu_type=gpu_type,
            gpu_count=gpu_count,
            operation_id=operation_id,
            metadata=metadata,
        )
        session = TrainingSession.model_validate(self._request_json("POST", self._sessions_path, json_body=payload))
        return TrainingClient(service=self, session=session)

    def create_lora_training_client(
        self,
        base_model: str,
        *,
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        base_model_revision: str | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        placement_policy: PlacementPolicy | None = None,
        verifier_boundary: VerifierBoundary = "caller_sdk",
        checkpoint_uri: str | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        idle_ttl_seconds: int = 300,
        max_budget_usd: float = 50.0,
        max_total_tokens: int | None = None,
        max_steps: int | None = None,
        gpu_type: str | None = None,
        gpu_count: int | None = None,
        operation_id: str | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> TrainingClient:
        """Create a LoRA ``TrainingClient`` session on the requested backend."""
        effective_rank = 32 if (rank is None and lora_config is None) else rank
        return self.create_training_client(
            base_model=base_model,
            base_model_revision=base_model_revision,
            tuning_mode="lora",
            rank=effective_rank,
            alpha=alpha,
            lora_config=lora_config,
            backend=backend,
            sampler_backend=sampler_backend,
            placement_policy=placement_policy,
            verifier_boundary=verifier_boundary,
            checkpoint_uri=checkpoint_uri,
            region=region,
            sovereign_only=sovereign_only,
            idle_ttl_seconds=idle_ttl_seconds,
            max_budget_usd=max_budget_usd,
            max_total_tokens=max_total_tokens,
            max_steps=max_steps,
            gpu_type=gpu_type,
            gpu_count=gpu_count,
            operation_id=operation_id,
            metadata=metadata,
        )

    def create_training_client_from_state(
        self,
        checkpoint_uri: str,
        *,
        base_model: str,
        base_model_revision: str | None = None,
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        max_budget_usd: float = 50.0,
        metadata: Mapping[str, str] | None = None,
    ) -> TrainingClient:
        """Restore a ``TrainingClient`` from a previously saved checkpoint URI."""
        return self.create_lora_training_client(
            base_model=base_model,
            base_model_revision=base_model_revision,
            rank=rank,
            alpha=alpha,
            lora_config=lora_config,
            checkpoint_uri=checkpoint_uri,
            backend=backend,
            sampler_backend=sampler_backend,
            region=region,
            sovereign_only=sovereign_only,
            max_budget_usd=max_budget_usd,
            metadata=metadata,
        )

    def create_sampling_client(
        self,
        *,
        base_model: str | None = None,
        model_path: str | None = None,
        adapter_name: str | None = None,
        sampler_weights_uri: str | None = None,
        session_id: str | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        max_budget_usd: float = 50.0,
        metadata: Mapping[str, str] | None = None,
    ) -> SamplingClient:
        """Create a ``SamplingClient`` bound to an existing session or a fresh sampling session."""
        if session_id is not None:
            session = self.get_session(session_id)
            return SamplingClient(
                service=self,
                session=session,
                adapter_name=adapter_name,
                sampler_weights_uri=sampler_weights_uri,
                model_path=model_path,
                sampler_backend=sampler_backend,
                owns_session=False,
            )
        effective_model = (base_model or model_path or "").strip()
        if not effective_model:
            raise ValueError("Supply base_model, model_path, or session_id to create_sampling_client()")
        if not base_model and (effective_model.startswith(("gs://", "s3://", "file://", "t-"))):
            raise ValueError(
                "Supply base_model (or session_id) when passing a checkpoint URI or adapter name in model_path"
            )
        payload = _build_create_session_payload(
            base_model=effective_model,
            tuning_mode="lora",
            backend=backend,
            sampler_backend=sampler_backend,
            region=region,
            sovereign_only=sovereign_only,
            max_budget_usd=max_budget_usd,
            metadata=metadata,
        )
        session = TrainingSession.model_validate(self._request_json("POST", self._sessions_path, json_body=payload))
        return SamplingClient(
            service=self,
            session=session,
            adapter_name=adapter_name,
            sampler_weights_uri=sampler_weights_uri,
            model_path=model_path,
            sampler_backend=sampler_backend,
            owns_session=True,
        )

    def _submit_step(
        self,
        session_id: str,
        operation: str,
        payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> FutureSnapshot:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        raw = self._request_json(
            "POST",
            f"{self._sessions_path}/{session_id}/{operation}",
            json_body=payload,
            headers=headers,
        )
        return FutureSnapshot.model_validate(raw)

    def _get_future(self, future_id: str, *, wait_seconds: float = 0.0) -> FutureSnapshot:
        raw = self._request_json(
            "GET",
            f"{self._futures_path}/{future_id}",
            params={"wait_seconds": max(0.0, min(float(wait_seconds), 30.0))},
        )
        return FutureSnapshot.model_validate(raw)

    def _cancel_future(self, future_id: str) -> FutureSnapshot:
        raw = self._request_json("POST", f"{self._futures_path}/{future_id}/cancel")
        return FutureSnapshot.model_validate(raw)

    def _list_checkpoints(self, session_id: str) -> list[CheckpointInfo]:
        raw = self._request_json("GET", f"{self._sessions_path}/{session_id}/checkpoints")
        return [CheckpointInfo.model_validate(item) for item in (raw.get("checkpoints") or [])]

    def _close_session_quiet(self, session_id: str) -> TrainingSession | None:
        try:
            raw = self._request_json("DELETE", f"{self._sessions_path}/{session_id}")
            return TrainingSession.model_validate(raw)
        except ForwardSessionNotFoundError:
            return None

    def close(self) -> None:
        if self._owns_http_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def __repr__(self) -> str:
        safe_url = scrub_secret_text(self.base_url, secrets=self._secrets)
        return f"ServiceClient(base_url={safe_url!r}, route_prefix={self._route_prefix!r})"


# ---------------------------------------------------------------------------
# Asynchronous Futures & Clients
# ---------------------------------------------------------------------------


class AsyncAPIFuture(Generic[T]):  # noqa: UP046
    """Native asyncio future for a Forward Intelligence training primitive step."""

    def __init__(
        self,
        *,
        service: AsyncServiceClient,
        snapshot: FutureSnapshot,
        parser: Callable[[FutureSnapshot], T],
    ) -> None:
        self._service = service
        self._snapshot = snapshot
        self._parser = parser
        self._resolved: bool = False
        self._cached_value: T | None = None
        self._cached_error: BaseException | None = None

    @property
    def future_id(self) -> str:
        return self._snapshot.future_id

    @property
    def session_id(self) -> str:
        return self._snapshot.session_id

    @property
    def seq_no(self) -> int | None:
        return self._snapshot.seq_no

    @property
    def operation(self) -> str:
        return self._snapshot.operation

    @property
    def snapshot(self) -> FutureSnapshot:
        return self._snapshot

    async def status(self) -> FutureSnapshot:
        self._snapshot = await self._service._get_future(self.future_id, wait_seconds=0.0)
        return self._snapshot

    async def cancel(self) -> FutureSnapshot:
        self._snapshot = await self._service._cancel_future(self.future_id)
        return self._snapshot

    async def result(self, timeout: float | None = None) -> T:
        max_wait = _validate_timeout(timeout)
        if self._resolved:
            if self._cached_error is not None:
                raise self._cached_error
            assert self._cached_value is not None
            return self._cached_value

        deadline = (time.monotonic() + max_wait) if max_wait is not None else None
        snap = self._snapshot
        while not snap.is_terminal:
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    raise ForwardTrainingTimeoutError(
                        f"Timed out after {max_wait}s waiting for future {self.future_id!r} "
                        f"(operation={self.operation}, status={snap.status})",
                        code="future_timeout",
                        future_id=self.future_id,
                    )
                req_wait = min(self._service._wait_seconds, remaining, 30.0)
            else:
                req_wait = min(self._service._wait_seconds, 30.0)

            started = time.monotonic()
            snap = await self._service._get_future(self.future_id, wait_seconds=req_wait)
            self._snapshot = snap
            if snap.is_terminal:
                break
            elapsed = time.monotonic() - started
            if elapsed < self._service._poll_interval:
                sleep_for = self._service._poll_interval - elapsed
                if deadline is not None:
                    sleep_for = min(sleep_for, max(0.0, deadline - time.monotonic()))
                if sleep_for > 0.0:
                    await asyncio.sleep(sleep_for)

        try:
            _raise_for_terminal_future_error(snap, secrets=self._service._secrets)
            value = self._parser(snap)
        except BaseException as exc:
            self._resolved = True
            self._cached_error = exc
            raise
        self._resolved = True
        self._cached_value = value
        return value

    def __await__(self) -> Generator[Any, None, T]:
        return self.result().__await__()

    def __repr__(self) -> str:
        return (
            f"AsyncAPIFuture(future_id={self.future_id!r}, session_id={self.session_id!r}, "
            f"operation={self.operation!r}, seq_no={self.seq_no!r}, status={self._snapshot.status!r})"
        )


class AsyncSamplingClient:
    """Native asyncio client for policy/reference sampling and prompt logprobs."""

    def __init__(
        self,
        *,
        service: AsyncServiceClient,
        session: TrainingSession,
        adapter_name: str | None = None,
        sampler_weights_uri: str | None = None,
        model_path: str | None = None,
        sampler_backend: SamplerBackendId | None = None,
        owns_session: bool = False,
    ) -> None:
        self._service = service
        self._session = session
        self.adapter_name = adapter_name
        self.sampler_weights_uri = sampler_weights_uri
        self.model_path = model_path
        self.sampler_backend: SamplerBackendId | None = sampler_backend
        self._owns_session = owns_session
        self._closed = False

    @property
    def session_id(self) -> str:
        return self._session.session_id

    @property
    def base_model(self) -> str:
        return self._session.base_model

    async def sample(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        num_samples: int = 1,
        sampling_params: SamplingParams | Mapping[str, Any] | None = None,
        compute_logprobs: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[SampleResult]:
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=num_samples,
            sampling_params=sampling_params,
            compute_logprobs=compute_logprobs,
            sampler_backend=sampler_backend if sampler_backend is not None else self.sampler_backend,
            adapter_name=adapter_name if adapter_name is not None else self.adapter_name,
            model_path=model_path if model_path is not None else self.model_path,
            sampler_weights_uri=(sampler_weights_uri if sampler_weights_uri is not None else self.sampler_weights_uri),
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = await self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=SampleResult.from_future)

    async def compute_logprobs(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[list[float]]:
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=1,
            sampling_params=SamplingParams(max_tokens=1, temperature=0.0, top_p=1.0),
            compute_logprobs=True,
            sampler_backend=sampler_backend if sampler_backend is not None else self.sampler_backend,
            adapter_name=adapter_name if adapter_name is not None else self.adapter_name,
            model_path=model_path if model_path is not None else self.model_path,
            sampler_weights_uri=(sampler_weights_uri if sampler_weights_uri is not None else self.sampler_weights_uri),
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = await self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=_parse_prompt_logprobs)

    async def aclose(self) -> None:
        if self._closed:
            return
        if self._owns_session:
            await self._service._close_session_quiet(self.session_id)
        self._closed = True

    async def close(self) -> None:
        await self.aclose()

    async def __aenter__(self) -> AsyncSamplingClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()


class AsyncTrainingClient:
    """Native asyncio handle for a Forward Intelligence training primitive session."""

    def __init__(self, *, service: AsyncServiceClient, session: TrainingSession) -> None:
        self._service = service
        self._session = session
        self._closed = False

    @property
    def session_id(self) -> str:
        return self._session.session_id

    @property
    def training_client_id(self) -> str:
        return self._session.training_client_id or self._session.session_id

    @property
    def base_model(self) -> str:
        return self._session.base_model

    @property
    def backend(self) -> str:
        return self._session.backend

    @property
    def sampler_backend(self) -> str:
        return self._session.sampler_backend

    @property
    def session(self) -> TrainingSession:
        return self._session

    async def get_session(self) -> TrainingSession:
        self._session = await self._service.get_session(self.session_id)
        return self._session

    async def list_checkpoints(self) -> list[CheckpointInfo]:
        return await self._service._list_checkpoints(self.session_id)

    async def forward_backward(
        self,
        data: Sequence[Datum | Mapping[str, Any]] | None = None,
        loss_fn: LossFunction = "cross_entropy",
        *,
        batch_ref: BatchRef | Mapping[str, Any] | None = None,
        loss_fn_config: Mapping[str, float | int | bool | str] | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[ForwardBackwardResult]:
        payload = _build_forward_backward_payload(
            data=data,
            batch_ref=batch_ref,
            loss_fn=loss_fn,
            loss_fn_config=loss_fn_config,
            operation_id=operation_id,
        )
        snap = await self._service._submit_step(
            self.session_id,
            "forward_backward",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=ForwardBackwardResult.from_future)

    async def optim_step(
        self,
        adam_params: AdamParams | Mapping[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[OptimStepResult]:
        payload: dict[str, Any] = {}
        if adam_params is not None:
            params = adam_params if isinstance(adam_params, AdamParams) else AdamParams.model_validate(adam_params)
            payload["adam_params"] = params.model_dump(mode="json", exclude_none=True)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(
            self.session_id,
            "optim_step",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=OptimStepResult.from_future)

    async def sample(
        self,
        prompt: Sequence[int] | ModelInput,
        *,
        num_samples: int = 1,
        sampling_params: SamplingParams | Mapping[str, Any] | None = None,
        compute_logprobs: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        adapter_name: str | None = None,
        model_path: str | None = None,
        sampler_weights_uri: str | None = None,
        after_seq_no: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[SampleResult]:
        payload = _build_sample_payload(
            prompt=prompt,
            num_samples=num_samples,
            sampling_params=sampling_params,
            compute_logprobs=compute_logprobs,
            sampler_backend=sampler_backend,
            adapter_name=adapter_name,
            model_path=model_path,
            sampler_weights_uri=sampler_weights_uri,
            after_seq_no=after_seq_no,
            operation_id=operation_id,
        )
        snap = await self._service._submit_step(
            self.session_id,
            "sample",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=SampleResult.from_future)

    async def save_state(
        self,
        name: str | None = None,
        *,
        include_optimizer: bool = True,
        dataset_policy_hash: str | None = None,
        gc_ttl_seconds: int | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[SaveStateResult]:
        payload: dict[str, Any] = {"include_optimizer": bool(include_optimizer)}
        if name is not None:
            payload["name"] = name
        if dataset_policy_hash is not None:
            payload["dataset_policy_hash"] = dataset_policy_hash
        if gc_ttl_seconds is not None:
            payload["gc_ttl_seconds"] = int(gc_ttl_seconds)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(
            self.session_id,
            "save_state",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=SaveStateResult.from_future)

    async def load_state(
        self,
        checkpoint_uri: str,
        *,
        restore_optimizer: bool = True,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[LoadStateResult]:
        payload: dict[str, Any] = {
            "checkpoint_uri": checkpoint_uri,
            "restore_optimizer": bool(restore_optimizer),
        }
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(
            self.session_id,
            "load_state",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=LoadStateResult.from_future)

    async def save_weights_for_sampler(
        self,
        name: str | None = None,
        *,
        gc_ttl_seconds: int | None = None,
        promote: bool = False,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[SaveWeightsForSamplerResult]:
        payload: dict[str, Any] = {"promote": bool(promote)}
        if name is not None:
            payload["name"] = name
        if gc_ttl_seconds is not None:
            payload["gc_ttl_seconds"] = int(gc_ttl_seconds)
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(
            self.session_id,
            "save_weights_for_sampler",
            payload,
            idempotency_key=idempotency_key,
        )
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=SaveWeightsForSamplerResult.from_future)

    async def save_weights_and_get_sampling_client(
        self,
        name: str | None = None,
        *,
        gc_ttl_seconds: int | None = None,
        promote: bool = False,
        sampler_backend: SamplerBackendId | None = None,
        timeout: float | None = None,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncSamplingClient:
        fut = await self.save_weights_for_sampler(
            name=name,
            gc_ttl_seconds=gc_ttl_seconds,
            promote=promote,
            idempotency_key=idempotency_key,
            operation_id=operation_id,
        )
        exported = await fut.result(timeout=timeout)
        return AsyncSamplingClient(
            service=self._service,
            session=self._session,
            adapter_name=exported.adapter_name or None,
            sampler_weights_uri=exported.sampler_weights_uri or None,
            sampler_backend=sampler_backend,
            owns_session=False,
        )

    async def park(
        self,
        reason: str = "caller_requested",
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[ParkResult]:
        payload: dict[str, Any] = {"reason": reason}
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(self.session_id, "park", payload, idempotency_key=idempotency_key)
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=ParkResult.from_future)

    async def resume(
        self,
        checkpoint_uri: str | None = None,
        *,
        idempotency_key: str | None = None,
        operation_id: str | None = None,
    ) -> AsyncAPIFuture[ResumeResult]:
        payload: dict[str, Any] = {}
        if checkpoint_uri is not None:
            payload["checkpoint_uri"] = checkpoint_uri
        if operation_id is not None:
            payload["operation_id"] = operation_id
        snap = await self._service._submit_step(self.session_id, "resume", payload, idempotency_key=idempotency_key)
        return AsyncAPIFuture(service=self._service, snapshot=snap, parser=ResumeResult.from_future)

    async def aclose(self) -> TrainingSession | None:
        if self._closed:
            return None
        closed = await self._service._close_session_quiet(self.session_id)
        self._closed = True
        if closed is not None:
            self._session = closed
        return closed

    async def close(self) -> TrainingSession | None:
        return await self.aclose()

    async def __aenter__(self) -> AsyncTrainingClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()


class AsyncServiceClient:
    """Native asyncio entry point for Forward Intelligence Training Primitives."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        *,
        org_id: str | None = None,
        timeout: float = 600.0,
        route_prefix: RoutePrefix = "/v1/training",
        transport: httpx.AsyncBaseTransport | None = None,
        client: httpx.AsyncClient | None = None,
        poll_interval: float = 0.05,
        wait_seconds: float = 15.0,
    ) -> None:
        self.base_url = _resolve_default_base_url(base_url)
        resolved_key = _resolve_default_api_key(api_key)
        self._secrets: tuple[str, ...] = (resolved_key,) if resolved_key else ()
        self._org_id = _resolve_default_org_id(org_id)
        self._route_prefix: RoutePrefix = route_prefix
        self._sessions_path, self._futures_path, self._capabilities_path = _collection_paths(route_prefix)
        self._poll_interval = max(0.005, float(poll_interval))
        self._wait_seconds = max(0.0, min(float(wait_seconds), 30.0))
        self._owns_http_client = client is None
        self._client = (
            client
            if client is not None
            else httpx.AsyncClient(
                base_url=self.base_url,
                headers=_build_headers(resolved_key, self._org_id),
                timeout=timeout,
                transport=transport,
                follow_redirects=False,
            )
        )

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        try:
            resp = await self._client.request(method, path, json=json_body, params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise ForwardBackendUnavailableError(
                f"Transport error calling {method} {path}: {exc}",
                code="transport_error",
                secrets=self._secrets,
            ) from exc
        _raise_for_http_error(resp, secrets=self._secrets)
        try:
            parsed = resp.json()
        except ValueError as exc:
            raise ForwardTrainingError(
                f"Non-JSON response from {method} {path}",
                status_code=resp.status_code,
                code="invalid_response",
                secrets=self._secrets,
            ) from exc
        if not isinstance(parsed, dict):
            raise ForwardTrainingError(
                f"Unexpected non-object JSON response from {method} {path}",
                status_code=resp.status_code,
                code="invalid_response",
                secrets=self._secrets,
            )
        return parsed

    async def get_server_capabilities(self) -> ServerCapabilities:
        return ServerCapabilities.model_validate(await self._request_json("GET", self._capabilities_path))

    async def list_sessions(
        self,
        *,
        status: SessionStatus | None = None,
        limit: int = 50,
    ) -> list[TrainingSession]:
        params: dict[str, Any] = {"limit": int(limit)}
        if status is not None:
            params["status"] = status
        body = await self._request_json("GET", self._sessions_path, params=params)
        return [TrainingSession.model_validate(item) for item in (body.get("sessions") or [])]

    async def get_session(self, session_id: str) -> TrainingSession:
        return TrainingSession.model_validate(await self._request_json("GET", f"{self._sessions_path}/{session_id}"))

    async def create_training_client(
        self,
        base_model: str,
        *,
        base_model_revision: str | None = None,
        tuning_mode: TuningMode = "lora",
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        placement_policy: PlacementPolicy | None = None,
        verifier_boundary: VerifierBoundary = "caller_sdk",
        checkpoint_uri: str | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        idle_ttl_seconds: int = 300,
        max_budget_usd: float = 50.0,
        max_total_tokens: int | None = None,
        max_steps: int | None = None,
        gpu_type: str | None = None,
        gpu_count: int | None = None,
        operation_id: str | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> AsyncTrainingClient:
        payload = _build_create_session_payload(
            base_model=base_model,
            base_model_revision=base_model_revision,
            tuning_mode=tuning_mode,
            rank=rank,
            alpha=alpha,
            lora_config=lora_config,
            backend=backend,
            sampler_backend=sampler_backend,
            placement_policy=placement_policy,
            verifier_boundary=verifier_boundary,
            checkpoint_uri=checkpoint_uri,
            region=region,
            sovereign_only=sovereign_only,
            idle_ttl_seconds=idle_ttl_seconds,
            max_budget_usd=max_budget_usd,
            max_total_tokens=max_total_tokens,
            max_steps=max_steps,
            gpu_type=gpu_type,
            gpu_count=gpu_count,
            operation_id=operation_id,
            metadata=metadata,
        )
        session = TrainingSession.model_validate(
            await self._request_json("POST", self._sessions_path, json_body=payload)
        )
        return AsyncTrainingClient(service=self, session=session)

    async def create_lora_training_client(
        self,
        base_model: str,
        *,
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        base_model_revision: str | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        placement_policy: PlacementPolicy | None = None,
        verifier_boundary: VerifierBoundary = "caller_sdk",
        checkpoint_uri: str | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        idle_ttl_seconds: int = 300,
        max_budget_usd: float = 50.0,
        max_total_tokens: int | None = None,
        max_steps: int | None = None,
        gpu_type: str | None = None,
        gpu_count: int | None = None,
        operation_id: str | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> AsyncTrainingClient:
        effective_rank = 32 if (rank is None and lora_config is None) else rank
        return await self.create_training_client(
            base_model=base_model,
            base_model_revision=base_model_revision,
            tuning_mode="lora",
            rank=effective_rank,
            alpha=alpha,
            lora_config=lora_config,
            backend=backend,
            sampler_backend=sampler_backend,
            placement_policy=placement_policy,
            verifier_boundary=verifier_boundary,
            checkpoint_uri=checkpoint_uri,
            region=region,
            sovereign_only=sovereign_only,
            idle_ttl_seconds=idle_ttl_seconds,
            max_budget_usd=max_budget_usd,
            max_total_tokens=max_total_tokens,
            max_steps=max_steps,
            gpu_type=gpu_type,
            gpu_count=gpu_count,
            operation_id=operation_id,
            metadata=metadata,
        )

    async def create_training_client_from_state(
        self,
        checkpoint_uri: str,
        *,
        base_model: str,
        base_model_revision: str | None = None,
        rank: int | None = None,
        alpha: int | None = None,
        lora_config: LoRAConfig | Mapping[str, Any] | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        max_budget_usd: float = 50.0,
        metadata: Mapping[str, str] | None = None,
    ) -> AsyncTrainingClient:
        return await self.create_lora_training_client(
            base_model=base_model,
            base_model_revision=base_model_revision,
            rank=rank,
            alpha=alpha,
            lora_config=lora_config,
            checkpoint_uri=checkpoint_uri,
            backend=backend,
            sampler_backend=sampler_backend,
            region=region,
            sovereign_only=sovereign_only,
            max_budget_usd=max_budget_usd,
            metadata=metadata,
        )

    async def create_sampling_client(
        self,
        *,
        base_model: str | None = None,
        model_path: str | None = None,
        adapter_name: str | None = None,
        sampler_weights_uri: str | None = None,
        session_id: str | None = None,
        backend: PrimitiveBackendId | None = None,
        sampler_backend: SamplerBackendId | None = None,
        region: str = "us-central1",
        sovereign_only: bool = False,
        max_budget_usd: float = 50.0,
        metadata: Mapping[str, str] | None = None,
    ) -> AsyncSamplingClient:
        if session_id is not None:
            session = await self.get_session(session_id)
            return AsyncSamplingClient(
                service=self,
                session=session,
                adapter_name=adapter_name,
                sampler_weights_uri=sampler_weights_uri,
                model_path=model_path,
                sampler_backend=sampler_backend,
                owns_session=False,
            )
        effective_model = (base_model or model_path or "").strip()
        if not effective_model:
            raise ValueError("Supply base_model, model_path, or session_id to create_sampling_client()")
        if not base_model and (effective_model.startswith(("gs://", "s3://", "file://", "t-"))):
            raise ValueError(
                "Supply base_model (or session_id) when passing a checkpoint URI or adapter name in model_path"
            )
        payload = _build_create_session_payload(
            base_model=effective_model,
            tuning_mode="lora",
            backend=backend,
            sampler_backend=sampler_backend,
            region=region,
            sovereign_only=sovereign_only,
            max_budget_usd=max_budget_usd,
            metadata=metadata,
        )
        session = TrainingSession.model_validate(
            await self._request_json("POST", self._sessions_path, json_body=payload)
        )
        return AsyncSamplingClient(
            service=self,
            session=session,
            adapter_name=adapter_name,
            sampler_weights_uri=sampler_weights_uri,
            model_path=model_path,
            sampler_backend=sampler_backend,
            owns_session=True,
        )

    async def _submit_step(
        self,
        session_id: str,
        operation: str,
        payload: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> FutureSnapshot:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        raw = await self._request_json(
            "POST",
            f"{self._sessions_path}/{session_id}/{operation}",
            json_body=payload,
            headers=headers,
        )
        return FutureSnapshot.model_validate(raw)

    async def _get_future(self, future_id: str, *, wait_seconds: float = 0.0) -> FutureSnapshot:
        raw = await self._request_json(
            "GET",
            f"{self._futures_path}/{future_id}",
            params={"wait_seconds": max(0.0, min(float(wait_seconds), 30.0))},
        )
        return FutureSnapshot.model_validate(raw)

    async def _cancel_future(self, future_id: str) -> FutureSnapshot:
        raw = await self._request_json("POST", f"{self._futures_path}/{future_id}/cancel")
        return FutureSnapshot.model_validate(raw)

    async def _list_checkpoints(self, session_id: str) -> list[CheckpointInfo]:
        raw = await self._request_json("GET", f"{self._sessions_path}/{session_id}/checkpoints")
        return [CheckpointInfo.model_validate(item) for item in (raw.get("checkpoints") or [])]

    async def _close_session_quiet(self, session_id: str) -> TrainingSession | None:
        try:
            raw = await self._request_json("DELETE", f"{self._sessions_path}/{session_id}")
            return TrainingSession.model_validate(raw)
        except ForwardSessionNotFoundError:
            return None

    async def aclose(self) -> None:
        if self._owns_http_client:
            await self._client.aclose()

    async def close(self) -> None:
        await self.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    def __repr__(self) -> str:
        safe_url = scrub_secret_text(self.base_url, secrets=self._secrets)
        return f"AsyncServiceClient(base_url={safe_url!r}, route_prefix={self._route_prefix!r})"


__all__ = [
    "APIFuture",
    "AsyncAPIFuture",
    "AsyncSamplingClient",
    "AsyncServiceClient",
    "AsyncTrainingClient",
    "RoutePrefix",
    "SamplingClient",
    "ServiceClient",
    "TrainingClient",
]
