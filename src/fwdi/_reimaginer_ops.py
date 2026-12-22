"""Fail-closed validators & payload builders for FDE Hybrid Reimaginer Workbench routes (`FCLI-26` / `ENG-9765`)."""

from __future__ import annotations

import urllib.parse
from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

ReimaginerRadarStage = Literal["reimagine", "align", "deploy", "adopt", "realize"]
ReimaginerCallbackChannel = Literal["console", "slack", "linear"]

VALID_REIMAGINER_RADAR_STAGES: tuple[ReimaginerRadarStage, ...] = (
    "reimagine",
    "align",
    "deploy",
    "adopt",
    "realize",
)
VALID_REIMAGINER_CALLBACK_CHANNELS: tuple[ReimaginerCallbackChannel, ...] = (
    "console",
    "slack",
    "linear",
)

_MAX_ID_LEN = 128
_ALLOWED_SHADOW_SPEC_KEYS = frozenset(
    {
        "shadow_days_observed",
        "replayed_cases",
        "human_agreement_rate",
        "min_human_agreement_rate",
        "p95_latency_regression_pct",
        "ungrounded_schema_refs",
        "accepted_outcomes",
        "total_cost_usd",
        "disagreement_clusters",
    }
)
_ALLOWED_DUAL_SOD_KEYS = frozenset(
    {
        "stage_id",
        "business_owner_principal",
        "security_approver_principal",
        "callback_channel",
        "callback_message_ref",
        "notes",
    }
)
_ALLOWED_CLUSTER_KEYS = frozenset({"cluster_id", "title", "occurrences", "sample_diff", "proposed_skill_patch"})


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def validate_reimaginer_path_id(value: str, *, field_name: str) -> str:
    """Validate an engagement or disagreement-cluster ID fail-closed and return its URL-quoted segment."""
    code = f"INVALID_{field_name.upper()}"
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{code}: {field_name} must be a non-empty string.")
    if _has_control_chars(value):
        raise ValueError(f"{code}: {field_name} must not contain control characters.")
    cleaned = value.strip()
    if len(cleaned) > _MAX_ID_LEN:
        raise ValueError(f"{code}: {field_name} exceeds maximum length of {_MAX_ID_LEN} characters.")
    if cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"{code}: {field_name} must be a single safe path segment.")
    return urllib.parse.quote(cleaned, safe="")


def _parse_non_negative_int(value: Any, *, field_name: str, minimum: int = 0) -> int:
    code = f"INVALID_{field_name.upper()}"
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{code}: {field_name} must be an integer >= {minimum}.")
    return int(value)


def _parse_decimal(
    value: Decimal | int | float | str,
    *,
    field_name: str,
    minimum: Decimal,
    maximum: Decimal | None = None,
) -> str:
    code = f"INVALID_{field_name.upper()}"
    if isinstance(value, bool):
        raise ValueError(f"{code}: {field_name} must be a finite decimal number.")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{code}: {field_name} must be a valid decimal number.") from exc
    if not dec.is_finite():
        raise ValueError(f"{code}: {field_name} must be a finite decimal number.")
    if dec < minimum:
        raise ValueError(f"{code}: {field_name} must be >= {minimum}.")
    if maximum is not None and dec > maximum:
        raise ValueError(f"{code}: {field_name} must be <= {maximum}.")
    return format(dec, "f")


