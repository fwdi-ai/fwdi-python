"""Standalone offline Helm preflight analyzer for `forward clusters helm preflight` (`DAC-15` / `FCLI-13`).

Evaluates rendered Kubernetes manifests (JSON or multi-document YAML from ``helm template``)
against Plane 2B semi-managed tenant boundaries without requiring cluster access or privileged
Helm plugins. Mirrors ``fwdi_infra.kubernetes.helm_preflight``.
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
        "vcluster-platform",
        "forward-system",
        "forward-addon-jobset",
        "forward-addon-kueue",
        "forward-addon-eso",
        "ceph-csi-cephfs",
        "network-operator",
        "gpu-operator",
        "external-secrets",
    }
)
FORBIDDEN_HARDENED_CAPABILITIES: frozenset[str] = frozenset(
    {"ALL", "SYS_ADMIN", "SYS_MODULE", "SYS_PTRACE", "BPF", "NET_ADMIN", "SYS_RAWIO", "DAC_OVERRIDE"}
)
_APPROVED_SHAPE_NODE_LABEL = "node-restriction.kubernetes.io/approved-shape"
_UNATTESTED_NODE_TAINT_KEY = "forward.ai/unattested"
_QUARANTINED_NODE_TAINT_KEY = "forward.ai/quarantined"
_HEALTH_GATE_NODE_TAINT_KEY = "forward.ai/health-gate"
_RESERVED_HOST_ONLY_SERVICE_ACCOUNTS: frozenset[str] = frozenset(
    {
        "forward-node-attestor",
        "bootstrap-signer",
        "token-cleaner",
        "legacy-service-account-token-cleaner",
    }
)
_PROTECTED_RBAC_PREFIXES: tuple[str, ...] = (
    "forward-",
    "system:",
    "kubeadm:",
    "loft-",
    "vcluster-",
)
_PROTECTED_PRIORITYCLASS_PREFIXES: tuple[str, ...] = (
    "system-",
    "forward-",
    "kubeadm:",
    "loft-",
    "vcluster-",
)
_BUILTIN_PROTECTED_CLUSTER_ROLES: frozenset[str] = frozenset(
    {
        "cluster-admin",
        "admin",
        "edit",
        "view",
        "forward-tenant-operator",
        "forward-tenant-crd-operator",
        "forward-tenant-namespace-secrets",
        "forward-node-attestor",
    }
)
_ALLOWED_OPT_IN_BIND_ROLES: frozenset[str] = frozenset(
    {"forward-custom-scheduler", "forward-non-system-secrets-opt-in"}
)
_EXCLUDED_TENANT_CRDS: tuple[tuple[str, str], ...] = (
    ("external-secrets.io", "clusterexternalsecrets"),
    ("external-secrets.io", "clusterpushsecrets"),
    ("external-secrets.io", "clustersecretstores"),
    ("generators.external-secrets.io", "clusterfakes"),
    ("generators.external-secrets.io", "clustergenerators"),
    ("mellanox.com", "nicclusterpolicies"),
    ("mellanox.com", "nicnodepolicies"),
    ("tailscale.com", "proxygrouppolicies"),
)
_FORBIDDEN_PV_HOSTPATH_PREFIXES: tuple[str, ...] = (
    "/etc/kubernetes",
    "/var/lib/kubelet",
    "/var/run",
    "/run",
    "/root",
    "/etc/ssh",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
)
_WEBHOOK_RESERVED_CORE_API_GROUPS: frozenset[str] = frozenset(
    {
        "",
        "admissionregistration.k8s.io",
        "apiextensions.k8s.io",
        "apiregistration.k8s.io",
        "apps",
        "authentication.k8s.io",
        "authorization.k8s.io",
        "autoscaling",
        "batch",
        "certificates.k8s.io",
        "coordination.k8s.io",
        "discovery.k8s.io",
        "events.k8s.io",
        "flowcontrol.apiserver.k8s.io",
        "forlex.ai",
        "forward.ai",
        "fwdi.ai",
        "metrics.k8s.io",
        "networking.k8s.io",
        "node.k8s.io",
        "policy",
        "rbac.authorization.k8s.io",
        "scheduling.k8s.io",
        "storage.k8s.io",
    }
)
_WEBHOOK_CONTROL_PLANE_API_GROUPS: frozenset[str] = frozenset(
    {
        "admissionregistration.k8s.io",
        "apiextensions.k8s.io",
        "apiregistration.k8s.io",
        "authentication.k8s.io",
        "authorization.k8s.io",
        "certificates.k8s.io",
        "coordination.k8s.io",
        "flowcontrol.apiserver.k8s.io",
        "forlex.ai",
        "forward.ai",
        "fwdi.ai",
        "rbac.authorization.k8s.io",
        "scheduling.k8s.io",
        "storage.k8s.io",
    }
)
_WEBHOOK_FORBIDDEN_WORKLOAD_RESOURCES: tuple[str, ...] = (
    "bindings",
    "configmaps",
    "gatewayclasses",
    "ingressclasses",
    "leases",
    "namespaces",
    "nodes",
    "nodes/proxy",
    "nodes/status",
    "persistentvolumes",
    "pods/binding",
    "priorityclasses",
    "runtimeclasses",
    "secrets",
    "serviceaccounts",
    "serviceaccounts/token",
    "storageclasses",
    "tokenreviews",
    "volumeattachments",
)
_ADMISSION_POLICY_KINDS: frozenset[str] = frozenset(
    {
        "ValidatingAdmissionPolicy",
        "ValidatingAdmissionPolicyBinding",
        "MutatingAdmissionPolicy",
        "MutatingAdmissionPolicyBinding",
    }
)
_CSI_SECRET_REF_FIELDS: tuple[str, ...] = (
    "controllerPublishSecretRef",
    "nodeStageSecretRef",
    "nodePublishSecretRef",
    "controllerExpandSecretRef",
    "nodeExpandSecretRef",
)
_KUBE_PREFIX_MATCH_CONDITION = "!request.?namespace.orValue('').startsWith('kube-')"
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
        "version": "1.7.2",
        "chartRef": "oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/kuberay-crds",
        "chartSha256": "sha256:618e78154cb2d40734ccf269cb2355c29f7ae65f461cc2686db3991b92e89a96",
        "imageDigest": "sha256:0d884c043c3d44e661d0934d3b629ac4ff9eb300fcaf0d712090a47d59cb0f79",
        "verifiedEnvironments": ["test", "prod"],
        "protectedNamespace": "forward-system",
        "allowedTenantCrds": ["rayclusters.ray.io", "rayjobs.ray.io", "rayservices.ray.io"],
    },
    {
        "addonId": "jobset",
        "kind": "managed_controller",
        "version": "0.13.0",
        "chartRef": "oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/jobset",
        "chartSha256": "sha256:c1becaaaf500eb80bb5cc4d3838cd8f9a7320b775ac9dccc5a87acfd2d8c567e",
        "imageDigest": "sha256:c9bc37f8e09515078e0ed270a3fffb9a1ae434d7fd325092769072732b2116bd",
        "verifiedEnvironments": ["test", "prod"],
        "protectedNamespace": "forward-addon-jobset",
        "allowedTenantCrds": ["jobsets.jobset.x-k8s.io"],
    },
    {
        "addonId": "kueue",
        "kind": "managed_controller",
        "version": "0.20.5",
        "chartRef": "oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/kueue",
        "chartSha256": "sha256:7089ba847e397b7552c58b7cdf1311bbabdb7ac687134fecafe52d8e1fdc1d02",
        "imageDigest": "sha256:c91c4d4ffb3e38a686dbb2a4af936edcc6e613acf4b7074d84e0b990930203ea",
        "verifiedEnvironments": ["test", "prod"],
        "protectedNamespace": "forward-addon-kueue",
        "allowedTenantCrds": ["localqueues.kueue.x-k8s.io", "workloads.kueue.x-k8s.io"],
    },
    {
        "addonId": "external-secrets",
        "kind": "managed_controller",
        "version": "0.16.1",
        "chartRef": "oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/external-secrets",
        "chartSha256": "sha256:b89f4180bcb39118b6e61fc63466fe97966e1471f1a255d8cb25d096ca4d22f3",
        "imageDigest": "sha256:31e3431814feec71860d30520ec437006a60e0f30f5a67ef2a06fa94823692b5",
        "verifiedEnvironments": ["test", "prod"],
        "protectedNamespace": "external-secrets",
        "allowedTenantCrds": ["externalsecrets.external-secrets.io", "secretstores.external-secrets.io"],
    },
    {
        "addonId": "tailscale-operator",
        "kind": "managed_controller",
        "version": "1.106.5",
        "chartRef": "oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/tailscale-operator",
        "chartSha256": "sha256:851ac68a94ed8376b129cf61825aabbc1d0cc6c35f11db0c72602610fcb539a1",
        "imageDigest": "sha256:bddda358922c3788b1da3d772249320fdb87e75b6955a1311ef2973e32565fce",
        "verifiedEnvironments": ["test", "prod"],
        "protectedNamespace": "tailscale",
        "allowedTenantCrds": [
            "connectors.tailscale.com",
            "proxygroups.tailscale.com",
            "tailnets.tailscale.com",
        ],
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


def _is_protected_namespace(ns: str, protected_set: set[str]) -> bool:
    cleaned = ns.strip().lower()
    return bool(cleaned) and (cleaned in protected_set or cleaned.startswith("kube-"))


def _is_disallowed_pv_host_path(path: str) -> bool:
    if (
        not path.startswith("/")
        or path == "/"
        or path.endswith("/")
        or path.endswith("/.")
        or "//" in path
        or "/./" in path
        or ".." in path
    ):
        return True
    return any(
        path == prefix or path.startswith(f"{prefix}/") or prefix.startswith(f"{path}/")
        for prefix in _FORBIDDEN_PV_HOSTPATH_PREFIXES
    )


def _has_approved_shape_selector(pod_spec: Mapping[str, Any]) -> bool:
    raw_ns = pod_spec.get("nodeSelector")
    if isinstance(raw_ns, Mapping) and _APPROVED_SHAPE_NODE_LABEL in raw_ns:
        return True
    raw_aff = pod_spec.get("affinity")
    if not isinstance(raw_aff, Mapping):
        return False
    raw_na = raw_aff.get("nodeAffinity")
    if not isinstance(raw_na, Mapping):
        return False
    raw_req = raw_na.get("requiredDuringSchedulingIgnoredDuringExecution")
    if not isinstance(raw_req, Mapping):
        return False
    raw_terms = raw_req.get("nodeSelectorTerms")
    if not isinstance(raw_terms, Sequence) or isinstance(raw_terms, str) or not raw_terms:
        return False
    for term in raw_terms:
        if not isinstance(term, Mapping):
            return False
        raw_exprs = term.get("matchExpressions")
        if not isinstance(raw_exprs, Sequence) or isinstance(raw_exprs, str):
            return False
        if not any(
            isinstance(e, Mapping)
            and str(e.get("key") or "") == _APPROVED_SHAPE_NODE_LABEL
            and (
                str(e.get("operator") or "") == "Exists"
                or (
                    str(e.get("operator") or "") == "In"
                    and isinstance(e.get("values"), Sequence)
                    and not isinstance(e.get("values"), str)
                    and len(e.get("values") or ()) > 0
                )
            )
            for e in raw_exprs
        ):
            return False
    return True


def _webhook_is_allowed(webhook: Mapping[str, Any], protected_set: set[str]) -> tuple[bool, str]:
    raw_client = webhook.get("clientConfig")
    if isinstance(raw_client, Mapping):
        raw_svc = raw_client.get("service")
        if isinstance(raw_svc, Mapping):
            svc_ns = str(raw_svc.get("namespace") or "")
            if _is_protected_namespace(svc_ns, protected_set):
                return (
                    False,
                    f"Webhook clientConfig.service.namespace {svc_ns!r} targets a protected system namespace.",
                )

    raw_rules = webhook.get("rules")
    rules: list[Mapping[str, Any]] = (
        [r for r in raw_rules if isinstance(r, Mapping)]
        if isinstance(raw_rules, Sequence) and not isinstance(raw_rules, str)
        else []
    )
    if not rules:
        return False, "Webhook declares no rules."

    for rule in rules:
        api_groups = [str(g) for g in (rule.get("apiGroups") or ())]
        resources = [str(r) for r in (rule.get("resources") or ())]
        if any("*" in g for g in api_groups) or any("*" in r for r in resources):
            return False, "Webhook rule uses wildcard apiGroups or resources."

    reserved_core = set(_WEBHOOK_RESERVED_CORE_API_GROUPS)
    control_plane = set(_WEBHOOK_CONTROL_PLANE_API_GROUPS)
    if "network-operator" in protected_set:
        reserved_core.add("mellanox.com")
        control_plane.add("mellanox.com")
    if "external-secrets" in protected_set:
        reserved_core.update({"external-secrets.io", "generators.external-secrets.io"})
        control_plane.update({"external-secrets.io", "generators.external-secrets.io"})
    if "forward-addon-kueue" in protected_set:
        reserved_core.add("kueue.x-k8s.io")
        control_plane.add("kueue.x-k8s.io")

    def _is_pure_crd_rule(rule: Mapping[str, Any]) -> bool:
        api_groups = [str(g) for g in (rule.get("apiGroups") or ())]
        resources = [str(r) for r in (rule.get("resources") or ())]
        if not api_groups or not resources:
            return False
        return all(
            g != ""
            and "*" not in g
            and g not in reserved_core
            and (not g.endswith(".k8s.io") or g.endswith(".x-k8s.io"))
            and not g.endswith(".kubernetes.io")
            and not g.endswith(".fwdi.ai")
            and not g.endswith(".forward.ai")
            and not g.endswith(".forlex.ai")
            for g in api_groups
        ) and all("*" not in r for r in resources)

    if all(_is_pure_crd_rule(r) for r in rules):
        return True, ""

    raw_ns_sel = webhook.get("namespaceSelector")
    ns_sel: Mapping[str, Any] = raw_ns_sel if isinstance(raw_ns_sel, Mapping) else {}
    raw_match_labels = ns_sel.get("matchLabels")
    match_labels: Mapping[str, Any] = raw_match_labels if isinstance(raw_match_labels, Mapping) else {}
    raw_match_exprs = ns_sel.get("matchExpressions")
    match_exprs: list[Mapping[str, Any]] = (
        [e for e in raw_match_exprs if isinstance(e, Mapping)]
        if isinstance(raw_match_exprs, Sequence) and not isinstance(raw_match_exprs, str)
        else []
    )
    if "kubernetes.io/metadata.name" in match_labels and _is_protected_namespace(
        str(match_labels["kubernetes.io/metadata.name"] or ""), protected_set
    ):
        return False, "Webhook namespaceSelector.matchLabels targets a protected system namespace."
    for expr in match_exprs:
        if expr.get("key") == "kubernetes.io/metadata.name" and expr.get("operator") == "In":
            vals = [str(v) for v in (expr.get("values") or ())]
            if not vals or any(_is_protected_namespace(v, protected_set) for v in vals):
                return False, "Webhook namespaceSelector.matchExpressions In targets a protected system namespace."

    has_kube_mc = False
    raw_mcs = webhook.get("matchConditions")
    if isinstance(raw_mcs, Sequence) and not isinstance(raw_mcs, str):
        has_kube_mc = any(
            isinstance(mc, Mapping) and str(mc.get("expression") or "") == _KUBE_PREFIX_MATCH_CONDITION
            for mc in raw_mcs
        )
    has_non_system_selector = (
        "kubernetes.io/metadata.name" in match_labels
        and not _is_protected_namespace(str(match_labels["kubernetes.io/metadata.name"] or ""), protected_set)
    ) or any(
        expr.get("key") == "kubernetes.io/metadata.name"
        and (
            (
                expr.get("operator") == "In"
                and bool(expr.get("values"))
                and all(not _is_protected_namespace(str(v), protected_set) for v in (expr.get("values") or ()))
            )
            or (
                expr.get("operator") == "NotIn"
                and protected_set.issubset({str(v).strip().lower() for v in (expr.get("values") or ())})
                and has_kube_mc
            )
        )
        for expr in match_exprs
    )
    if not has_non_system_selector:
        return (
            False,
            "Workload webhook lacks a non-system namespaceSelector excluding protected and kube-* namespaces.",
        )

    failure_policy = str(webhook.get("failurePolicy") or "Fail")
    for rule in rules:
        if failure_policy != "Ignore" and str(rule.get("scope") or "") != "Namespaced":
            return False, "Fail-closed workload webhook rule must set scope='Namespaced' or use failurePolicy='Ignore'."
        api_groups = [str(g) for g in (rule.get("apiGroups") or ())]
        resources = [str(r) for r in (rule.get("resources") or ())]
        if (
            any(
                g in control_plane or g.endswith(".fwdi.ai") or g.endswith(".forward.ai") or g.endswith(".forlex.ai")
                for g in api_groups
            )
            or not resources
        ):
            return False, f"Workload webhook intercepts restricted control-plane apiGroups {api_groups}."
        for res in resources:
            if res.startswith("nodes") or any(
                res == forb or res.startswith(f"{forb}/") for forb in _WEBHOOK_FORBIDDEN_WORKLOAD_RESOURCES
            ):
                return False, f"Workload webhook intercepts restricted resource {res!r}."

    return True, ""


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


def _flatten_manifests(manifests: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Unwrap Kubernetes `kind: List` / `*List` wrappers into individual objects before policy checks."""
    out: list[Mapping[str, Any]] = []
    for raw in manifests:
        if not isinstance(raw, Mapping) or not raw.get("kind"):
            continue
        kind = str(raw.get("kind") or "")
        items = raw.get("items")
        if (kind == "List" or kind.endswith("List")) and isinstance(items, Sequence) and not isinstance(items, str):
            nested = [item for item in items if isinstance(item, Mapping)]
            out.extend(_flatten_manifests(nested))
            continue
        out.append(raw)
    return out


