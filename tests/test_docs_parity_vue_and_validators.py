"""Regression tests for Vue CLI extraction and runtime semantic docs-parity checks (ENG-9277 / ENG-9278)."""

from __future__ import annotations

from pathlib import Path

from fwdi.cli import build_parser
from fwdi.docs_parity import extract_cli_commands_from_vue, verify_docs_parity


def test_vue_extraction_and_runtime_validators_catch_broken_model_factory_examples(tmp_path: Path) -> None:
    broken_vue = tmp_path / "broken-model-factory.vue"
    broken_vue.write_text(
        """<script setup lang="ts">
const cap = {
  command: 'forward train configs/rl.toml --volume legal-rl-v2',
  lines: [
    'action: forward train deploy run_84ab --mode multi-lora',
  ],
}
const cliSnippet = `uv tool install fwdi
forward train submit configs/rl.toml --volume legal-rl-v2
forward traces list --filter "reward<0.5 OR hitl_edited=true"`
</script>
""",
        encoding="utf-8",
    )

    extracted = extract_cli_commands_from_vue(broken_vue.read_text(encoding="utf-8"))
    assert len(extracted) == 4

    report = verify_docs_parity([broken_vue], parser_factory=build_parser)
    assert report["ok"] is False
    assert report["failedCount"] == 4
    errors = [f["error"] for f in report["failures"]]
    assert any("argparse_exit:2" in err for err in errors)
    assert any("unsupported_flag:--volume" in err for err in errors)
    assert any("hitl_edited=true" in err for err in errors)


def test_vue_extraction_passes_clean_model_factory_examples(tmp_path: Path) -> None:
    clean_vue = tmp_path / "clean-model-factory.vue"
    clean_vue.write_text(
        """<script setup lang="ts">
const cap = {
  command: 'forward train submit configs/rl.toml',
  lines: [
    'action: forward train deploy run_84ab --step 200 --mode multi_lora',
  ],
}
const cliSnippet = `uv tool install fwdi
forward login --key "$FORLEX_API_KEY"
forward eval run org/contract-verifier --model "$GRID_MODEL_ID" --hosted
forward train submit configs/rl.toml
forward train deploy run_84ab --step 200 --mode multi_lora
forward traces export-env --filter "reward<0.5" --out ./hard-cases`
</script>
""",
        encoding="utf-8",
    )
    report = verify_docs_parity([clean_vue], parser_factory=build_parser)
    assert report["ok"] is True, report
    assert report["failedCount"] == 0
    assert report["commandsChecked"] == 7


def test_quoted_capability_commands_are_checked_including_filters_and_deployments(tmp_path: Path) -> None:
    page = tmp_path / "capabilities.vue"
    page.write_text(
        r"""<script setup lang="ts">
const cards = [
  { command: 'forward eval run org/sample --model "$GRID_MODEL_ID" --hosted' },
  { command: "fwdi sandbox exec '$SANDBOX_ID' -- echo ready" },
  { command: 'forward traces export-env --filter "reward<0.5 OR hitl_edited=true" --out ./cases' },
  { lines: ['action: forward train deploy "$RUN_ID" --mode multi-lora', 'forward sandbox list'] },
  { command: "forward train status \"$RUN_ID\"" },
]
</script>""",
        encoding="utf-8",
    )
    report = verify_docs_parity([page], parser_factory=build_parser)
    assert report["ok"] is False
    assert [(error["line"], error["command"].split()[1]) for error in report["failures"]] == [
        (5, "traces"),
        (6, "train"),
    ]
    assert "hitl_edited=true" in report["failures"][0]["error"]
    assert report["commandsChecked"] == 4
    assert extract_cli_commands_from_vue(page.read_text(encoding="utf-8"))[-1] == (7, 'forward train status "$RUN_ID"')
