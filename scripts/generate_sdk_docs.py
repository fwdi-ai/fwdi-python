#!/usr/bin/env python3
"""Auto-generate Mintlify MDX reference pages for the Forward Intelligence Python SDK (`fwdi`)."""

from __future__ import annotations

import argparse
import inspect
import json
import re
from pathlib import Path
from typing import Any

import fwdi
from fwdi.cli import __version__


def _escape_mdx(text: str) -> str:
    parts = re.split(r"(`[^`]*`)", text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            out.append(part.replace("<", "&lt;").replace(">", "&gt;").replace("{", "&#123;").replace("}", "&#125;"))
    return "".join(out)


def _first_paragraph(obj: Any) -> str:
    doc = inspect.getdoc(obj) or ""
    if not doc:
        return ""
    para = doc.split("\n\n", 1)[0]
    return re.sub(r"\s+", " ", para).strip()


def _format_signature(name: str, obj: Any) -> str:
    try:
        sig = re.sub(r" at 0x[0-9a-fA-F]+>", ">", str(inspect.signature(obj)))
    except (TypeError, ValueError):
        sig = "(...)"
    prefix = "async def " if inspect.iscoroutinefunction(obj) else "def "
    if inspect.isclass(obj):
        prefix = "class "
    return f"{prefix}{name}{sig}"


def _public_methods(cls: type[Any]) -> list[tuple[str, Any]]:
    methods: list[tuple[str, Any]] = []
    for name, member in inspect.getmembers(cls):
        if name.startswith("_") and name != "__init__":
            continue
        if callable(member):
            methods.append((name, member))
    # Keep __init__ first, then alphabetical
    methods.sort(key=lambda pair: (0 if pair[0] == "__init__" else 1, pair[0]))
    return methods


def _render_class_section(cls_name: str, cls: type[Any], *, heading_level: int = 2) -> list[str]:
    h = "#" * heading_level
    sub_h = "#" * (heading_level + 1)
    lines = [f"{h} `{cls_name}`", ""]
    doc = _first_paragraph(cls)
    if doc:
        lines.append(_escape_mdx(doc))
        lines.append("")
    methods = _public_methods(cls)
    for m_name, m_obj in methods:
        lines.append(f"{sub_h} `{cls_name}.{m_name}`")
        lines.append("")
        lines.append("```python")
        lines.append(_format_signature(m_name, m_obj))
        lines.append("```")
        m_doc = _first_paragraph(m_obj)
        if m_doc:
            lines.append("")
            lines.append(_escape_mdx(m_doc))
        lines.append("")
    return lines


def _render_function_table(names: list[str]) -> list[str]:
    lines = [
        "| Symbol | Signature | Summary |",
        "| :--- | :--- | :--- |",
    ]
    for name in names:
        obj = getattr(fwdi, name, None)
        if obj is None:
            continue
        sig = _format_signature(name, obj).replace("|", "\\|")
        doc = _escape_mdx(_first_paragraph(obj)).replace("|", "\\|") or "-"
        lines.append(f"| `{name}` | `{sig}` | {doc} |")
    return lines


def generate_sdk_docs(out_dir: Path, *, check: bool = False) -> dict[str, Any]:
    """Generate Mintlify MDX pages for the Python SDK into `out_dir`."""
    sync_methods = _public_methods(fwdi.ForwardClient)
    async_methods = _public_methods(fwdi.AsyncForwardClient)

    rendered: dict[str, str] = {}

    # 1. overview.mdx
    rendered["overview.mdx"] = "\n".join(
        [
            "---",
            'title: "Python SDK Overview"',
            f'description: "Typed sync and async Python SDK (fwdi v{__version__}) with LocalForwardServer."',
            "---",
            "",
            f"`fwdi` (`v{__version__}`) ships synchronous (`ForwardClient`) and asynchronous "
            "(`AsyncForwardClient`) clients with 100% method parity across Agent Factory, Model Factory, "
            "Inference, and Compute, plus the zero-dependency `$0`-burn `LocalForwardServer`.",
            "",
            "## Install",
            "",
            "```bash",
            "pip install fwdi",
            "# Or with uv:",
            "uv add fwdi",
            "```",
            "",
            "## Quickstart",
            "",
            "<CodeGroup>",
            "```python Sync (ForwardClient)",
            "import os",
            "from fwdi import ForwardClient",
            "",
            'with ForwardClient(api_key=os.environ["FWDI_API_KEY"]) as client:',
            "    models = client.list_models()",
            "    print(models)",
            "```",
            "",
            "```python Async (AsyncForwardClient)",
            "import asyncio, os",
            "from fwdi import AsyncForwardClient",
            "",
            "async def main() -> None:",
            '    async with AsyncForwardClient(api_key=os.environ["FWDI_API_KEY"]) as client:',
            "        models = await client.list_models()",
            "        print(models)",
            "",
            "asyncio.run(main())",
            "```",
            "",
            "```python Offline $0-Burn Testing (LocalForwardServer)",
            "from fwdi import ForwardClient, LocalForwardServer",
            "",
            "with LocalForwardServer() as srv:",
            "    with ForwardClient(",
            "        base_url=srv.base_url,",
            "        api_key=srv.org_a_owner_key,",
            "        grid_base_url=srv.base_url,",
            "        grid_token=srv.org_a_owner_key,",
            "        org_id=srv.org_a_id,",
            "    ) as client:",
            "        print(client.list_models())",
            "```",
            "</CodeGroup>",
            "",
            "## Reference Modules",
            "",
            "<CardGroup cols={2}>",
            '  <Card title="ForwardClient & AsyncForwardClient" icon="code" href="/sdk/python/client">',
            f"    {len(sync_methods)} sync and {len(async_methods)} async methods across inference, "
            "deployments, clusters, sandboxes, agents, and training.",
            "  </Card>",
            '  <Card title="Service Accounts, Auth & Errors" icon="shield-halved" href="/sdk/python/service-accounts">',
            "    Scoped service accounts, OIDC token exchange, ForwardApiError, pagination, and lifecycle waiters.",
            "  </Card>",
            '  <Card title="Training & Sampling Clients" icon="microchip" href="/sdk/python/training">',
            "    ServiceClient, TrainingClient, SamplingClient, and APIFuture (sync and async).",
            "  </Card>",
            '  <Card title="Local Emulator & Testing" icon="flask" href="/sdk/python/local-and-testing">',
            "    $0-burn LocalForwardServer and local dataset, verifier, guardrail, RoE, and sandbox helpers.",
            "  </Card>",
            '  <Card title="Clusters, Helm & SecOps" icon="server" href="/sdk/python/cluster-and-workspace">',
            "    Kubernetes OIDC exec credentials, Helm preflight, SecOpsClient, and docs-parity validators.",
            "  </Card>",
            "</CardGroup>",
            "",
        ]
    )

    # 2. client.mdx — ForwardClient + AsyncForwardClient
    client_lines = [
        "---",
        'title: "ForwardClient & AsyncForwardClient"',
        f'description: "Method reference for ForwardClient and AsyncForwardClient (fwdi v{__version__})."',
        "---",
        "",
        f"Auto-generated from `fwdi.client` (`v{__version__}`). `AsyncForwardClient` mirrors "
        "`ForwardClient` with `async def` equivalents for every I/O method.",
        "",
        "## Method Parity Summary",
        "",
        f"- `ForwardClient`: **{len(sync_methods)}** public methods",
        f"- `AsyncForwardClient`: **{len(async_methods)}** public methods",
        "",
        *_render_class_section("ForwardClient", fwdi.ForwardClient),
        *_render_class_section("AsyncForwardClient", fwdi.AsyncForwardClient),
        *_render_class_section("ComputePodsClient", fwdi.ComputePodsClient),
        *_render_class_section("AsyncComputePodsClient", fwdi.AsyncComputePodsClient),
    ]
    rendered["client.mdx"] = "\n".join(client_lines)

    # 3. service-accounts.mdx
    sa_lines = [
        "---",
        'title: "Service Accounts, Auth & Errors"',
        f'description: "Scoped machine identity, OIDC exchange, ForwardApiError, and retries (fwdi v{__version__})."',
        "---",
        "",
        f"Auto-generated from `fwdi.service_accounts` and `fwdi.contracts` (`v{__version__}`).",
        "",
        *_render_class_section("ServiceAccountsClient", fwdi.ServiceAccountsClient),
        *_render_class_section("AsyncServiceAccountsClient", fwdi.AsyncServiceAccountsClient),
        *_render_class_section("ServiceAccountTokenProvider", fwdi.ServiceAccountTokenProvider),
        *_render_class_section("AsyncServiceAccountTokenProvider", fwdi.AsyncServiceAccountTokenProvider),
        *_render_class_section("ForwardApiError", fwdi.ForwardApiError),
        "## Helpers & Contracts",
        "",
        *_render_function_table(
            [
                "default_auth_url",
                "parse_api_error",
                "request_with_contract_retry",
                "async_request_with_contract_retry",
                "paginate_cursor",
                "async_paginate_cursor",
                "wait_for_lifecycle",
                "async_wait_for_lifecycle",
                "format_output",
                "mask_secret",
            ]
        ),
        "",
    ]
    rendered["service-accounts.mdx"] = "\n".join(sa_lines)

    # 4. training.mdx
    train_lines = [
        "---",
        'title: "Training & Sampling Clients"',
        f'description: "Low-level Model Factory Training API clients and futures in fwdi v{__version__}."',
        "---",
        "",
        f"Auto-generated from `fwdi.training` (`v{__version__}`). "
        "Fine-tuning and the Training API are available by invitation.",
        "",
        *_render_class_section("ServiceClient", fwdi.ServiceClient),
        *_render_class_section("AsyncServiceClient", fwdi.AsyncServiceClient),
        *_render_class_section("TrainingClient", fwdi.TrainingClient),
        *_render_class_section("AsyncTrainingClient", fwdi.AsyncTrainingClient),
        *_render_class_section("SamplingClient", fwdi.SamplingClient),
        *_render_class_section("AsyncSamplingClient", fwdi.AsyncSamplingClient),
        *_render_class_section("APIFuture", fwdi.APIFuture),
        *_render_class_section("AsyncAPIFuture", fwdi.AsyncAPIFuture),
    ]
    rendered["training.mdx"] = "\n".join(train_lines)

    # 5. local-and-testing.mdx
    local_funcs = [
        "validate_local_dataset",
        "run_local_env_verify",
        "run_local_train_smoke",
        "run_local_eval",
        "run_local_flow",
        "evaluate_local_guardrails",
        "evaluate_local_roe",
        "run_local_reimaginer_shadow",
        "local_sandbox_create",
        "local_sandbox_exec",
        "local_sandbox_snapshot",
        "local_sandbox_list",
        "local_sandbox_delete",
        "list_local_run_receipts",
        "load_local_run_receipt",
        "build_remote_promotion_plan",
    ]
    local_lines = [
        "---",
        'title: "Local Emulator & Testing"',
        f'description: "Zero-dependency $0-burn LocalForwardServer and local validators (fwdi v{__version__})."',
        "---",
        "",
        f"Auto-generated from `fwdi.testing` and `fwdi.local_emulator` (`v{__version__}`). "
        "Use these APIs in pytest suites and offline CI pipelines before spending cloud compute.",
        "",
        *_render_class_section("LocalForwardServer", fwdi.LocalForwardServer),
        "## Local Workflow Functions",
        "",
        *_render_function_table(local_funcs),
        "",
    ]
    rendered["local-and-testing.mdx"] = "\n".join(local_lines)

    # 6. cluster-and-workspace.mdx
    ops_funcs = [
        "build_exec_kubeconfig",
        "resolve_exec_credential",
        "run_live_cluster_doctor_checks",
        "run_managed_helm_install",
        "adapt_rendered_helm_manifests",
        "analyze_rendered_helm_manifests",
        "analyze_rendered_helm_text",
        "explain_policy_error",
        "suggest_helm_values_diff",
        "build_addon_lifecycle_plan",
        "build_cluster_namespace_delegation",
        "list_cluster_namespace_delegations",
        "revoke_cluster_namespace_delegation",
        "rotate_workspace_key",
        "parse_usage_export",
        "compute_policy_diff",
        "compute_yield_policy_diff",
        "build_support_bundle",
        "prepare_support_request_payload",
        "sanitize_support_text",
        "verify_docs_parity",
        "evaluate_release_qualification",
        "render_scorecard_markdown",
        "compute_coverage_scorecard",
    ]
    cw_lines = [
        "---",
        'title: "Clusters, Helm, SecOps & Workspace"',
        f'description: "Day-2 cluster helpers, Helm preflight, SecOpsClient, and docs-parity (fwdi v{__version__})."',
        "---",
        "",
        "Auto-generated from `fwdi.cluster_ops`, `fwdi.helm_preflight`, `fwdi.workspace_ops`, "
        f"`fwdi.secops`, `fwdi.docs_parity`, and `fwdi.qualification` (`v{__version__}`).",
        "",
        *_render_class_section("SecOpsClient", fwdi.SecOpsClient),
        *_render_class_section("AsyncSecOpsClient", fwdi.AsyncSecOpsClient),
        "## Cluster, Helm, Workspace & Qualification Helpers",
        "",
        *_render_function_table(ops_funcs),
        "",
    ]
    rendered["cluster-and-workspace.mdx"] = "\n".join(cw_lines)

    nav = [
        "sdk/python/overview",
        "sdk/python/client",
        "sdk/python/service-accounts",
        "sdk/python/training",
        "sdk/python/local-and-testing",
        "sdk/python/cluster-and-workspace",
    ]
    rendered["_nav.json"] = json.dumps(nav, indent=2) + "\n"

    drift: list[str] = []
    if check:
        for filename, expected in sorted(rendered.items()):
            target = out_dir / filename
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                drift.append(filename)
        return {"ok": len(drift) == 0, "mode": "check", "files": len(rendered), "drift": drift}

    out_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in sorted(rendered.items()):
        (out_dir / filename).write_text(content, encoding="utf-8")

    return {"ok": True, "mode": "write", "files": len(rendered), "outDir": str(out_dir)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate Mintlify MDX reference pages for the Python SDK.")
    ap.add_argument("--out", type=Path, required=True, help="Output directory (e.g. ../fwdi-docs/sdk/python).")
    ap.add_argument("--check", action="store_true", help="Fail non-zero if generated files differ from --out.")
    args = ap.parse_args(argv)
    report = generate_sdk_docs(args.out, check=args.check)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
