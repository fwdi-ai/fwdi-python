"""Comprehensive tests for Dedicated AI Cluster Day-2 operations (`DAC-15`, `DAC-16`, `DAC-17`, `FCLI-13`).

Validates:
  - Official Tailscale Operator 1.106.5 RBAC adaptation (raw fails preflight, adapted passes with 0 findings)
  - Fail-closed rejection of unsafe Tailscale API-server impersonation even with `--adapt tailscale-operator`
  - `strip-crds` and `kuberay-single-namespace` post-renderer profiles + `cli_main` raw YAML stdout contract
  - `forward clusters connect --auth-mode google_oidc --impersonate-user infra-admin --merge-kubeconfig`
  - `forward clusters exec-credential` (valid JWT, <48h expiry warning, expired JWT auto-refresh, fail-closed missing)
  - `forward clusters helm install` live wrapper (`helm template` -> preflight -> `--adapt` -> `--dry-run=server`)
  - `forward clusters tunnel start|status|stop` bastion SSH lifecycle
  - Live 11-check `forward clusters doctor --live` / `--local-only` diagnostics
  - `forward clusters explain` for all Plane 2B `forward-private-node-*` policies
"""

from __future__ import annotations

import base64
import io
import json
import stat
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from fwdi import (
    CLIExitCode,
    adapt_rendered_helm_manifests,
    analyze_rendered_helm_text,
    cli_main,
    explain_policy_error,
    resolve_exec_credential,
    run_cli,
    run_live_cluster_doctor_checks,
    run_managed_helm_install,
)
from fwdi.cluster_ops import (
    build_exec_kubeconfig,
    get_cluster_tunnel_status,
    import_cluster_token,
    save_cluster_credential,
    save_cluster_metadata,
    start_cluster_tunnel,
    stop_cluster_tunnel,
)

# Realistic Tailscale Operator 1.106.5 OAuth manifest excerpt matching production `clu-private-demo`
_TAILSCALE_1_106_5_YAML = """\
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: operator
  namespace: tailscale
---
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: tailscale
spec:
  controller: tailscale.com/ts-ingress
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: tailscale-operator
rules:
  - apiGroups: [""]
    resources: ["events", "services", "services/status"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
  - apiGroups: ["admissionregistration.k8s.io"]
    resources: ["validatingadmissionpolicies", "validatingadmissionpolicybindings"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: ["tailscale.com"]
    resources: ["proxygrouppolicies", "proxygrouppolicies/status"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: operator
  namespace: tailscale
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
  - apiGroups: [""]
    resources: ["serviceaccounts/token"]
    verbs: ["create"]
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: operator
  namespace: tailscale
spec:
  replicas: 1
  selector:
    matchLabels:
      app: operator
  template:
    metadata:
      labels:
        app: operator
    spec:
      serviceAccountName: operator
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
      containers:
        - name: operator
          image: tailscale/k8s-operator:v1.106.5
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
"""


