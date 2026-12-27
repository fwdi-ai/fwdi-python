"""Outside-trainer GRPO loop using Forward Rollouts-as-a-Service (`/v1/rl/rollouts`, ENG-10787).

Keep your own PyTorch/veRL/OpenRLHF trainer while offloading policy-pinned inference rollouts,
air-gapped gVisor sandboxes, and real registered `fwdi_verifiers` scoring to Forward.

Run locally against Forward's in-process emulator (zero credentials required):
    python examples/own_trainer_rl_rollouts.py --local

Run live against Forward TEST (`https://api.test.fwdi.ai`) or production (`https://api.fwdi.ai`):
    FWDI_API_KEY="fwk_..." FWDI_BASE_URL="https://api.test.fwdi.ai" \\
        python examples/own_trainer_rl_rollouts.py --model nemotron-3.5-bolt-e4b
"""

from __future__ import annotations

import argparse
import json
import math
import os
from collections import defaultdict
from typing import Any

from fwdi import ForwardClient


def compute_grpo_group_advantages(episodes: list[dict[str, Any]]) -> dict[str, list[float]]:
    """Compute group-relative GRPO advantages ``(r_i - mean) / std`` per ``groupId`` on the outside trainer."""
    rewards_by_group: dict[str, list[float]] = defaultdict(list)
    for ep in episodes:
        if ep.get("status") != "completed":
            continue
        rewards_by_group[str(ep.get("groupId") or "g0")].append(float(ep.get("reward") or 0.0))

    advantages: dict[str, list[float]] = {}
    for group_id, rewards in rewards_by_group.items():
        mean = sum(rewards) / len(rewards)
        var = sum((r - mean) ** 2 for r in rewards) / len(rewards)
        std = math.sqrt(var)
        advantages[group_id] = [round((r - mean) / std, 6) if std > 1e-8 else 0.0 for r in rewards]
    return advantages


def run_outside_trainer_step(
    client: ForwardClient,
    *,
    model: str,
    run_id: str = "outside_trainer_grpo_demo",
    verifier_env_ref: str = "forward/legal-citation-verifier@1.0.0",
) -> dict[str, Any]:
    """Execute one outside-trainer GRPO step: inspect pool policy version, collect rollouts, compute advantages."""
    pool = client.get_rl_rollout_pool(model=model)
    policy_version = int(pool.get("activePolicyVersion", 0))
    policy_revision_id = str(pool.get("revisionId") or f"rev_v{policy_version}")

    # Every task declares a real registered verifier (`metadata.verifier_env_ref`) and expected signals.
    # Tasks without a real verifier are refused by `/v1/rl/rollouts` (HTTP 422), never text-matched.
    tasks = [
        {
            "taskId": "legal_art422",
            "groupId": "grp_art422",
            "siblingIndex": sibling_idx,
            "prompt": "Cite the Brazilian Civil Code article governing objective good faith in contracts.",
            "metadata": {
                "verifier_env_ref": verifier_env_ref,
                "expected_signals": {"required_citations": ["Art. 422"]},
            },
        }
        for sibling_idx in range(4)
    ]

    batch = client.execute_rl_rollouts(
        {
            "runId": run_id,
            "model": model,
            "policyRevisionId": policy_revision_id,
            "policyVersion": policy_version,
            "maxStalenessLag": 1,
            "sandboxRuntime": "gke_gvisor",
            "blockNetwork": True,
            "tasks": tasks,
        }
    )

    batch_id = str(batch["batchId"])
    receipt = client.get_rl_rollout_receipt(batch_id)
    advantages = compute_grpo_group_advantages(list(receipt.get("episodes") or []))
    return {
        "pool": pool,
        "batchId": batch_id,
        "status": receipt.get("status"),
        "policyVersion": receipt.get("policyVersion"),
        "accounting": receipt.get("accounting"),
        "advantages": advantages,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Outside-trainer GRPO rollout example using Forward SDK")
    parser.add_argument("--local", action="store_true", help="Run against in-process LocalForwardServer emulator")
    parser.add_argument("--model", default=os.getenv("FWDI_RL_MODEL", "nemotron-3.5-bolt-e4b"))
    parser.add_argument("--run-id", default="outside_trainer_grpo_demo")
    parser.add_argument("--verifier", default="forward/legal-citation-verifier@1.0.0")
    args = parser.parse_args(argv)

    if args.local:
        from fwdi.testing import LocalForwardServer

        with LocalForwardServer() as srv:
            client = ForwardClient(
                base_url=srv.base_url,
                grid_base_url=srv.base_url,
                api_key=srv.org_a_owner_key,
                client_id="",
                org_id=srv.org_a_id,
            )
            try:
                summary = run_outside_trainer_step(
                    client, model=args.model, run_id=args.run_id, verifier_env_ref=args.verifier
                )
            finally:
                client.close()
    else:
        api_key = os.environ.get("FWDI_API_KEY", "").strip()
        base_url = os.environ.get("FWDI_BASE_URL", "").strip() or None
        if not api_key:
            raise SystemExit("Set FWDI_API_KEY (or pass --local to run against the local emulator).")
        client = ForwardClient(base_url=base_url, api_key=api_key, client_id="")
        try:
            summary = run_outside_trainer_step(
                client, model=args.model, run_id=args.run_id, verifier_env_ref=args.verifier
            )
        finally:
            client.close()

    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
