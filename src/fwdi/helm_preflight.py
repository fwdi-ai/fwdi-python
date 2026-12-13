"""Standalone offline Helm preflight analyzer for `forward clusters helm preflight` (`DAC-15` / `FCLI-13`).

Evaluates rendered Kubernetes manifests (JSON or multi-document YAML from ``helm template``)
against Plane 2B semi-managed tenant boundaries without requiring cluster access or privileged
Helm plugins. Mirrors ``forlex.infra.kubernetes.helm_preflight``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

PreflightVerdict = Literal[
    "compatible",
    "scoped_profile_available",
    "managed_prerequisite_required",
    "unsupported",
]
NodeAccessLevel = Literal["managed_no_ssh", "unprivileged_ssh", "node_admin_root"]

PROTECTED_SYSTEM_NAMESPACES: frozenset[str] = frozenset(
    {
        "kube-system",
        "kube-public",
        "kube-node-lease",
        "kube-flannel",
        "forward-system",
        "forward-addon-jobset",
        "forward-addon-kueue",
        "forward-addon-eso",
        "ceph-csi-cephfs",
        "network-operator",
        "gpu-operator",
    }
)
FORBIDDEN_HARDENED_CAPABILITIES: frozenset[str] = frozenset(
    {"ALL", "SYS_ADMIN", "SYS_MODULE", "SYS_PTRACE", "BPF", "NET_ADMIN", "SYS_RAWIO", "DAC_OVERRIDE"}
)
_FORBIDDEN_CLUSTER_VERBS: frozenset[str] = frozenset({"escalate", "bind", "impersonate"})
_FORBIDDEN_CORE_CLUSTER_RESOURCES: frozenset[str] = frozenset(
    {"secrets", "nodes/status", "nodes/proxy", "serviceaccounts/token", "pods/binding", "bindings"}
)
_FORBIDDEN_ADMISSION_POLICY_RESOURCES: frozenset[str] = frozenset(
    {
        "validatingadmissionpolicies",
        "validatingadmissionpolicybindings",
        "mutatingadmissionpolicies",
        "mutatingadmissionpolicybindings",
    }
)
_SCOPED_PROFILE_HINTS: dict[str, str] = {
    "kuberay": (
        "Enable the `kuberay-crds` managed prerequisite and install KubeRay with "
        "`--set singleNamespaceInstall=true --set crds.install=false`."
    ),
    "argo": "Use namespace-scoped Argo CD (`--set createClusterRoles=false --set crds.install=false`).",
    "external-secrets": "Enable the platform-managed `external-secrets` add-on and use namespace-scoped SecretStores.",
    "tailscale": (
        "Unmodified Tailscale Operator writes ValidatingAdmissionPolicies (and requests impersonation in auth mode); "
        "use included FWDI Connect SSO (`forward clusters connect`) or the optional DAC-19 external HA connector."
    ),
}

MANAGED_ADDON_SUMMARY: tuple[dict[str, Any], ...] = (
    {
        "addonId": "kuberay-crds",
        "kind": "crd_prerequisite",
        "version": "1.3.0",
        "protectedNamespace": "forward-system",
        "allowedTenantCrds": ["rayclusters.ray.io", "rayjobs.ray.io", "rayservices.ray.io"],
    },
    {
        "addonId": "jobset",
        "kind": "managed_controller",
        "version": "0.8.1",
        "protectedNamespace": "forward-addon-jobset",
        "allowedTenantCrds": ["jobsets.jobset.x-k8s.io"],
    },
    {
        "addonId": "kueue",
        "kind": "managed_controller",
        "version": "0.11.4",
        "protectedNamespace": "forward-addon-kueue",
        "allowedTenantCrds": ["localqueues.kueue.x-k8s.io", "workloads.kueue.x-k8s.io"],
    },
    {
        "addonId": "external-secrets",
        "kind": "managed_controller",
        "version": "0.16.1",
        "protectedNamespace": "forward-addon-eso",
        "allowedTenantCrds": ["externalsecrets.external-secrets.io", "secretstores.external-secrets.io"],
    },
)


@dataclass(frozen=True)
class HelmPreflightFinding:
    """One deterministic policy conflict or prerequisite finding from rendered chart manifests."""

    category: PreflightVerdict
    policy: str
    kind: str
    name: str
    namespace: str
    detail: str
    remediation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "policy": self.policy,
            "kind": self.kind,
            "name": self.name,
            "namespace": self.namespace,
            "detail": self.detail,
            "remediation": self.remediation,
        }


@dataclass(frozen=True)
class HelmPreflightReport:
    """Structured compatibility report returned by ``forward clusters helm preflight``."""

    verdict: PreflightVerdict
    node_access_level: NodeAccessLevel
    object_count: int
    crd_count: int
    findings: tuple[HelmPreflightFinding, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "nodeAccessLevel": self.node_access_level,
            "objectCount": self.object_count,
            "crdCount": self.crd_count,
            "findingCount": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
        }


def _remediation_hint(name: str, default: str) -> str:
    lowered = name.lower()
    for token, hint in _SCOPED_PROFILE_HINTS.items():
        if token in lowered:
            return hint
    return default


def _iter_pod_specs(doc: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    kind = str(doc.get("kind") or "")
    spec = doc.get("spec")
    if not isinstance(spec, Mapping):
        return
    if kind == "Pod":
        yield spec
        return
    if kind == "CronJob":
        job_tmpl = spec.get("jobTemplate")
        if isinstance(job_tmpl, Mapping):
            job_spec = job_tmpl.get("spec")
            if isinstance(job_spec, Mapping):
                tmpl = job_spec.get("template")
                if isinstance(tmpl, Mapping) and isinstance(tmpl.get("spec"), Mapping):
                    yield tmpl["spec"]
        return
    tmpl = spec.get("template")
    if isinstance(tmpl, Mapping) and isinstance(tmpl.get("spec"), Mapping):
        yield tmpl["spec"]


def analyze_rendered_helm_manifests(
    manifests: Sequence[Mapping[str, Any]],
    *,
    node_access_level: NodeAccessLevel = "managed_no_ssh",
    protected_namespaces: Sequence[str] = tuple(sorted(PROTECTED_SYSTEM_NAMESPACES)),
) -> HelmPreflightReport:
    """Analyze parsed Kubernetes manifests against Plane 2B tenant boundaries (`DAC-15` / `FCLI-13`)."""
    protected_set = {ns.strip().lower() for ns in protected_namespaces if ns.strip()}
    findings: list[HelmPreflightFinding] = []
    crd_count = 0
    valid_objects = 0

    for raw in manifests:
        if not isinstance(raw, Mapping) or not raw.get("kind"):
            continue
        valid_objects += 1
        kind = str(raw.get("kind") or "")
        raw_meta = raw.get("metadata")
        meta: Mapping[str, Any] = raw_meta if isinstance(raw_meta, Mapping) else {}
        name = str(meta.get("name") or "<unnamed>")
        namespace = str(meta.get("namespace") or "")
        ns_lower = namespace.strip().lower()

        if kind == "CustomResourceDefinition":
            crd_count += 1
            continue

        if ns_lower and (ns_lower in protected_set or ns_lower.startswith("kube-")):
            findings.append(
                HelmPreflightFinding(
                    category="unsupported",
                    policy="forward-private-node-system-namespace-guard",
                    kind=kind,
                    name=name,
                    namespace=namespace,
                    detail=f"Targets protected system/platform namespace {namespace!r}.",
                    remediation="Install the chart into a tenant-owned non-system namespace.",
                )
            )

        if kind == "ClusterRole":
            if raw.get("aggregationRule"):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-clusterrole-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail="ClusterRole sets aggregationRule, which tenant RBAC cannot manage.",
                        remediation="Disable aggregated ClusterRoles or request a platform-managed add-on.",
                    )
                )
            raw_rules = raw.get("rules")
            rules: Sequence[Any] = (
                raw_rules if isinstance(raw_rules, Sequence) and not isinstance(raw_rules, str) else ()
            )
            for rule in rules:
                if not isinstance(rule, Mapping):
                    continue
                api_groups = [str(g) for g in (rule.get("apiGroups") or ())]
                resources = [str(r) for r in (rule.get("resources") or ())]
                verbs = [str(v) for v in (rule.get("verbs") or ())]

                if any("*" in x for x in (*api_groups, *resources, *verbs)):
                    findings.append(
                        HelmPreflightFinding(
                            category="scoped_profile_available"
                            if any(t in name.lower() for t in ("argo", "keda", "minio"))
                            else "unsupported",
                            policy="forward-private-node-clusterrole-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail="ClusterRole requests wildcard apiGroups, resources, or verbs.",
                            remediation=_remediation_hint(
                                name,
                                "Use a namespace-scoped chart profile or narrow explicit ClusterRole rules.",
                            ),
                        )
                    )
                bad_verbs = sorted(set(verbs) & _FORBIDDEN_CLUSTER_VERBS)
                if bad_verbs:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-clusterrole-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=f"ClusterRole requests privileged verb(s): {', '.join(bad_verbs)}.",
                            remediation=_remediation_hint(
                                name,
                                "Disable impersonation/escalation mode; use native OIDC or a managed FWDI add-on.",
                            ),
                        )
                    )
                if "admissionregistration.k8s.io" in api_groups:
                    bad_adm = sorted(set(resources) & _FORBIDDEN_ADMISSION_POLICY_RESOURCES)
                    if bad_adm:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-private-node-clusterrole-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    f"ClusterRole requests admission-policy write resource(s): {', '.join(bad_adm)}."
                                ),
                                remediation=_remediation_hint(
                                    name,
                                    "ValidatingAdmissionPolicy resources are platform-owned; use a managed add-on.",
                                ),
                            )
                        )
                if "certificates.k8s.io" in api_groups:
                    findings.append(
                        HelmPreflightFinding(
                            category="managed_prerequisite_required",
                            policy="forward-private-node-clusterrole-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail="ClusterRole accesses certificates.k8s.io (CSR/signer authority).",
                            remediation=(
                                "Enable the FWDI-managed certificate prerequisite instead of self-installing "
                                "CSR signers."
                            ),
                        )
                    )
                if "" in api_groups:
                    bad_core = sorted(set(resources) & _FORBIDDEN_CORE_CLUSTER_RESOURCES)
                    if bad_core:
                        is_secrets_only = set(bad_core) <= {"secrets", "serviceaccounts/token"}
                        findings.append(
                            HelmPreflightFinding(
                                category="scoped_profile_available" if is_secrets_only else "unsupported",
                                policy="forward-private-node-clusterrole-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    "ClusterRole requests restricted core cluster-wide resource(s): "
                                    f"{', '.join(bad_core)}."
                                ),
                                remediation=_remediation_hint(
                                    name,
                                    "Switch chart to single-namespace RBAC or bind forward-non-system-secrets-opt-in.",
                                ),
                            )
                        )

        if node_access_level != "node_admin_root":
            for pod_spec in _iter_pod_specs(raw):
                if pod_spec.get("hostPID") or pod_spec.get("hostIPC") or pod_spec.get("hostNetwork"):
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-hardened-non-root-pod-security",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail=(
                                "Pod spec enables hostPID, hostIPC, or hostNetwork on hardened non-root Private Nodes."
                            ),
                            remediation="Disable host namespaces in chart values or request a managed platform add-on.",
                        )
                    )
                raw_volumes = pod_spec.get("volumes")
                volumes: Sequence[Any] = (
                    raw_volumes if isinstance(raw_volumes, Sequence) and not isinstance(raw_volumes, str) else ()
                )
                if any(isinstance(v, Mapping) and v.get("hostPath") is not None for v in volumes):
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-hardened-non-root-pod-security",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail="Pod spec mounts a hostPath volume, which is forbidden on Level 0/1 Private Nodes.",
                            remediation="Use CSI PVCs (`ai-*` / Ceph-CSI / emptyDir) instead of hostPath mounts.",
                        )
                    )
                raw_pod_sc = pod_spec.get("securityContext")
                pod_sc: Mapping[str, Any] = raw_pod_sc if isinstance(raw_pod_sc, Mapping) else {}
                containers: list[Mapping[str, Any]] = []
                for field in ("containers", "initContainers", "ephemeralContainers"):
                    items = pod_spec.get(field)
                    if isinstance(items, Sequence) and not isinstance(items, str):
                        containers.extend(c for c in items if isinstance(c, Mapping))
                for ct in containers:
                    raw_ct_sc = ct.get("securityContext")
                    ct_sc: Mapping[str, Any] = raw_ct_sc if isinstance(raw_ct_sc, Mapping) else {}
                    ct_name = str(ct.get("name") or "<container>")
                    if ct_sc.get("privileged") is True:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-hardened-non-root-pod-security",
                                kind=kind,
                                name=f"{name}/{ct_name}",
                                namespace=namespace,
                                detail="Container sets privileged=true, forbidden on Level 0/1 Private Nodes.",
                                remediation="Disable privileged mode or enable a qualified managed add-on.",
                            )
                        )
                    raw_caps = ct_sc.get("capabilities")
                    caps: Mapping[str, Any] = raw_caps if isinstance(raw_caps, Mapping) else {}
                    raw_add = caps.get("add")
                    added_caps = (
                        [str(c) for c in raw_add]
                        if isinstance(raw_add, Sequence) and not isinstance(raw_add, str)
                        else []
                    )
                    bad_caps = sorted(set(added_caps) & FORBIDDEN_HARDENED_CAPABILITIES)
                    if bad_caps:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-hardened-non-root-pod-security",
                                kind=kind,
                                name=f"{name}/{ct_name}",
                                namespace=namespace,
                                detail=f"Container adds forbidden Linux capabilities: {', '.join(bad_caps)}.",
                                remediation="Drop ALL capabilities and omit SYS_ADMIN/BPF/SYS_PTRACE/SYS_MODULE/ALL.",
                            )
                        )
                    run_as_non_root = ct_sc.get("runAsNonRoot", pod_sc.get("runAsNonRoot"))
                    allow_priv_esc = ct_sc.get("allowPrivilegeEscalation")
                    ct_run_as_user = ct_sc.get("runAsUser")
                    pod_run_as_user = pod_sc.get("runAsUser")
                    if ct_run_as_user == 0 or pod_run_as_user == 0:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-hardened-non-root-pod-security",
                                kind=kind,
                                name=f"{name}/{ct_name}",
                                namespace=namespace,
                                detail=(
                                    "Pod or container sets runAsUser=0 (root UID), forbidden by Level 0/1 "
                                    "hardened non-root admission."
                                ),
                                remediation="Set a non-zero runAsUser (e.g. 1000) at both pod and container levels.",
                            )
                        )
                    if run_as_non_root is not True or allow_priv_esc is not False:
                        findings.append(
                            HelmPreflightFinding(
                                category="scoped_profile_available",
                                policy="forward-hardened-non-root-pod-security",
                                kind=kind,
                                name=f"{name}/{ct_name}",
                                namespace=namespace,
                                detail=(
                                    "Container omits runAsNonRoot=true or allowPrivilegeEscalation=false "
                                    "required by Level 0/1 hardened non-root admission."
                                ),
                                remediation=(
                                    "Set securityContext.runAsNonRoot=true, non-zero runAsUser, and "
                                    "allowPrivilegeEscalation=false in chart values."
                                ),
                            )
                        )

    if not findings:
        verdict: PreflightVerdict = "compatible"
    else:
        order: dict[PreflightVerdict, int] = {
            "compatible": 0,
            "scoped_profile_available": 1,
            "managed_prerequisite_required": 2,
            "unsupported": 3,
        }
        verdict = max((f.category for f in findings), key=lambda c: order[c])

    return HelmPreflightReport(
        verdict=verdict,
        node_access_level=node_access_level,
        object_count=valid_objects,
        crd_count=crd_count,
        findings=tuple(findings),
    )


def analyze_rendered_helm_text(
    rendered_text: str,
    *,
    node_access_level: NodeAccessLevel = "managed_no_ssh",
) -> HelmPreflightReport:
    """Parse rendered JSON or multi-document YAML text and run offline Plane 2B preflight analysis."""
    stripped = rendered_text.strip()
    if not stripped:
        return HelmPreflightReport(
            verdict="compatible",
            node_access_level=node_access_level,
            object_count=0,
            crd_count=0,
            findings=(),
        )
    if stripped.startswith(("{", "[")):
        loaded = json.loads(stripped)
        if isinstance(loaded, list):
            docs = [d for d in loaded if isinstance(d, Mapping)]
        elif isinstance(loaded, Mapping):
            docs = [loaded]
        else:
            docs = []
        return analyze_rendered_helm_manifests(docs, node_access_level=node_access_level)

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required to parse YAML manifests; install PyYAML (`pip install pyyaml`) "
            "or pass JSON-rendered manifests."
        ) from exc

    parsed_docs: list[Mapping[str, Any]] = []
    for doc in yaml.safe_load_all(rendered_text):
        if isinstance(doc, Mapping):
            parsed_docs.append(doc)
    return analyze_rendered_helm_manifests(parsed_docs, node_access_level=node_access_level)


__all__ = [
    "MANAGED_ADDON_SUMMARY",
    "PROTECTED_SYSTEM_NAMESPACES",
    "HelmPreflightFinding",
    "HelmPreflightReport",
    "NodeAccessLevel",
    "PreflightVerdict",
    "analyze_rendered_helm_manifests",
    "analyze_rendered_helm_text",
]
