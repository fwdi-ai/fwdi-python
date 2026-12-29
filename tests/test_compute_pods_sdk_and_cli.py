"""Tests for Forward Compute Pods SDK, CLI, Sandbox SSH tokens, and LocalForwardServer parity (ENG-10100)."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import httpx
import pytest

from fwdi import (
    AsyncComputePodsClient,
    AsyncForwardClient,
    AsyncFwdiClient,
    CLIExitCode,
    ComputePod,
    ComputePodAvailabilityResponse,
    ComputePodExecResult,
    ComputePodPort,
    ComputePodPortsResponse,
    ComputePodsClient,
    ComputePodSshToken,
    ComputePodVolumeMount,
    CreateComputePodRequest,
    ForwardClient,
    FwdiClient,
    LocalForwardServer,
    cli_main,
    format_ip_as_cidr,
    resolve_caller_cidr,
    run_cli,
    validate_cidr_allowlist,
)
from fwdi.compute_pods import (
    parse_command_spec,
    parse_env_spec,
    parse_port_spec,
    parse_secret_ref_spec,
    parse_volume_mount_spec,
)


def test_compute_pods_sync_and_async_client_api_parity() -> None:
    """ComputePodsClient and AsyncComputePodsClient expose 100% matching public methods and parameter names."""
    assert FwdiClient is ForwardClient
    assert AsyncFwdiClient is AsyncForwardClient

    sync_methods = {
        name: getattr(ComputePodsClient, name)
        for name in dir(ComputePodsClient)
        if not name.startswith("_") and callable(getattr(ComputePodsClient, name))
    }
    async_methods = {
        name: getattr(AsyncComputePodsClient, name)
        for name in dir(AsyncComputePodsClient)
        if not name.startswith("_") and callable(getattr(AsyncComputePodsClient, name))
    }
    assert set(sync_methods) == set(async_methods)
    assert set(sync_methods) == {
        "availability",
        "create",
        "create_tunnel",
        "delete",
        "exec",
        "get",
        "list",
        "list_tunnels",
        "logs",
        "ports",
        "ssh_token",
    }

    for name, sync_fn in sorted(sync_methods.items()):
        async_fn = async_methods[name]
        assert inspect.iscoroutinefunction(async_fn), f"AsyncComputePodsClient.{name} must be async def"
        sync_params = list(inspect.signature(sync_fn).parameters.keys())
        async_params = list(inspect.signature(async_fn).parameters.keys())
        assert sync_params == async_params, f"Mismatch on {name}: {sync_params} vs {async_params}"


def test_create_request_defaults_and_fail_closed_allowlist_validation() -> None:
    """PD-3 interruptionPolicy defaults to 'terminate'; SSH & TCP ports fail closed without valid CIDR allowlists."""
    minimal = CreateComputePodRequest(image="vllm/vllm-openai:v0.8.4", sku_id="l4", gpu_count=1)
    wire = minimal.to_api_payload()
    assert wire["interruptionPolicy"] == "terminate"
    assert wire["capacityType"] == "spot"
    assert wire["computeKind"] == "gpu"
    assert wire["allowFallbackToOnDemand"] is False
    # Omitting command preserves native OCI ENTRYPOINT/CMD
    assert "command" not in wire

    # CPU pod rejects gpuCount > 0
    with pytest.raises(ValueError, match="gpuCount"):
        CreateComputePodRequest(image="python:3.12-slim", compute_kind="cpu", gpu_count=1, vcpus=4, memory_gib=16)

    # SSH enabled without allowlist fails closed
    for bad_cidrs in (None, [], [""], ["203.0.113.7"], ["not-a-cidr"], ["203.0.113.7/33"]):
        with pytest.raises(ValueError):
            CreateComputePodRequest(
                image="ubuntu:24.04",
                ssh_enabled=True,
                ssh_allowed_cidrs=bad_cidrs,
            )

    # Raw TCP port without allowlist fails closed
    for bad_cidrs in (None, [], ["198.51.100.5"], ["999.0.0.1/32"]):
        with pytest.raises(ValueError):
            ComputePodPort(port=5432, protocol="tcp", allowed_cidrs=bad_cidrs)

    # Raw TCP port rejects HTTP auth attribute
    with pytest.raises(ValueError, match="not HTTP auth"):
        ComputePodPort(port=5432, protocol="tcp", auth="org", allowed_cidrs=["203.0.113.7/32"])

    # Valid SSH + TCP IPv4 & IPv6 CIDRs normalize and deduplicate cleanly
    valid = CreateComputePodRequest(
        name="db-pod",
        image="postgres:16",
        compute_kind="cpu",
        vcpus=4,
        memory_gib=16,
        arch="arm64",
        capacity_type="on_demand",
        interruption_policy="checkpoint_and_requeue",
        ports=[
            ComputePodPort(port=8000, protocol="http"),
            ComputePodPort(port=5432, protocol="tcp", allowed_cidrs=["203.0.113.7/32", "2001:db8::/32"]),
        ],
        volume_mounts=[ComputePodVolumeMount(volume_id="vol_01", mount_path="/data", read_only=True)],
        ssh_enabled=True,
        ssh_allowed_cidrs=["203.0.113.7/32", "203.0.113.7/32", "198.51.100.0/24"],
    )
    valid_wire = valid.to_api_payload()
    assert valid_wire["interruptionPolicy"] == "checkpoint_and_requeue"
    assert valid_wire["sshAllowedCidrs"] == ["203.0.113.7/32", "198.51.100.0/24"]
    assert valid_wire["ports"][0] == {"port": 8000, "protocol": "http", "auth": "org"}
    assert valid_wire["ports"][1] == {
        "port": 5432,
        "protocol": "tcp",
        "allowedCidrs": ["203.0.113.7/32", "2001:db8::/32"],
    }
    assert valid_wire["volumeMounts"] == [{"volumeId": "vol_01", "mountPath": "/data", "readOnly": True}]


def test_cidr_and_cli_spec_parsers() -> None:
    """Validate CIDR formatting, caller IP resolution, and port/volume/env/command spec parsers."""
    assert format_ip_as_cidr("203.0.113.42") == "203.0.113.42/32"
    assert format_ip_as_cidr("2001:db8::1") == "2001:db8::1/128"
    assert format_ip_as_cidr("198.51.100.0/24") == "198.51.100.0/24"
    assert validate_cidr_allowlist(["203.0.113.7/32", "203.0.113.7/32"]) == ["203.0.113.7/32"]

    assert resolve_caller_cidr(explicit_ip="203.0.113.9") == "203.0.113.9/32"
    assert resolve_caller_cidr(env={"FWDI_MY_IP": "198.51.100.12"}) == "198.51.100.12/32"
    assert resolve_caller_cidr(env={}, fetcher=lambda: "192.0.2.55") == "192.0.2.55/32"

    with pytest.raises(ValueError, match="CALLER_IP_RESOLVE_FAILED"):
        resolve_caller_cidr(env={}, fetcher=lambda: (_ for _ in ()).throw(RuntimeError("offline")))

    assert parse_env_spec("FOO=bar=baz") == ("FOO", "bar=baz")
    with pytest.raises(ValueError):
        parse_env_spec("MISSING_EQUALS")

    sref = parse_secret_ref_spec("HF_TOKEN=hf-read")
    assert sref.env_var == "HF_TOKEN" and sref.secret_name == "hf-read"

    assert parse_command_spec("python -m http.server 8000") == ["python", "-m", "http.server", "8000"]
    assert parse_command_spec('["python", "serve.py"]') == ["python", "serve.py"]

    # Port parsing including IPv6 CIDR and fallback caller CIDR
    p_http = parse_port_spec("8000:http:public")
    assert p_http.port == 8000 and p_http.protocol == "http" and p_http.auth == "public"

    p_tcp_v6 = parse_port_spec("5432:tcp:2001:db8::/32")
    assert p_tcp_v6.protocol == "tcp" and p_tcp_v6.allowed_cidrs == ["2001:db8::/32"]

    p_tcp_myip = parse_port_spec("6379:tcp", extra_tcp_cidrs=["203.0.113.7/32"])
    assert p_tcp_myip.allowed_cidrs == ["203.0.113.7/32"]

    with pytest.raises(ValueError, match="ALLOWLIST_REQUIRED"):
        parse_port_spec("6379:tcp")

    vol_ro = parse_volume_mount_spec("vol_01:/data:ro")
    assert vol_ro.volume_id == "vol_01" and vol_ro.mount_path == "/data" and vol_ro.read_only is True
    with pytest.raises(ValueError, match="absolute"):
        parse_volume_mount_spec("vol_01:relative/path")


def test_sync_compute_pods_and_sandbox_ssh_against_local_forward_server() -> None:
    """Sync SDK lifecycle against LocalForwardServer with tenant isolation and server-side fail-closed guards."""
    with LocalForwardServer() as srv:
        client_a = FwdiClient(
            base_url=srv.base_url,
            api_key=srv.org_a_owner_key,
            grid_base_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        )
        client_b = FwdiClient(
            base_url=srv.base_url,
            api_key=srv.org_b_owner_key,
            grid_base_url=srv.base_url,
            grid_token=srv.org_b_owner_key,
            org_id=srv.org_b_id,
        )
        try:
            assert isinstance(client_a.compute_pods, ComputePodsClient)

            # Availability with RFC 4.2 filters
            all_avail = client_a.compute_pods.availability()
            assert isinstance(all_avail, ComputePodAvailabilityResponse)
            assert all_avail.quote_ttl_seconds == 300
            assert any(o.availability_state == "unavailable_price_spike" for o in all_avail.offers)

            gpu_spot = client_a.compute_pods.availability(
                compute_kind="gpu",
                capacity_type="spot",
                residency="us_only",
                available_only=True,
            )
            assert gpu_spot.offers
            assert all(
                o.compute_kind == "gpu"
                and o.capacity_type == "spot"
                and o.residency == "us_only"
                and o.availability_state == "available"
                for o in gpu_spot.offers
            )

            cpu_eu = client_a.compute_pods.availability(compute_kind="cpu", residency="eu_gdpr", available_only=True)
            assert len(cpu_eu.offers) == 1
            assert cpu_eu.offers[0].sku_id == "cpu_arm64"
            assert cpu_eu.offers[0].hourly_rate_per_vcpu_usd == 0.014

            # Create GPU Spot pod with idempotency, ports, volume mount, SSH allowlist
            pod = client_a.compute_pods.create(
                name="vllm-spot-01",
                image="vllm/vllm-openai:v0.8.4",
                image_pull_secret_ref="regsec_01",
                compute_kind="gpu",
                sku_id="l4",
                gpu_count=1,
                vcpus=4,
                memory_gib=16,
                ephemeral_disk_gib=60,
                capacity_type="spot",
                max_hourly_price_usd=0.60,
                price_quote_token="spq_v1.local_gcp_usc1_l4_spot",
                cloud="gcp",
                residency="us_only",
                region="us-central1",
                args=["--model", "Qwen/Qwen3-8B", "--port", "8000"],
                env={"HF_HUB_ENABLE_HF_TRANSFER": "1"},
                secret_refs=[{"envVar": "HF_TOKEN", "secretName": "hf-read"}],
                ports=[
                    {"port": 8000, "protocol": "http", "auth": "org"},
                    {"port": 5432, "protocol": "tcp", "allowedCidrs": ["203.0.113.7/32"]},
                ],
                volume_mounts=[{"volumeId": "vol_01", "mountPath": "/data", "readOnly": False}],
                ssh_enabled=True,
                ssh_public_key="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleTestKey dev@example.com",
                ssh_allowed_cidrs=["203.0.113.7/32"],
                idempotency_key="idem-pod-01",
            )
            assert isinstance(pod, ComputePod)
            assert pod.id.startswith("cpod_local_")
            assert pod.interruption_policy == "terminate"
            assert pod.command is None
            assert pod.ssh_enabled is True
            assert pod.ssh_host == "ssh.us-central1.example.fwdi.ai"
            assert pod.ssh_port is not None
            assert pod.locked_hourly_rate_usd == 0.48
            assert len(pod.ports) == 2
            assert pod.ports[0].url and "example.fwdi.ai" in pod.ports[0].url
            assert pod.ports[1].host == "203.0.113.10"

            # Idempotent replay returns same pod ID
            replayed = client_a.compute_pods.create(
                name="vllm-spot-01",
                image="vllm/vllm-openai:v0.8.4",
                image_pull_secret_ref="regsec_01",
                compute_kind="gpu",
                sku_id="l4",
                gpu_count=1,
                vcpus=4,
                memory_gib=16,
                ephemeral_disk_gib=60,
                capacity_type="spot",
                max_hourly_price_usd=0.60,
                price_quote_token="spq_v1.local_gcp_usc1_l4_spot",
                cloud="gcp",
                residency="us_only",
                region="us-central1",
                args=["--model", "Qwen/Qwen3-8B", "--port", "8000"],
                env={"HF_HUB_ENABLE_HF_TRANSFER": "1"},
                secret_refs=[{"envVar": "HF_TOKEN", "secretName": "hf-read"}],
                ports=[
                    {"port": 8000, "protocol": "http", "auth": "org"},
                    {"port": 5432, "protocol": "tcp", "allowedCidrs": ["203.0.113.7/32"]},
                ],
                volume_mounts=[{"volumeId": "vol_01", "mountPath": "/data", "readOnly": False}],
                ssh_enabled=True,
                ssh_public_key="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleTestKey dev@example.com",
                ssh_allowed_cidrs=["203.0.113.7/32"],
                idempotency_key="idem-pod-01",
            )
            assert replayed.id == pod.id

            # Max price below live Spot rate fails closed with 409
            with pytest.raises(httpx.HTTPStatusError) as bid_exc:
                client_a.compute_pods.create(
                    image="ubuntu:24.04",
                    sku_id="l4",
                    gpu_count=1,
                    capacity_type="spot",
                    max_hourly_price_usd=0.10,
                )
            assert bid_exc.value.response.status_code == 409
            assert bid_exc.value.response.json()["detail"]["code"] == "SPOT_PRICE_EXCEEDED_MAX_BID"

            # List, get, ports, exec, ssh_token
            listed = client_a.compute_pods.list(compute_kind="gpu")
            assert len(listed.pods) == 1 and listed.pods[0].id == pod.id

            fetched = client_a.compute_pods.get(pod.id)
            assert fetched.id == pod.id and fetched.name == "vllm-spot-01"

            ports_resp = client_a.compute_pods.ports(pod.id)
            assert isinstance(ports_resp, ComputePodPortsResponse)
            assert ports_resp.pod_id == pod.id
            assert ports_resp.ssh_allowed_cidrs == ["203.0.113.7/32"]
            assert len(ports_resp.ports) == 2

            exec_resp = client_a.compute_pods.exec(pod.id, "nvidia-smi")
            assert isinstance(exec_resp, ComputePodExecResult)
            assert exec_resp.exit_code == 0 and "nvidia-smi" in exec_resp.stdout

            ssh_tok = client_a.compute_pods.ssh_token(pod.id)
            assert isinstance(ssh_tok, ComputePodSshToken)
            assert ssh_tok.host == "ssh.us-central1.example.fwdi.ai"
            assert ssh_tok.allowed_cidrs == ["203.0.113.7/32"]
            assert ssh_tok.certificate and "openssh.com" in ssh_tok.certificate
            assert f"-p {ssh_tok.port}" in ssh_tok.format_ssh_command()

            # Cross-tenant isolation: org_b cannot access org_a's pod
            with pytest.raises(httpx.HTTPStatusError) as iso_exc:
                client_b.compute_pods.get(pod.id)
            assert iso_exc.value.response.status_code == 404

            # Server-side fail-closed validation on raw HTTP requests bypassing SDK
            raw_no_ssh_cidr = client_a._grid_client.post(
                "/v1/compute/pods",
                json={"image": "ubuntu:24.04", "sshEnabled": True},
            )
            assert raw_no_ssh_cidr.status_code == 422

            raw_no_tcp_cidr = client_a._grid_client.post(
                "/v1/compute/pods",
                json={"image": "postgres:16", "ports": [{"port": 5432, "protocol": "tcp"}]},
            )
            assert raw_no_tcp_cidr.status_code == 422

            # Pod without SSH allowlist rejects ssh-token mint without allowedCidrs
            cpu_pod = client_a.compute_pods.create(
                name="cpu-worker-01",
                image="python:3.12-slim",
                compute_kind="cpu",
                vcpus=4,
                memory_gib=16,
                arch="arm64",
                capacity_type="spot",
            )
            with pytest.raises(httpx.HTTPStatusError) as no_cidr_tok:
                client_a.compute_pods.ssh_token(cpu_pod.id)
            assert no_cidr_tok.value.response.status_code == 422
            assert no_cidr_tok.value.response.json()["detail"]["code"] == "SSH_ALLOWLIST_REQUIRED"

            # Supplying allowed_cidrs on ssh_token succeeds
            cpu_tok = client_a.compute_pods.ssh_token(cpu_pod.id, allowed_cidrs=["198.51.100.5/32"])
            assert cpu_tok.allowed_cidrs == ["198.51.100.5/32"]

            # Delete pod and confirm 404 afterwards
            deleted = client_a.compute_pods.delete(pod.id)
            assert deleted.status == "terminated"
            with pytest.raises(httpx.HTTPStatusError) as gone_exc:
                client_a.compute_pods.get(pod.id)
            assert gone_exc.value.response.status_code == 404

            # Sandbox SSH token endpoint + fail-closed allowlist check
            sbx = client_a.create_sandbox({"name": "sbx-ssh-test"})
            sbx_id = sbx["id"]
            with pytest.raises(ValueError):
                client_a.create_sandbox_ssh_token(sbx_id, allowed_cidrs=[])
            with pytest.raises(httpx.HTTPStatusError) as sbx_no_allow:
                client_a.create_sandbox_ssh_token(sbx_id)
            assert sbx_no_allow.value.response.status_code == 422

            sbx_tok = client_a.create_sandbox_ssh_token(sbx_id, allowed_cidrs=["203.0.113.7/32"], ttl_seconds=600)
            assert sbx_tok["sandboxId"] == sbx_id
            assert sbx_tok["allowedCidrs"] == ["203.0.113.7/32"]
            assert sbx_tok["ttlSeconds"] == 600
            assert "ssh -p " in sbx_tok["sshCommand"]
        finally:
            client_a.close()
            client_b.close()


@pytest.mark.asyncio
async def test_async_compute_pods_and_sandbox_ssh_against_local_forward_server() -> None:
    """AsyncFwdiClient / AsyncForwardClient compute_pods and sandbox SSH token round-trips."""
    with LocalForwardServer() as srv:
        async with AsyncFwdiClient(
            base_url=srv.base_url,
            api_key=srv.org_a_owner_key,
            grid_base_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        ) as client:
            assert isinstance(client.compute_pods, AsyncComputePodsClient)

            avail = await client.compute_pods.availability(
                compute_kind="gpu", capacity_type="spot", available_only=True
            )
            assert avail.offers and all(o.compute_kind == "gpu" for o in avail.offers)

            pod = await client.compute_pods.create(
                name="async-pod-01",
                image="pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime",
                compute_kind="gpu",
                sku_id="b200",
                gpu_count=1,
                capacity_type="auto_cheapest",
                interruption_policy="requeue",
                ports=[{"port": 8888, "protocol": "http", "auth": "org"}],
                ssh_enabled=True,
                ssh_allowed_cidrs=["192.0.2.10/32"],
            )
            assert pod.interruption_policy == "requeue"
            assert pod.capacity_type == "auto_cheapest"
            assert pod.ssh_allowed_cidrs == ["192.0.2.10/32"]

            listed = await client.compute_pods.list()
            assert any(p.id == pod.id for p in listed.pods)
            fetched = await client.compute_pods.get(pod.id)
            assert fetched.id == pod.id
            ports = await client.compute_pods.ports(pod.id)
            assert len(ports.ports) == 1
            exec_res = await client.compute_pods.exec(pod.id, ["python", "-c", "print(1)"])
            assert exec_res.exit_code == 0 and "python" in exec_res.stdout
            tok = await client.compute_pods.ssh_token(pod.id)
            assert tok.allowed_cidrs == ["192.0.2.10/32"]
            deleted = await client.compute_pods.delete(pod.id)
            assert deleted.status == "terminated"

            sbx = await client.create_sandbox({"name": "async-sbx"})
            sbx_tok = await client.create_sandbox_ssh_token(sbx["id"], allowed_cidrs=["192.0.2.10/32"])
            assert sbx_tok["allowedCidrs"] == ["192.0.2.10/32"]


@pytest.mark.asyncio
async def test_ports_falls_back_to_pod_detail_when_ports_route_returns_404() -> None:
    """Both sync and async compute_pods.ports() fall back to GET /v1/compute/pods/{id} on 404."""
    pod_payload = {
        "id": "cpod_fallback_01",
        "status": "running",
        "ports": [{"port": 8000, "protocol": "http", "auth": "org", "url": "https://pod.example.fwdi.ai"}],
        "sshEnabled": True,
        "sshHost": "ssh.us-central1.example.fwdi.ai",
        "sshPort": 30100,
        "sshEndpoint": "ssh://root@ssh.us-central1.example.fwdi.ai:30100",
        "sshAllowedCidrs": ["203.0.113.7/32"],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/compute/pods/cpod_fallback_01/ports":
            return httpx.Response(404, json={"detail": "Not Found"})
        if request.url.path == "/v1/compute/pods/cpod_fallback_01":
            return httpx.Response(200, json=pod_payload)
        return httpx.Response(404, json={"detail": "Not Found"})

    transport = httpx.MockTransport(handler)
    with ForwardClient(api_key="fwdi_test", grid_base_url="https://bff.example.test", transport=transport) as s_client:
        s_ports = s_client.compute_pods.ports("cpod_fallback_01")
        assert s_ports.pod_id == "cpod_fallback_01"
        assert s_ports.ssh_port == 30100
        assert len(s_ports.ports) == 1

    async with AsyncForwardClient(
        api_key="fwdi_test", grid_base_url="https://bff.example.test", transport=transport
    ) as a_client:
        a_ports = await a_client.compute_pods.ports("cpod_fallback_01")
        assert a_ports.pod_id == "cpod_fallback_01"
        assert a_ports.ssh_allowed_cidrs == ["203.0.113.7/32"]


def test_cli_pods_and_compute_pods_alias_and_sandbox_ssh(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Test `fwdi pods`, `fwdi compute pods` alias, `--allow-my-ip`, fail-closed CLI errors, and `fwdi sandbox ssh`."""
    monkeypatch.setenv("FWDI_MY_IP", "203.0.113.42")
    pub_key_file = tmp_path / "test_ed25519.pub"
    pub_key_file.write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICliTestKey cli@example.com\n", encoding="utf-8")

    with LocalForwardServer() as srv:
        client = ForwardClient(
            base_url=srv.base_url,
            api_key=srv.org_a_owner_key,
            grid_base_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        )
        try:
            # 1. Availability via `fwdi pods` and `fwdi compute pods` alias
            avail = run_cli(
                ["pods", "availability", "--kind", "gpu", "--capacity", "spot", "--available-only"],
                client_override=client,
            )
            assert len(avail["offers"]) >= 2

            avail_alias = run_cli(
                ["compute", "pods", "availability", "--kind", "cpu", "--residency", "eu_gdpr"],
                client_override=client,
            )
            assert avail_alias["offers"][0]["skuId"] == "cpu_arm64"

            # 2. Fail-closed CLI validation when SSH or TCP port lacks allowlist
            rc_missing_ssh = cli_main(
                ["pods", "create", "--image", "ubuntu:24.04", "--ssh"],
                client_override=client,
            )
            assert rc_missing_ssh == int(CLIExitCode.USAGE)
            err_ssh = json.loads(capsys.readouterr().err)
            assert "sshAllowedCidrs" in err_ssh["error"]

            rc_missing_tcp = cli_main(
                ["pods", "create", "--image", "postgres:16", "--port", "5432:tcp"],
                client_override=client,
            )
            assert rc_missing_tcp == int(CLIExitCode.USAGE)
            err_tcp = json.loads(capsys.readouterr().err)
            assert "allowedCidrs" in err_tcp["error"]

            # 3. Create GPU Spot pod with --allow-my-ip populating BOTH SSH and TCP allowlists
            created = run_cli(
                [
                    "pods",
                    "create",
                    "--name",
                    "cli-gpu-pod",
                    "--image",
                    "vllm/vllm-openai:v0.8.4",
                    "--image-pull-secret",
                    "regsec_cli",
                    "--kind",
                    "gpu",
                    "--sku",
                    "l4",
                    "--gpu-count",
                    "1",
                    "--vcpus",
                    "4",
                    "--memory-gib",
                    "16G",
                    "--capacity",
                    "spot",
                    "--max-price",
                    "0.60",
                    "--env",
                    "MODEL=qwen",
                    "--secret-ref",
                    "HF_TOKEN=hf-secret",
                    "--port",
                    "8000:http:org",
                    "--port",
                    "5432:tcp",
                    "--volume",
                    "vol_data:/data:ro",
                    "--ssh",
                    "--ssh-key",
                    str(pub_key_file),
                    "--allow-my-ip",
                ],
                client_override=client,
            )
            pod_id = created["id"]
            assert created["interruptionPolicy"] == "terminate"
            assert created["imagePullSecretRef"] == "regsec_cli"
            assert created["sshAllowedCidrs"] == ["203.0.113.42/32"]
            assert created["ports"][1]["allowedCidrs"] == ["203.0.113.42/32"]
            assert created["ports"][1]["host"] == "203.0.113.10"
            assert created["volumeMounts"] == [{"volumeId": "vol_data", "mountPath": "/data", "readOnly": True}]
            assert "command" not in created

            # 4. Create CPU pod via `fwdi compute pods create` alias with --command and --interruption-policy
            cpu_created = run_cli(
                [
                    "compute",
                    "pods",
                    "create",
                    "--name",
                    "cli-cpu-pod",
                    "--image",
                    "python:3.12-slim",
                    "--kind",
                    "cpu",
                    "--vcpus",
                    "2",
                    "--memory-gib",
                    "8",
                    "--arch",
                    "amd64",
                    "--capacity",
                    "flex_start",
                    "--interruption-policy",
                    "requeue",
                    "--command",
                    "python -m http.server 8080",
                    "--port",
                    "8080:http:public",
                ],
                client_override=client,
            )
            assert cpu_created["computeKind"] == "cpu"
            assert cpu_created["capacityType"] == "flex_start"
            assert cpu_created["interruptionPolicy"] == "requeue"
            assert cpu_created["command"] == ["python", "-m", "http.server", "8080"]

            # 5. list, get, ports, exec, ssh, delete via both `pods` and `compute pods`
            listed = run_cli(["compute", "pods", "list"], client_override=client)
            assert listed["count"] == 2

            got = run_cli(["pods", "get", pod_id], client_override=client)
            assert got["id"] == pod_id

            ports = run_cli(["pods", "ports", pod_id], client_override=client)
            assert ports["podId"] == pod_id and len(ports["ports"]) == 2

            exec_out = run_cli(["pods", "exec", pod_id, "--", "nvidia-smi", "-L"], client_override=client)
            assert exec_out["exitCode"] == 0 and "nvidia-smi -L" in exec_out["stdout"]

            ssh_out = run_cli(
                ["pods", "ssh", pod_id, "--allow-my-ip", "--print-command"],
                client_override=client,
            )
            assert ssh_out["printCommand"] is True
            assert ssh_out["allowedCidrs"] == ["203.0.113.42/32"]
            assert ssh_out["sshCommand"].startswith("ssh -p ")

            del_out = run_cli(["compute", "pods", "delete", pod_id], client_override=client)
            assert del_out["status"] == "terminated"

            # 6. `fwdi sandbox ssh <id>` with --allow-cidr / --allow-my-ip / --print-command
            sbx = client.create_sandbox({"name": "cli-sbx-ssh"})
            sbx_id = sbx["id"]

            sbx_ssh_cidr = run_cli(
                ["sandbox", "ssh", sbx_id, "--allow-cidr", "198.51.100.8/32", "--print-command"],
                client_override=client,
            )
            assert sbx_ssh_cidr["sandboxId"] == sbx_id
            assert sbx_ssh_cidr["allowedCidrs"] == ["198.51.100.8/32"]
            assert sbx_ssh_cidr["printCommand"] is True
            assert sbx_ssh_cidr["sshCommand"].startswith("ssh -p ")

            sbx_ssh_myip = run_cli(
                ["sandbox", "ssh", sbx_id, "--allow-my-ip", "--print-command"],
                client_override=client,
            )
            assert sbx_ssh_myip["allowedCidrs"] == ["203.0.113.42/32"]
            assert sbx_ssh_myip["printCommand"] is True

            # Sandbox without allowlist fails closed on --print-command when no endpoint exists yet
            sbx_bare = client.create_sandbox({"name": "cli-sbx-bare"})
            with pytest.raises(ValueError, match="SSH_ALLOWLIST_REQUIRED"):
                run_cli(["sandbox", "ssh", sbx_bare["id"], "--print-command"], client_override=client)
        finally:
            client.close()