def analyze_rendered_helm_manifests(
    manifests: Sequence[Mapping[str, Any]],
    *,
    node_access_level: NodeAccessLevel = "managed_no_ssh",
    protected_namespaces: Sequence[str] = tuple(sorted(PROTECTED_SYSTEM_NAMESPACES)),
    require_explicit_approved_shape_selector: bool = False,
) -> HelmPreflightReport:
    """Analyze parsed Kubernetes manifests against Plane 2B tenant boundaries (`DAC-15` / `FCLI-13`)."""
    protected_set = {ns.strip().lower() for ns in protected_namespaces if ns.strip()}
    findings: list[HelmPreflightFinding] = []
    crd_count = 0
    valid_objects = 0

    for raw in _flatten_manifests(manifests):
        if not isinstance(raw, Mapping) or not raw.get("kind"):
            continue
        valid_objects += 1
        kind = str(raw.get("kind") or "")
        raw_meta = raw.get("metadata")
        meta: Mapping[str, Any] = raw_meta if isinstance(raw_meta, Mapping) else {}
        name = str(meta.get("name") or "<unnamed>")
        namespace = str(meta.get("namespace") or "")
        ns_lower = namespace.strip().lower()
        name_lower = name.strip().lower()

        if kind == "CustomResourceDefinition":
            crd_count += 1
            if (
                not name_lower
                or name_lower.endswith((".fwdi.ai", ".forward.ai", ".forlex.ai", ".kubernetes.io"))
                or (name_lower.endswith(".k8s.io") and not name_lower.endswith(".x-k8s.io"))
                or name_lower.endswith((".apps", ".autoscaling", ".batch", ".policy"))
            ):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-addon-crd-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=(
                            f"CustomResourceDefinition {name!r} targets a reserved platform or Kubernetes API group."
                        ),
                        remediation="Remove reserved platform/Kubernetes CRD definitions from the tenant chart.",
                    )
                )
            elif "network-operator" in protected_set and (
                name_lower == "mellanox.com" or name_lower.endswith(".mellanox.com")
            ):
                findings.append(
                    HelmPreflightFinding(
                        category="managed_prerequisite_required",
                        policy="forward-private-node-addon-crd-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"CustomResourceDefinition {name!r} is owned by platform-managed network-operator.",
                        remediation=(
                            "Use the FWDI-managed NVIDIA Network Operator add-on instead of reinstalling its CRDs."
                        ),
                    )
                )
            elif "external-secrets" in protected_set and (
                name_lower == "external-secrets.io" or name_lower.endswith(".external-secrets.io")
            ):
                findings.append(
                    HelmPreflightFinding(
                        category="managed_prerequisite_required",
                        policy="forward-private-node-addon-crd-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"CustomResourceDefinition {name!r} is owned by platform-managed external-secrets.",
                        remediation="Use the FWDI-managed External Secrets add-on with tenant-scoped SecretStores.",
                    )
                )
            continue

        api_version = str(raw.get("apiVersion") or "")
        api_group = api_version.split("/", 1)[0].strip().lower() if "/" in api_version else ""
        if (
            "network-operator" in protected_set
            and api_group == "mellanox.com"
            and kind
            in {
                "NicClusterPolicy",
                "NICClusterPolicy",
                "NicNodePolicy",
                "NICNodePolicy",
            }
        ):
            findings.append(
                HelmPreflightFinding(
                    category="managed_prerequisite_required",
                    policy="forward-private-node-addon-crd-guard",
                    kind=kind,
                    name=name,
                    namespace="",
                    detail=(
                        f"Cluster-scoped {api_group}/{kind} {name!r} is protected when "
                        "network-operator is platform-managed."
                    ),
                    remediation=(
                        "Request GPU/RDMA network-operator policy updates through the FWDI managed add-on catalog."
                    ),
                )
            )
        if "external-secrets" in protected_set and (
            (api_group == "external-secrets.io" and kind in {"ClusterExternalSecret", "ClusterSecretStore"})
            or (api_group == "generators.external-secrets.io" and kind in {"ClusterFake", "ClusterGenerator"})
        ):
            findings.append(
                HelmPreflightFinding(
                    category="scoped_profile_available",
                    policy="forward-private-node-addon-crd-guard",
                    kind=kind,
                    name=name,
                    namespace="",
                    detail=(
                        f"Cluster-scoped {api_group}/{kind} {name!r} is blocked when "
                        "external-secrets is platform-managed."
                    ),
                    remediation=(
                        "Switch to namespace-scoped SecretStore / ExternalSecret objects inside tenant namespaces."
                    ),
                )
            )

        if kind in _ADMISSION_POLICY_KINDS:
            findings.append(
                HelmPreflightFinding(
                    category="unsupported",
                    policy="forward-private-node-policy-guard",
                    kind=kind,
                    name=name,
                    namespace="",
                    detail=f"Chart defines {kind} {name!r}; admission policies and bindings are platform-owned.",
                    remediation=_remediation_hint(
                        name,
                        (
                            "Disable ValidatingAdmissionPolicy/MutatingAdmissionPolicy creation "
                            "or use a managed FWDI add-on."
                        ),
                    ),
                )
            )

        if kind == "Namespace" and _is_protected_namespace(name_lower, protected_set):
            findings.append(
                HelmPreflightFinding(
                    category="unsupported",
                    policy="forward-private-node-system-namespace-guard",
                    kind=kind,
                    name=name,
                    namespace=name,
                    detail=f"Manages protected system/platform Namespace {name!r}.",
                    remediation="Remove protected system Namespace definitions from the chart.",
                )
            )

        if ns_lower and _is_protected_namespace(ns_lower, protected_set):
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

        if kind == "StorageClass":
            raw_params = raw.get("parameters")
            if isinstance(raw_params, Mapping):
                for param_key, param_val in raw_params.items():
                    key_str = str(param_key)
                    if "namespace" not in key_str.lower():
                        continue
                    val_str = str(param_val or "")
                    if _is_protected_namespace(val_str, protected_set):
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-private-node-storageclass-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    f"StorageClass parameter {key_str!r}={val_str!r} targets protected system "
                                    "namespace for CSI secrets."
                                ),
                                remediation="Store CSI secret references in a tenant-owned non-system namespace.",
                            )
                        )

        if kind == "PersistentVolume":
            raw_pv_spec = raw.get("spec")
            pv_spec: Mapping[str, Any] = raw_pv_spec if isinstance(raw_pv_spec, Mapping) else {}
            raw_claim_ref = pv_spec.get("claimRef")
            if isinstance(raw_claim_ref, Mapping):
                claim_ns = str(raw_claim_ref.get("namespace") or "")
                if _is_protected_namespace(claim_ns, protected_set):
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-pv-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=(
                                f"PersistentVolume spec.claimRef.namespace {claim_ns!r} targets a protected namespace."
                            ),
                            remediation="Bind PersistentVolumes only to tenant-owned non-system namespaces.",
                        )
                    )
            raw_csi = pv_spec.get("csi")
            if isinstance(raw_csi, Mapping):
                for secret_field in _CSI_SECRET_REF_FIELDS:
                    raw_ref = raw_csi.get(secret_field)
                    if isinstance(raw_ref, Mapping):
                        ref_ns = str(raw_ref.get("namespace") or "")
                        if _is_protected_namespace(ref_ns, protected_set):
                            findings.append(
                                HelmPreflightFinding(
                                    category="unsupported",
                                    policy="forward-private-node-pv-guard",
                                    kind=kind,
                                    name=name,
                                    namespace="",
                                    detail=(
                                        f"PersistentVolume spec.csi.{secret_field}.namespace {ref_ns!r} targets "
                                        "a protected system namespace."
                                    ),
                                    remediation="Place CSI secret references in a tenant-owned non-system namespace.",
                                )
                            )
            for path_field in ("hostPath", "local"):
                raw_path_obj = pv_spec.get(path_field)
                if isinstance(raw_path_obj, Mapping):
                    pv_path = str(raw_path_obj.get("path") or "")
                    if _is_disallowed_pv_host_path(pv_path):
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-private-node-pv-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    f"PersistentVolume spec.{path_field}.path {pv_path!r} is non-canonical or "
                                    "overlaps a protected host path."
                                ),
                                remediation=(
                                    "Use a canonical tenant data path (e.g. /raid, /mnt/*, /data-local) or CSI PVCs."
                                ),
                            )
                        )

        if kind == "PriorityClass":
            if name.startswith(_PROTECTED_PRIORITYCLASS_PREFIXES):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-priorityclass-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"PriorityClass name {name!r} uses a protected system/platform prefix.",
                        remediation="Rename the PriorityClass to a tenant-owned name (e.g. train-high, eval).",
                    )
                )
            raw_prio = raw.get("value")
            if isinstance(raw_prio, int) and not isinstance(raw_prio, bool) and raw_prio >= 1_000_000_000:
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-priorityclass-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"PriorityClass value {raw_prio} is >= 1000000000 (reserved system-critical range).",
                        remediation="Set PriorityClass.value strictly below 1000000000.",
                    )
                )

        if kind in {"ValidatingWebhookConfiguration", "MutatingWebhookConfiguration"}:
            wh_policy = (
                "forward-private-node-validatingwebhook-guard"
                if kind == "ValidatingWebhookConfiguration"
                else "forward-private-node-mutatingwebhook-guard"
            )
            if name.startswith(_PROTECTED_RBAC_PREFIXES):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy=wh_policy,
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"{kind} name {name!r} uses a protected platform/system prefix.",
                        remediation="Rename the webhook configuration to a tenant-owned prefix.",
                    )
                )
            raw_webhooks = raw.get("webhooks")
            webhooks: list[Mapping[str, Any]] = (
                [w for w in raw_webhooks if isinstance(w, Mapping)]
                if isinstance(raw_webhooks, Sequence) and not isinstance(raw_webhooks, str)
                else []
            )
            for wh in webhooks:
                wh_name = str(wh.get("name") or "<webhook>")
                allowed, reason = _webhook_is_allowed(wh, protected_set)
                if not allowed:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy=wh_policy,
                            kind=kind,
                            name=f"{name}/{wh_name}",
                            namespace="",
                            detail=reason,
                            remediation=(
                                "Scope webhooks to custom non-system CRD API groups or add a non-system "
                                "namespaceSelector with failurePolicy=Ignore / Namespaced scope."
                            ),
                        )
                    )

        if kind == "ClusterRoleBinding":
            if name in _BUILTIN_PROTECTED_CLUSTER_ROLES or name.startswith(_PROTECTED_RBAC_PREFIXES):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-clusterrolebinding-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"ClusterRoleBinding name {name!r} uses a protected platform/system name or prefix.",
                        remediation="Rename the ClusterRoleBinding to a tenant-owned name without protected prefixes.",
                    )
                )
            raw_role_ref = raw.get("roleRef")
            role_ref: Mapping[str, Any] = raw_role_ref if isinstance(raw_role_ref, Mapping) else {}
            ref_name = str(role_ref.get("name") or "").strip()
            if (
                ref_name
                and ref_name not in _ALLOWED_OPT_IN_BIND_ROLES
                and (ref_name in _BUILTIN_PROTECTED_CLUSTER_ROLES or ref_name.startswith(_PROTECTED_RBAC_PREFIXES))
            ):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-clusterrolebinding-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"ClusterRoleBinding binds protected built-in/platform ClusterRole {ref_name!r}.",
                        remediation=(
                            "Bind a chart-scoped ClusterRole or tenant Role instead of built-in/platform roles "
                            "(e.g. cluster-admin or system:*)."
                        ),
                    )
                )
            raw_subjects = raw.get("subjects")
            subjects: Sequence[Any] = (
                raw_subjects if isinstance(raw_subjects, Sequence) and not isinstance(raw_subjects, str) else ()
            )
            for subj in subjects:
                if not isinstance(subj, Mapping):
                    continue
                subj_kind = str(subj.get("kind") or "")
                subj_name = str(subj.get("name") or "").strip()
                subj_ns = str(subj.get("namespace") or "").strip().lower()
                if subj_name.lower().startswith(("system:", "kubeadm:")):
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-clusterrolebinding-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=f"ClusterRoleBinding references protected system/kubeadm principal {subj_name!r}.",
                            remediation="Bind only tenant-owned ServiceAccounts or WorkOS OIDC groups.",
                        )
                    )
                if subj_kind == "ServiceAccount" and (not subj_ns or _is_protected_namespace(subj_ns, protected_set)):
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-clusterrolebinding-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=(
                                f"ClusterRoleBinding binds ServiceAccount {subj_name!r} in missing or protected "
                                f"namespace {subj_ns!r}."
                            ),
                            remediation="Bind ServiceAccounts strictly inside tenant-owned non-system namespaces.",
                        )
                    )

        if kind == "ClusterRole":
            if name in _BUILTIN_PROTECTED_CLUSTER_ROLES or name.startswith(_PROTECTED_RBAC_PREFIXES):
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-clusterrole-guard",
                        kind=kind,
                        name=name,
                        namespace="",
                        detail=f"ClusterRole name {name!r} uses a protected built-in/platform name or prefix.",
                        remediation="Rename the ClusterRole to a tenant-owned name without protected prefixes.",
                    )
                )
            raw_labels = meta.get("labels")
            if isinstance(raw_labels, Mapping):
                agg_labels = sorted(
                    str(k) for k in raw_labels if str(k).startswith("rbac.authorization.k8s.io/aggregate-to-")
                )
                if agg_labels:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-clusterrole-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=f"ClusterRole sets forbidden aggregation label(s): {', '.join(agg_labels)}.",
                            remediation=(
                                "Remove rbac.authorization.k8s.io/aggregate-to-* labels; tenant charts cannot "
                                "aggregate into platform ClusterRoles."
                            ),
                        )
                    )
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
                if "authentication.k8s.io" in api_groups:
                    bad_auth_res = sorted(set(resources) - {"tokenreviews"})
                    bad_auth_verbs = sorted(set(verbs) - {"create"})
                    if bad_auth_res or bad_auth_verbs:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-private-node-clusterrole-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    "ClusterRole grants disallowed authentication.k8s.io access "
                                    f"(resources={resources}, verbs={verbs}); only create on tokenreviews is allowed."
                                ),
                                remediation=(
                                    "Restrict authentication.k8s.io rules to verbs=['create'] "
                                    "on resources=['tokenreviews']."
                                ),
                            )
                        )
                if "authorization.k8s.io" in api_groups:
                    allowed_authz_resources = {
                        "subjectaccessreviews",
                        "selfsubjectaccessreviews",
                        "selfsubjectrulesreviews",
                        "localsubjectaccessreviews",
                    }
                    bad_authz_res = sorted(set(resources) - allowed_authz_resources)
                    bad_authz_verbs = sorted(set(verbs) - {"create"})
                    if bad_authz_res or bad_authz_verbs:
                        findings.append(
                            HelmPreflightFinding(
                                category="unsupported",
                                policy="forward-private-node-clusterrole-guard",
                                kind=kind,
                                name=name,
                                namespace="",
                                detail=(
                                    "ClusterRole grants disallowed authorization.k8s.io access "
                                    f"(resources={resources}, verbs={verbs}); "
                                    "only create on review resources is allowed."
                                ),
                                remediation=(
                                    "Restrict authorization.k8s.io rules to verbs=['create'] "
                                    "on *accessreviews/*rulesreviews."
                                ),
                            )
                        )
                for excl_group, excl_plural in _EXCLUDED_TENANT_CRDS:
                    if excl_group not in api_groups:
                        continue
                    matched_excl = [res for res in resources if res == excl_plural or res.startswith(f"{excl_plural}/")]
                    if not matched_excl:
                        continue
                    if (excl_group, excl_plural) == ("tailscale.com", "proxygrouppolicies") and set(verbs) <= {
                        "get",
                        "list",
                        "watch",
                    }:
                        continue
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-clusterrole-guard",
                            kind=kind,
                            name=name,
                            namespace="",
                            detail=(
                                f"ClusterRole requests excluded platform CRD {excl_group}/{excl_plural} "
                                f"(resources={matched_excl}, verbs={verbs})."
                            ),
                            remediation=_remediation_hint(
                                name,
                                "Remove excluded cluster-scoped CRD permissions or use a platform-managed add-on.",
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
                    if "nodes" in resources:
                        bad_node_verbs = sorted(set(verbs) & {"create", "delete", "deletecollection"})
                        if bad_node_verbs:
                            findings.append(
                                HelmPreflightFinding(
                                    category="unsupported",
                                    policy="forward-private-node-clusterrole-guard",
                                    kind=kind,
                                    name=name,
                                    namespace="",
                                    detail=(
                                        f"ClusterRole requests forbidden core nodes mutation verb(s): "
                                        f"{', '.join(bad_node_verbs)}."
                                    ),
                                    remediation=(
                                        "Restrict node rules to read/cordon/taint verbs "
                                        "(get, list, watch, patch, update); "
                                        "node lifecycle creation/deletion is platform-owned."
                                    ),
                                )
                            )

        # Scheduling guard checks apply across ALL access levels (Levels 0, 1, and 2).
        for pod_spec in _iter_pod_specs(raw):
            direct_node_name = str(pod_spec.get("nodeName") or "").strip()
            if direct_node_name:
                findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="forward-private-node-scheduling-guard",
                        kind=kind,
                        name=name,
                        namespace=namespace,
                        detail=(
                            f"Pod spec sets direct spec.nodeName={direct_node_name!r}; direct node assignment "
                            "bypasses attested node binding."
                        ),
                        remediation="Remove spec.nodeName and use nodeSelector or nodeAffinity instead.",
                    )
                )
            for sa_field in ("serviceAccountName", "serviceAccount"):
                sa_name = str(pod_spec.get(sa_field) or "").strip()
                if sa_name in _RESERVED_HOST_ONLY_SERVICE_ACCOUNTS:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-scheduling-guard",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail=f"Pod spec binds reserved host/control-plane ServiceAccount {sa_name!r}.",
                            remediation=(
                                "Bind a tenant-owned ServiceAccount instead of reserved platform ServiceAccounts."
                            ),
                        )
                    )
            raw_tolerations = pod_spec.get("tolerations")
            tolerations: Sequence[Any] = (
                raw_tolerations
                if isinstance(raw_tolerations, Sequence) and not isinstance(raw_tolerations, str)
                else ()
            )
            for tol in tolerations:
                if not isinstance(tol, Mapping):
                    continue
                t_key = str(tol.get("key") or "").strip()
                t_op = str(tol.get("operator") or "").strip()
                if t_key in {_UNATTESTED_NODE_TAINT_KEY, _QUARANTINED_NODE_TAINT_KEY}:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-scheduling-guard",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail=f"Pod spec tolerates restricted node lifecycle taint {t_key!r}.",
                            remediation="Remove unattested/quarantined node taint tolerations from tenant charts.",
                        )
                    )
                elif t_key == _HEALTH_GATE_NODE_TAINT_KEY and kind != "DaemonSet":
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-scheduling-guard",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail=(
                                f"Non-DaemonSet workload tolerates {_HEALTH_GATE_NODE_TAINT_KEY!r}; only DaemonSets "
                                "may schedule onto nodes during startup health-gate qualification."
                            ),
                            remediation="Remove forward.ai/health-gate toleration from non-DaemonSet workloads.",
                        )
                    )
                elif t_op == "Exists" and not t_key:
                    findings.append(
                        HelmPreflightFinding(
                            category="unsupported",
                            policy="forward-private-node-scheduling-guard",
                            kind=kind,
                            name=name,
                            namespace=namespace,
                            detail=(
                                "Pod spec declares a wildcard Exists toleration (empty key), which is restricted "
                                "to kube-system/kube-flannel DaemonSets."
                            ),
                            remediation=(
                                "Replace wildcard Exists tolerations with explicit taint keys (e.g. nvidia.com/gpu)."
                            ),
                        )
                    )
            if (
                require_explicit_approved_shape_selector
                and kind != "DaemonSet"
                and not _has_approved_shape_selector(pod_spec)
            ):
                findings.append(
                    HelmPreflightFinding(
                        category="scoped_profile_available",
                        policy="forward-private-node-scheduling-guard",
                        kind=kind,
                        name=name,
                        namespace=namespace,
                        detail=(
                            f"Non-DaemonSet Pod spec omits {_APPROVED_SHAPE_NODE_LABEL!r} via nodeSelector or "
                            "required nodeAffinity."
                        ),
                        remediation=(
                            f"Add required nodeAffinity {_APPROVED_SHAPE_NODE_LABEL}: Exists or enable "
                            "MAP/forward-private-node-approved-shape-affinity on the target cluster."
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
    require_explicit_approved_shape_selector: bool = False,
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
        try:
            loaded = json.loads(stripped)
        except json.JSONDecodeError:
            # Valid YAML flow-style mappings (e.g. `{apiVersion: v1, kind: ConfigMap}`) and multi-document
            # YAML streams starting with a JSON object are not valid single JSON documents; fall back to YAML.
            loaded = None
        if loaded is not None:
            if isinstance(loaded, list):
                docs = [d for d in loaded if isinstance(d, Mapping)]
            elif isinstance(loaded, Mapping):
                docs = [loaded]
            else:
                docs = []
            return analyze_rendered_helm_manifests(
                docs,
                node_access_level=node_access_level,
                require_explicit_approved_shape_selector=require_explicit_approved_shape_selector,
            )

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML is required to parse YAML manifests; install PyYAML (`pip install pyyaml`) "
            "or pass JSON-rendered manifests."
        ) from exc

    parsed_docs: list[Mapping[str, Any]] = []
    parse_findings: list[HelmPreflightFinding] = []
    try:
        for doc in yaml.safe_load_all(rendered_text):
            if isinstance(doc, Mapping):
                parsed_docs.append(doc)
    except yaml.YAMLError:
        for idx, chunk in enumerate(rendered_text.split("\n---"), start=1):
            if not chunk.strip():
                continue
            try:
                loaded_chunk = yaml.safe_load(chunk)
            except yaml.YAMLError as exc:
                parse_findings.append(
                    HelmPreflightFinding(
                        category="unsupported",
                        policy="helm-preflight-yaml-parser",
                        kind="ManifestDocument",
                        name=f"document-{idx}",
                        namespace="",
                        detail=f"Document failed safe YAML parsing: {exc}",
                        remediation="Fix non-standard YAML tags or quote scalar tokens before installing.",
                    )
                )
                continue
            if isinstance(loaded_chunk, Mapping):
                parsed_docs.append(loaded_chunk)

    report = analyze_rendered_helm_manifests(
        parsed_docs,
        node_access_level=node_access_level,
        require_explicit_approved_shape_selector=require_explicit_approved_shape_selector,
    )
    if not parse_findings:
        return report
    return HelmPreflightReport(
        verdict="unsupported",
        node_access_level=report.node_access_level,
        object_count=report.object_count,
        crd_count=report.crd_count,
        findings=(*report.findings, *parse_findings),
    )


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