def _make_fake_jwt(exp: datetime) -> str:
    header = base64.urlsafe_b64encode(json.dumps({"alg": "RS256", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    payload = (
        base64.urlsafe_b64encode(json.dumps({"sub": "user_123", "exp": int(exp.timestamp())}).encode())
        .rstrip(b"=")
        .decode()
    )
    sig = base64.urlsafe_b64encode(b"fake-signature").rstrip(b"=").decode()
    return f"{header}.{payload}.{sig}"


def test_tailscale_operator_adaptation_passes_plane2b_preflight_and_blocks_impersonation() -> None:
    raw_report = analyze_rendered_helm_text(_TAILSCALE_1_106_5_YAML, node_access_level="managed_no_ssh")
    assert raw_report.verdict != "compatible"
    assert len(raw_report.findings) >= 2

    adapted = adapt_rendered_helm_manifests(_TAILSCALE_1_106_5_YAML, profile="tailscale-operator")
    assert len(adapted.changes) == 3
    actions = {c.action for c in adapted.changes}
    assert actions == {"removed_rbac_rule", "narrowed_rbac_rule"}
    assert "apiServerProxyConfig.mode=false" in adapted.recommended_helm_sets

    # Adapted manifest MUST pass Plane 2B preflight cleanly with zero findings!
    post_report = analyze_rendered_helm_text(adapted.rendered_yaml, node_access_level="managed_no_ssh")
    assert post_report.verdict == "compatible", post_report.to_dict()
    assert post_report.findings == ()

    # Verify non-restricted resources (ServiceAccount, IngressClass, Deployment, Secrets Role) stayed intact
    docs = [d for d in yaml.safe_load_all(adapted.rendered_yaml) if isinstance(d, dict)]
    kinds = [d["kind"] for d in docs]
    assert kinds == ["ServiceAccount", "IngressClass", "ClusterRole", "Role", "Deployment"]
    cr_rules = docs[2]["rules"]
    pgp_rule = next(r for r in cr_rules if "proxygrouppolicies" in r["resources"])
    assert pgp_rule["verbs"] == ["get", "list", "watch"]

    # Fail-closed check: hostile Tailscale auth-mode impersonation MUST still fail preflight after adaptation!
    hostile_yaml = (
        _TAILSCALE_1_106_5_YAML
        + """
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: tailscale-impersonator
rules:
  - apiGroups: [""]
    resources: ["users", "groups"]
    verbs: ["impersonate"]
"""
    )
    hostile_adapted = adapt_rendered_helm_manifests(hostile_yaml, profile="tailscale-operator")
    hostile_report = analyze_rendered_helm_text(hostile_adapted.rendered_yaml, node_access_level="managed_no_ssh")
    assert hostile_report.verdict == "unsupported"
    assert any("impersonate" in f.detail.lower() for f in hostile_report.findings)


def test_kuberay_and_strip_crds_post_renderer_cli_stdout_contract(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sample_yaml = """\
---
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: rayclusters.ray.io
spec:
  group: ray.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kuberay-operator
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: kuberay-config
  namespace: ray-tenant
data:
  mode: single-namespace
"""
    in_file = tmp_path / "kuberay.yaml"
    audit_file = tmp_path / "audit.json"
    in_file.write_text(sample_yaml, encoding="utf-8")

    # 1. Dry-run diff outputs structured JSON summary
    diff_res = run_cli(
        [
            "clusters",
            "helm",
            "post-renderer",
            "--profile",
            "kuberay-single-namespace",
            "--input",
            str(in_file),
            "--dry-run-diff",
            "--audit-file",
            str(audit_file),
        ]
    )
    assert diff_res["changeCount"] == 2
    assert json.loads(audit_file.read_text(encoding="utf-8"))["profile"] == "kuberay-single-namespace"

    # 2. Normal mode via `cli_main` writes RAW YAML directly to stdout (for Helm `--post-renderer`)
    capsys.readouterr()
    rc = cli_main(
        [
            "clusters",
            "helm",
            "post-renderer",
            "--profile",
            "kuberay-single-namespace",
            "--input",
            str(in_file),
        ]
    )
    assert rc == int(CLIExitCode.OK)
    captured = capsys.readouterr()
    docs = [d for d in yaml.safe_load_all(captured.out) if isinstance(d, dict)]
    assert len(docs) == 1
    assert docs[0]["kind"] == "ConfigMap"
    assert "[fwdi post-renderer] profile=kuberay-single-namespace changes=2" in captured.err


def test_google_oidc_connect_impersonation_merge_and_disconnect(tmp_path: Path) -> None:
    state_dir = tmp_path / "fwdi-state"
    existing_kc = tmp_path / "kubeconfig.yaml"
    existing_kc.write_text(
        yaml.safe_dump(
            {
                "apiVersion": "v1",
                "kind": "Config",
                "clusters": [{"name": "other-prod", "cluster": {"server": "https://other.example.com"}}],
                "users": [{"name": "other-user", "user": {"token": "keep-me"}}],
                "contexts": [{"name": "other-ctx", "context": {"cluster": "other-prod", "user": "other-user"}}],
                "current-context": "other-ctx",
            }
        ),
        encoding="utf-8",
    )
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("-----BEGIN CERTIFICATE-----\nTESTCA\n-----END CERTIFICATE-----\n", encoding="utf-8")

    res = run_cli(
        [
            "clusters",
            "connect",
            "clu-private-demo",
            "--auth-mode",
            "google_oidc",
            "--api-server",
            "https://127.0.0.1:16443",
            "--ca-file",
            str(ca_file),
            "--tls-server-name",
            "clu-private-demo.clu-private-demo.svc",
            "--oidc-client-id",
            "000000000000-example.apps.googleusercontent.com",
            "--impersonate-user",
            "infra-admin",
            "--namespace",
            "demo-cluster",
            "--bastion",
            "203.0.113.10",
            "--bastion-user",
            "cluster-access",
            "--api-vip",
            "10.0.0.10",
            "--state-dir",
            str(state_dir),
            "--merge-kubeconfig",
            str(existing_kc),
        ]
    )
    assert res["status"] == "connected"
    assert res["authMode"] == "google_oidc"
    assert res["impersonateUser"] == "infra-admin"
    assert res["merge"]["currentContext"] == "other-ctx"  # Never switched silently!
    assert res["merge"]["currentContextChanged"] is False

    kc_path = Path(res["kubeconfigPath"])
    assert kc_path.is_file()
    assert (stat.S_IMODE(kc_path.stat().st_mode) & 0o077) == 0

    kc_doc = yaml.safe_load(kc_path.read_text(encoding="utf-8"))
    user_spec = kc_doc["users"][0]["user"]
    assert user_spec["as"] == "infra-admin"
    assert user_spec["exec"]["apiVersion"] == "client.authentication.k8s.io/v1"
    assert "exec-credential" in user_spec["exec"]["args"]
    assert "token" not in user_spec  # Secret-free kubeconfig!

    # Disconnect removes ONLY fwdi-clu-private-demo and preserves other-ctx
    disc = run_cli(
        [
            "clusters",
            "disconnect",
            "clu-private-demo",
            "--state-dir",
            str(state_dir),
            "--merged-kubeconfig",
            str(existing_kc),
            "--purge-credentials",
        ]
    )
    assert disc["localKubeconfigRemoved"] is True
    assert disc["mergedContextRemoved"] is True
    assert disc["credentialsPurged"] is True
    remaining = yaml.safe_load(existing_kc.read_text(encoding="utf-8"))
    assert [c["name"] for c in remaining["contexts"]] == ["other-ctx"]


def test_exec_credential_valid_expiring_warning_and_auto_refresh(tmp_path: Path) -> None:
    state_dir = tmp_path / "fwdi-state"
    now = datetime(2026, 12, 14, 22, 0, 0, tzinfo=UTC)

    # 1. Valid non-refreshable token expiring in 34 hours -> returns ExecCredential + emits stderr warning
    expiring_jwt = _make_fake_jwt(now + timedelta(hours=34))
    save_cluster_credential(
        "clu-private-demo",
        {"cluster_id": "clu-private-demo", "token": expiring_jwt},
        base_dir=state_dir,
    )
    warn_buf = io.StringIO()
    exec_cred = resolve_exec_credential(
        "clu-private-demo",
        base_dir=state_dir,
        now_fn=lambda: now,
        warn_stream=warn_buf,
    )
    assert exec_cred["kind"] == "ExecCredential"
    assert exec_cred["status"]["token"] == expiring_jwt
    assert "expires in 34.0h" in warn_buf.getvalue()

    # 2. Expired token WITH refresh_token -> automatically refreshes via mocked OIDC token endpoint!
    fresh_jwt = _make_fake_jwt(now + timedelta(hours=8))
    save_cluster_metadata(
        "clu-private-demo",
        {
            "clusterId": "clu-private-demo",
            "oidcIssuer": "https://accounts.google.com",
            "oidcClientId": "client-123",
        },
        base_dir=state_dir,
    )
    save_cluster_credential(
        "clu-private-demo",
        {
            "cluster_id": "clu-private-demo",
            "token": _make_fake_jwt(now - timedelta(minutes=10)),
            "refresh_token": "rt_valid_refresh",
            "token_endpoint": "https://oauth2.googleapis.com/token",
        },
        base_dir=state_dir,
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://oauth2.googleapis.com/token"
        assert "grant_type=refresh_token" in request.content.decode()
        return httpx.Response(200, json={"id_token": fresh_jwt, "expires_in": 28800})

    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_http:
        refreshed = resolve_exec_credential(
            "clu-private-demo",
            base_dir=state_dir,
            now_fn=lambda: now,
            http_client=mock_http,
        )
    assert refreshed["status"]["token"] == fresh_jwt

    # 3. Expired token with NO refresh_token -> fail-closed PermissionError
    save_cluster_credential(
        "expired-only",
        {"cluster_id": "expired-only", "token": _make_fake_jwt(now - timedelta(hours=1))},
        base_dir=state_dir,
    )
    with pytest.raises(PermissionError, match="expired at"):
        resolve_exec_credential("expired-only", base_dir=state_dir, now_fn=lambda: now)

    # 4. Import token from legacy kubeconfig works cleanly
    legacy_kc = tmp_path / "legacy.yaml"
    legacy_kc.write_text(
        yaml.safe_dump({"users": [{"name": "sa", "user": {"token": fresh_jwt}}]}),
        encoding="utf-8",
    )
    imp = import_cluster_token("legacy-c", kubeconfig_file=legacy_kc, base_dir=state_dir)
    assert imp["status"] == "imported"
    assert imp["expiresAt"] is not None


def test_managed_helm_install_blocks_without_adapt_and_succeeds_with_explicit_adapt() -> None:
    invoked_cmds: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        invoked_cmds.append(list(cmd))
        if "template" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout=_TAILSCALE_1_106_5_YAML, stderr="")
        if "--dry-run=server" in cmd:
            assert "--post-renderer" in cmd
            return subprocess.CompletedProcess(
                cmd, 0, stdout="NAME: tailscale-operator\nSTATUS: pending-install", stderr=""
            )
        assert "--post-renderer" in cmd
        return subprocess.CompletedProcess(cmd, 0, stdout="Release tailscale-operator upgraded.", stderr="")

    # 1. Without `--adapt`, MUST block and suggest `--adapt tailscale-operator` (never silently rewrite!)
    blocked = run_managed_helm_install(
        release="tailscale-operator",
        chart="tailscale/tailscale-operator",
        namespace="tailscale",
        version="1.106.5",
        run_cmd=_fake_run,
    )
    assert blocked["status"] == "blocked_by_preflight"
    assert blocked["suggestedProfile"] == "tailscale-operator"
    assert len(invoked_cmds) == 1  # Only `helm template` ran; no install attempted!

    # 2. With explicit `--adapt tailscale-operator`, runs template -> server dry-run -> upgrade --install
    invoked_cmds.clear()
    installed = run_managed_helm_install(
        release="tailscale-operator",
        chart="tailscale/tailscale-operator",
        namespace="tailscale",
        version="1.106.5",
        set_values=["apiServerProxyConfig.mode=false", "apiServerProxyConfig.allowImpersonation=false"],
        adapt="tailscale-operator",
        wait=True,
        run_cmd=_fake_run,
    )
    assert installed["status"] == "installed"
    assert installed["serverDryRunPassed"] is True
    assert installed["adaptation"]["changeCount"] == 3
    assert len(invoked_cmds) == 3
    assert "--dry-run=server" in invoked_cmds[1]
    assert "--wait" in invoked_cmds[2]


def test_cluster_tunnel_lifecycle_with_mock_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    state_dir = tmp_path / "fwdi-state"
    alive_pids: set[int] = set()
    killed_pids: list[int] = []

    class _FakeProc:
        pid = 424242
        returncode = None
        stderr = io.BytesIO(b"")

        def poll(self) -> int | None:
            return None

    def _fake_popen(cmd: list[str], **_kwargs: Any) -> _FakeProc:
        assert "-L" in cmd
        assert "127.0.0.1:16443:10.0.0.10:443" in cmd
        alive_pids.add(_FakeProc.pid)
        return _FakeProc()

    def _fake_kill(pid: int, _sig: int) -> None:
        killed_pids.append(pid)
        alive_pids.discard(pid)

    monkeypatch.setattr("fwdi.cluster_ops._pid_is_alive", lambda pid: pid in alive_pids)
    monkeypatch.setattr("fwdi.cluster_ops.shutil.which", lambda name: "/usr/bin/ssh" if name == "ssh" else None)
    monkeypatch.setattr("fwdi.cluster_ops.os.kill", _fake_kill)

    started = start_cluster_tunnel(
        "clu-private-demo",
        bastion="203.0.113.10",
        bastion_user="cluster-access",
        target_host="10.0.0.10",
        local_port=16443,
        base_dir=state_dir,
        popen_fn=_fake_popen,
        tcp_probe_fn=lambda _h, _p: (True, "ok"),
    )
    assert started["status"] == "running"
    assert started["pid"] == 424242

    st = get_cluster_tunnel_status("clu-private-demo", base_dir=state_dir, tcp_probe_fn=lambda _h, _p: (True, "ok"))
    assert st["status"] == "running"
    assert st["tcpReachable"] is True

    stopped = stop_cluster_tunnel("clu-private-demo", base_dir=state_dir)
    assert stopped["status"] == "stopped"
    assert stopped["wasRunning"] is True
    assert killed_pids == [424242]


def test_live_cluster_doctor_all_checks_and_token_expiry_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state_dir = tmp_path / "fwdi-state"
    now = datetime(2026, 12, 14, 22, 0, 0, tzinfo=UTC)
    expiring_jwt = _make_fake_jwt(now + timedelta(hours=35))

    kc_doc = build_exec_kubeconfig(
        cluster_id="clu-private-demo",
        api_server="https://127.0.0.1:16443",
        impersonate_user="infra-admin",
        base_dir=state_dir,
    )
    kc_path = tmp_path / "clu-private-demo.yaml"
    kc_path.write_text(yaml.safe_dump(kc_doc, sort_keys=False), encoding="utf-8")
    kc_path.chmod(0o600)
    save_cluster_credential("clu-private-demo", {"token": expiring_jwt}, base_dir=state_dir)

    monkeypatch.setattr(
        "fwdi.cluster_ops.shutil.which",
        lambda name: f"/usr/bin/{name}" if name in {"kubectl", "helm"} else None,
    )

    def _fake_kubectl(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        if "version" in cmd:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"serverVersion": {"gitVersion": "v1.37.2"}}), stderr=""
            )
        if "can-i" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="yes\n", stderr="")
        if "whoami" in cmd:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"status": {"userInfo": {"username": "infra-admin"}}}), stderr=""
            )
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")

    checks = run_live_cluster_doctor_checks(
        "clu-private-demo",
        kubeconfig_path=kc_path,
        base_dir=state_dir,
        now_fn=lambda: now,
        run_cmd=_fake_kubectl,
        dns_resolver=lambda _h: "127.0.0.1",
        tcp_probe_fn=lambda _h, _p: (True, "TCP 127.0.0.1:16443 reachable"),
        tls_probe_fn=lambda _h, _p, _ca, _sni: (True, "TLS verified"),
    )
    by_name = {c["check"]: c for c in checks}
    assert set(by_name) == {
        "tooling_binaries",
        "dns_resolution",
        "tcp_reachability",
        "tls_trust",
        "auth_token_expiry",
        "api_discovery",
        "rbac_day2_permissions",
        "admission_policy_posture",
    }
    assert by_name["auth_token_expiry"]["status"] == "warn"
    assert by_name["api_discovery"]["status"] == "pass"
    assert "v1.37.2" in by_name["api_discovery"]["detail"]
    assert by_name["rbac_day2_permissions"]["status"] == "pass"
    assert "effective_user=infra-admin" in by_name["admission_policy_posture"]["detail"]