def build_dual_sod_sign_off_payload(
    *,
    stage_id: str,
    business_owner_principal: str,
    security_approver_principal: str,
    callback_channel: str = "console",
    callback_message_ref: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/fde/reimaginer/engagements/{id}:dual-sod-sign-off``."""
    if stage_id not in VALID_REIMAGINER_RADAR_STAGES:
        raise ValueError(
            f"INVALID_STAGE_ID: unsupported stage_id {stage_id!r}; "
            f"expected one of: {', '.join(VALID_REIMAGINER_RADAR_STAGES)}."
        )
    if (
        not isinstance(business_owner_principal, str)
        or len(business_owner_principal.strip()) < 2
        or len(business_owner_principal.strip()) > 160
        or _has_control_chars(business_owner_principal)
    ):
        raise ValueError("INVALID_BUSINESS_OWNER: business_owner_principal must be 2..160 characters.")
    if (
        not isinstance(security_approver_principal, str)
        or len(security_approver_principal.strip()) < 2
        or len(security_approver_principal.strip()) > 160
        or _has_control_chars(security_approver_principal)
    ):
        raise ValueError("INVALID_SECURITY_APPROVER: security_approver_principal must be 2..160 characters.")
    owner = business_owner_principal.strip()
    approver = security_approver_principal.strip()
    if owner.lower() == approver.lower():
        raise ValueError(
            "DUAL_SOD_DISTINCT_PRINCIPALS_REQUIRED: business_owner_principal and "
            "security_approver_principal must be distinct."
        )
    if callback_channel not in VALID_REIMAGINER_CALLBACK_CHANNELS:
        raise ValueError(
            f"INVALID_CALLBACK_CHANNEL: unsupported callback_channel {callback_channel!r}; "
            f"expected one of: {', '.join(VALID_REIMAGINER_CALLBACK_CHANNELS)}."
        )
    cleaned_ref: str | None = None
    if callback_message_ref is not None:
        if (
            not isinstance(callback_message_ref, str)
            or len(callback_message_ref.strip()) > 200
            or _has_control_chars(callback_message_ref)
        ):
            raise ValueError("INVALID_CALLBACK_REF: callback_message_ref must be <= 200 characters.")
        if callback_message_ref.strip():
            cleaned_ref = callback_message_ref.strip()
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError("INVALID_NOTES: notes must be a string <= 2000 characters.")
    return {
        "stage_id": stage_id,
        "business_owner_principal": owner,
        "security_approver_principal": approver,
        "callback_channel": callback_channel,
        "callback_message_ref": cleaned_ref,
        "notes": notes,
    }


def _validate_disagreement_cluster(item: Mapping[str, Any], *, index: int) -> dict[str, Any]:
    if not isinstance(item, Mapping):
        raise ValueError(f"INVALID_DISAGREEMENT_CLUSTER: item[{index}] must be a JSON object.")
    extra = sorted(set(item.keys()) - _ALLOWED_CLUSTER_KEYS)
    if extra:
        raise ValueError(f"INVALID_DISAGREEMENT_CLUSTER: item[{index}] contains unexpected keys: {', '.join(extra)}.")
    cid = item.get("cluster_id")
    if not isinstance(cid, str) or not (2 <= len(cid.strip()) <= 64) or _has_control_chars(cid):
        raise ValueError(f"INVALID_DISAGREEMENT_CLUSTER: item[{index}].cluster_id must be 2..64 characters.")
    validate_reimaginer_path_id(cid, field_name="cluster_id")
    title = item.get("title")
    if not isinstance(title, str) or not (3 <= len(title.strip()) <= 200) or _has_control_chars(title):
        raise ValueError(f"INVALID_DISAGREEMENT_CLUSTER: item[{index}].title must be 3..200 characters.")
    occurrences = _parse_non_negative_int(item.get("occurrences"), field_name="occurrences", minimum=1)
    sample_diff = item.get("sample_diff")
    if not isinstance(sample_diff, str) or len(sample_diff.strip()) < 3 or len(sample_diff) > 1000:
        raise ValueError(f"INVALID_DISAGREEMENT_CLUSTER: item[{index}].sample_diff must be 3..1000 characters.")
    patch = item.get("proposed_skill_patch")
    if not isinstance(patch, str) or len(patch.strip()) < 5 or len(patch) > 4000:
        raise ValueError(
            f"INVALID_DISAGREEMENT_CLUSTER: item[{index}].proposed_skill_patch must be 5..4000 characters."
        )
    return {
        "cluster_id": cid.strip(),
        "title": title.strip(),
        "occurrences": occurrences,
        "sample_diff": sample_diff,
        "proposed_skill_patch": patch,
    }


def build_shadow_calibration_payload(
    *,
    shadow_days_observed: int,
    replayed_cases: int,
    human_agreement_rate: Decimal | int | float | str,
    accepted_outcomes: int,
    total_cost_usd: Decimal | int | float | str,
    min_human_agreement_rate: Decimal | int | float | str = Decimal("0.92"),
    p95_latency_regression_pct: Decimal | int | float | str = Decimal("0.0"),
    ungrounded_schema_refs: int = 0,
    disagreement_clusters: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/fde/reimaginer/engagements/{id}/shadow-calibration``."""
    clusters: list[dict[str, Any]] = []
    if disagreement_clusters is not None:
        if not isinstance(disagreement_clusters, Sequence) or isinstance(disagreement_clusters, (str, bytes)):
            raise ValueError("INVALID_DISAGREEMENT_CLUSTERS: disagreement_clusters must be a list of objects.")
        clusters = [_validate_disagreement_cluster(item, index=i) for i, item in enumerate(disagreement_clusters)]
    return {
        "shadow_days_observed": _parse_non_negative_int(shadow_days_observed, field_name="shadow_days_observed"),
        "replayed_cases": _parse_non_negative_int(replayed_cases, field_name="replayed_cases"),
        "human_agreement_rate": _parse_decimal(
            human_agreement_rate,
            field_name="human_agreement_rate",
            minimum=Decimal("0"),
            maximum=Decimal("1"),
        ),
        "min_human_agreement_rate": _parse_decimal(
            min_human_agreement_rate,
            field_name="min_human_agreement_rate",
            minimum=Decimal("0.80"),
            maximum=Decimal("1.00"),
        ),
        "p95_latency_regression_pct": _parse_decimal(
            p95_latency_regression_pct,
            field_name="p95_latency_regression_pct",
            minimum=Decimal("0"),
        ),
        "ungrounded_schema_refs": _parse_non_negative_int(ungrounded_schema_refs, field_name="ungrounded_schema_refs"),
        "accepted_outcomes": _parse_non_negative_int(accepted_outcomes, field_name="accepted_outcomes"),
        "total_cost_usd": _parse_decimal(
            total_cost_usd,
            field_name="total_cost_usd",
            minimum=Decimal("0"),
        ),
        "disagreement_clusters": clusters,
    }