def test_existing_compute_and_sandbox_commands_remain_backwards_compatible() -> None:
    """PD-2 guard: adding `fwdi compute pods` and `fwdi sandbox ssh` flags does not break legacy commands."""
    seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        if request.url.path == "/v1/clusters/on-demand/skus":
            return httpx.Response(200, json={"skus": [{"id": "h200"}]})
        if request.url.path == "/v1/clusters/on-demand":
            return httpx.Response(200, json={"allocations": []})
        if request.url.path == "/v1/sandboxes/sbx_legacy":
            return httpx.Response(
                200,
                json={"id": "sbx_legacy", "status": "running", "sshEndpoint": "ssh://root@ssh.example.fwdi.ai:2222"},
            )
        return httpx.Response(200, json={"ok": True})

    client = ForwardClient(api_key="fwdi_test", transport=httpx.MockTransport(handler))
    try:
        assert run_cli(["compute", "skus"], client_override=client)["skus"] == [{"id": "h200"}]
        assert run_cli(["compute", "list"], client_override=client)["allocations"] == []
        sbx_ssh = run_cli(["sandbox", "ssh", "sbx_legacy"], client_override=client)
        assert sbx_ssh["sshEndpoint"] == "ssh://root@ssh.example.fwdi.ai:2222"
        assert sbx_ssh["sshCommand"] == "ssh -p 2222 root@ssh.example.fwdi.ai"
    finally:
        client.close()
    assert ("GET", "/v1/clusters/on-demand/skus") in seen
    assert ("GET", "/v1/clusters/on-demand") in seen
    assert ("GET", "/v1/sandboxes/sbx_legacy") in seen