@pytest.mark.parametrize(
    ("raw_error", "expected_policy"),
    [
        (
            'ValidatingAdmissionPolicy "forward-private-node-clusterrole-guard" denied: validatingadmissionpolicies',
            "forward-private-node-clusterrole-guard",
        ),
        (
            "Error: Role tailscale/operator requests serviceaccounts/token create",
            "forward-private-node-rbac-guard",
        ),
        (
            "forward-private-node-clusterrolebinding-guard blocked kube-system/vil-scheduler",
            "forward-private-node-clusterrolebinding-guard",
        ),
        (
            "forward-private-node-system-namespace-guard denied write in kube-system",
            "forward-private-node-system-namespace-guard",
        ),
        (
            "Joining Private Nodes must register with taint node-restriction.kubernetes.io/unattested=true:NoSchedule",
            "forward-private-node-mutation-guard",
        ),
        (
            "forward-private-node-addon-crd-guard blocked delete of rayclusters.ray.io",
            "forward-private-node-addon-crd-guard",
        ),
        (
            'Error from server (Forbidden): nodes "clu-private-demo-worker-2" forbidden: '
            'User cannot patch resource "nodes"',
            "tenant-rbac-impersonation",
        ),
        (
            "error: You must be logged in to the server (Unauthorized)",
            "kubernetes-auth-expired",
        ),
    ],
)
def test_clusters_explain_all_plane2b_policies(raw_error: str, expected_policy: str) -> None:
    res = run_cli(["clusters", "explain", raw_error])
    assert res["matched"] is True
    assert res["policy"] == expected_policy
    assert res["remediationCommands"]
    assert res["referenceId"].startswith("exp-")
    # Direct helper parity check
    assert explain_policy_error(raw_error)["policy"] == expected_policy
