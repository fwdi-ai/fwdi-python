"""Generated forward-compatible Pydantic v2 contract models — DO NOT EDIT BY HAND."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GeneratedModel(BaseModel):
    """Base forward-compatible model preserving unknown server fields."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)


class AcceptancePolicy(GeneratedModel):
    dev_sha256: str | None = None
    max_evaluation_gpu_seconds: float | None = None
    metric: str | None = None
    min_gain: float | None = None
    model: str | None = None
    primary: Any = None
    regressions: dict[str, Any] | None = None
    require_confidence: bool | None = None
    revision: str | None = None
    version: int | None = None


class AcceptanceSuite(GeneratedModel):
    dataset_sha256: str | None = None
    max_drop: float | None = None
    min_families: int | None = None
    min_samples: int | None = None
    min_score: float | None = None


class AccessRequestBody(GeneratedModel):
    listing_id: str | None = Field(default=None, alias="listingId")


class AdapterSlotAllocation(GeneratedModel):
    base_model: str | None = None
    base_weights_cache_mode: str | None = None
    initial_optimizer_step: int | None = None
    isolation_mode: str | None = None
    max_rank: int | None = None
    placement_policy: str | None = None
    pool_id: str | None = None
    shared_rw_tenant_volume: bool | None = None
    slot_id: str | None = None
    vram_budget_mb: int | None = None


class AddManagedSSHKeyRequest(GeneratedModel):
    public_key: str | None = None


class AddonLifecyclePayload(GeneratedModel):
    active_dependent_cr_count: int | None = Field(default=None, alias="activeDependentCrCount")
    allow_compatible_rollback: bool | None = Field(default=None, alias="allowCompatibleRollback")
    target_version: Any = Field(default=None, alias="targetVersion")
    values: dict[str, Any] | None = None


class AgentAutoDeployResponse(GeneratedModel):
    deployment: Any = None
    dry_run: Any = Field(default=None, alias="dryRun")
    synthesis: dict[str, Any] | None = None
    transcription: Any = None


class AgentCatalogResponse(GeneratedModel):
    agents: list[dict[str, Any]] | None = None
    billing_unit: Any = Field(default=None, alias="billingUnit")
    credits_per_acu: Any = Field(default=None, alias="creditsPerAcu")
    execution_targets: list[dict[str, Any]] | None = Field(default=None, alias="executionTargets")
    gateway_base_url: Any = Field(default=None, alias="gatewayBaseUrl")
    lanes: list[dict[str, Any]] | None = None
    mcp_servers: list[dict[str, Any]] | None = Field(default=None, alias="mcpServers")
    mcp_templates: list[dict[str, Any]] | None = Field(default=None, alias="mcpTemplates")
    packs: list[dict[str, Any]] | None = None
    primary_region: Any = Field(default=None, alias="primaryRegion")
    vaults: list[dict[str, Any]] | None = None


class AgentDelegateResponse(GeneratedModel):
    receipt: Any = None
    run: Any = None


class AgentDeploymentDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    deleting: Any = None
    deployment_id: str | None = Field(default=None, alias="deploymentId")
    revoke_workflow_id: Any = Field(default=None, alias="revokeWorkflowId")
    status: str | None = None


class AgentDeploymentListResponse(GeneratedModel):
    deployments: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class AgentDeploymentRecord(GeneratedModel):
    adapter_artifact_id: Any = Field(default=None, alias="adapterArtifactId")
    adapter_uri: Any = Field(default=None, alias="adapterUri")
    agent_learning_enabled: Any = Field(default=None, alias="agentLearningEnabled")
    auto_promote_on_flywheel_win: Any = Field(default=None, alias="autoPromoteOnFlywheelWin")
    availability_strategy: Any = Field(default=None, alias="availabilityStrategy")
    base_agent_id: Any = Field(default=None, alias="baseAgentId")
    cluster_id: Any = Field(default=None, alias="clusterId")
    dedicated_cluster_id: Any = Field(default=None, alias="dedicatedClusterId")
    execution_target: Any = Field(default=None, alias="executionTarget")
    id: str | None = None
    lane: Any = None
    mcp_server_ids: list[str] | None = Field(default=None, alias="mcpServerIds")
    model_id: Any = Field(default=None, alias="modelId")
    name: str | None = None
    packs: list[str] | None = None
    region: Any = None
    status: Any = None
    system_prompt: Any = Field(default=None, alias="systemPrompt")
    vault_ids: list[str] | None = Field(default=None, alias="vaultIds")


class AgentFlywheelStatusResponse(GeneratedModel):
    auto_rl_enabled: bool | None = Field(default=None, alias="autoRlEnabled")
    buffered_trajectories_count: int | None = Field(default=None, alias="bufferedTrajectoriesCount")
    cycles: list[dict[str, Any]] | None = None
    last_cycle_status: Any = Field(default=None, alias="lastCycleStatus")
    min_trajectories_for_trigger: Any = Field(default=None, alias="minTrajectoriesForTrigger")
    target_base_model: Any = Field(default=None, alias="targetBaseModel")


class AgentFlywheelTriggerResponse(GeneratedModel):
    cycle_id: Any = Field(default=None, alias="cycleId")
    status: str | None = None
    trajectories_used: Any = Field(default=None, alias="trajectoriesUsed")


class AgentMcpServerDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    id: str | None = None


class AgentMcpServerRecord(GeneratedModel):
    auth_type: Any = Field(default=None, alias="authType")
    description: Any = None
    enabled: bool | None = None
    id: str | None = None
    name: str | None = None
    provider: Any = None
    server_url: Any = Field(default=None, alias="serverUrl")
    slug: Any = None
    template_id: Any = Field(default=None, alias="templateId")
    tenant_id: Any = Field(default=None, alias="tenantId")
    transport: Any = None


class AgentMcpServerVerifyResponse(GeneratedModel):
    discovered_tools: list[str] | None = Field(default=None, alias="discoveredTools")
    error: Any = None
    latency_ms: Any = Field(default=None, alias="latencyMs")
    server: Any = None
    verified: bool | None = None


class AgentMcpServersListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    servers: list[Any] | None = None
    templates: list[dict[str, Any]] | None = None


class AgentPermissionsResponse(GeneratedModel):
    can_manage: bool | None = Field(default=None, alias="canManage")
    members_may: list[str] | None = Field(default=None, alias="membersMay")


class AgentRunListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    runs: list[Any] | None = None


class AgentRunReceiptRecord(GeneratedModel):
    billing_unit: Any = None
    credits_per_acu: Any = None
    run_id: str | None = None
    steps: list[dict[str, Any]] | None = None
    tenant_id: Any = None
    total_acu: float | None = None
    total_credits: Any = None
    total_usd: Any = None
    usd_per_acu: Any = None


class AgentRunRecord(GeneratedModel):
    agent_id: Any = None
    created_at: Any = None
    error: Any = None
    goal: Any = None
    grounding: Any = None
    latency_class: Any = None
    output: Any = None
    run_id: str | None = None
    status: str | None = None
    tenant_id: Any = None
    thread_id: Any = None


class AgentTranscribeResponse(GeneratedModel):
    audio_sha256: Any = Field(default=None, alias="audioSha256")
    confidence: Any = None
    duration_seconds: Any = Field(default=None, alias="durationSeconds")
    language: Any = None
    provider: Any = None
    transcript: str | None = None


class AgentVaultCredentialsResponse(GeneratedModel):
    access_key_id: Any = Field(default=None, alias="accessKeyId")
    access_mode: Any = Field(default=None, alias="accessMode")
    aws_cli_snippet: Any = Field(default=None, alias="awsCliSnippet")
    bucket_name: Any = Field(default=None, alias="bucketName")
    connection_string: Any = Field(default=None, alias="connectionString")
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    expires_at: Any = Field(default=None, alias="expiresAt")
    prefix: Any = None
    region: Any = None
    s3_uri: Any = Field(default=None, alias="s3Uri")
    secret_access_key: Any = Field(default=None, alias="secretAccessKey")
    session_token: Any = Field(default=None, alias="sessionToken")
    storage_mode: Any = Field(default=None, alias="storageMode")
    tenant_id: Any = Field(default=None, alias="tenantId")
    vault_id: Any = Field(default=None, alias="vaultId")


class AgentVaultDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    id: str | None = None


class AgentVaultFileDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    file_id: str | None = Field(default=None, alias="fileId")
    vault_id: str | None = Field(default=None, alias="vaultId")


class AgentVaultFileRecord(GeneratedModel):
    content_type: Any = Field(default=None, alias="contentType")
    created_at: Any = Field(default=None, alias="createdAt")
    file_id: str | None = Field(default=None, alias="fileId")
    filename: Any = None
    s3_key: Any = Field(default=None, alias="s3Key")
    s3_uri: Any = Field(default=None, alias="s3Uri")
    sha256: Any = None
    size_bytes: Any = Field(default=None, alias="sizeBytes")
    upload_id: Any = Field(default=None, alias="uploadId")


class AgentVaultFilesListResponse(GeneratedModel):
    file_count: int | None = Field(default=None, alias="fileCount")
    files: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    s3_uri: Any = Field(default=None, alias="s3Uri")
    total_bytes: int | None = Field(default=None, alias="totalBytes")
    vault_id: str | None = Field(default=None, alias="vaultId")


class AgentVaultListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    vaults: list[Any] | None = None


class AgentVaultPresignUploadResponse(GeneratedModel):
    backend: Any = None
    expires_at: Any = Field(default=None, alias="expiresAt")
    headers: dict[str, Any] | None = None
    method: str | None = None
    object_key: Any = Field(default=None, alias="objectKey")
    url: Any = None


class AgentVaultRecord(GeneratedModel):
    auth_type: Any = Field(default=None, alias="authType")
    bucket_name: Any = Field(default=None, alias="bucketName")
    description: Any = None
    enabled: bool | None = None
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    id: str | None = None
    name: str | None = None
    prefix: Any = None
    project_id: Any = Field(default=None, alias="projectId")
    read_only: Any = Field(default=None, alias="readOnly")
    region: Any = None
    s3_uri: Any = Field(default=None, alias="s3Uri")
    slug: Any = None
    storage_mode: Any = Field(default=None, alias="storageMode")
    tenant_id: Any = Field(default=None, alias="tenantId")
    tus_endpoint_url: Any = Field(default=None, alias="tusEndpointUrl")


class AgentVaultTusSessionResponse(GeneratedModel):
    completed: bool | None = None
    file: Any = None
    location: Any = None
    offset: int | None = None
    upload_id: str | None = Field(default=None, alias="uploadId")
    upload_length: Any = Field(default=None, alias="uploadLength")
    vault_id: Any = Field(default=None, alias="vaultId")


class AiFleetTelemetryEventItem(GeneratedModel):
    actor_principal_id: str | None = None
    acu_burn_multiplier: float | None = None
    acu_window_total: float | None = None
    deployment_id: str | None = None
    destination_host: str | None = None
    egress_denied: bool | None = None
    envoy_l7_action: str | None = None
    event_time: Any = None
    exfil_domain: str | None = None
    fga_decision: str | None = None
    injection_score: float | None = None
    pii_entities_detected: int | None = None
    requested_scope: str | None = None
    scope_escalation_probe: bool | None = None
    source_event_id: Any = None
    stream_kind: str | None = None
    tool_name: str | None = None


class AiFleetTelemetryIngestRequest(GeneratedModel):
    acu_burn_spike_multiplier: Any = None
    archive_to_cold_parquet: bool | None = None
    events: list[Any] | None = None
    external_subscription_id: Any = None


class AnthropicMessageContentBlock(GeneratedModel):
    id: Any = None
    input: Any = None
    name: Any = None
    text: Any = None
    type: str | None = None


class AnthropicMessageResponse(GeneratedModel):
    content: list[Any] | None = None
    id: str | None = None
    model: str | None = None
    role: str | None = None
    stop_reason: Any = None
    stop_sequence: Any = None
    type: str | None = None
    usage: Any = None


class AnthropicMessageUsage(GeneratedModel):
    input_tokens: int | None = None
    output_tokens: int | None = None


class ApprovalInboxDecideRequest(GeneratedModel):
    additional_acu: float | None = Field(default=None, alias="additionalAcu")
    decision: str | None = None
    edited_arguments: Any = Field(default=None, alias="editedArguments")
    form_data: Any = Field(default=None, alias="formData")
    notes: Any = None


class ApprovalInboxDecisionResult(GeneratedModel):
    approval: Any = None
    approval_receipt: Any = None
    resumed_run: Any = None


class ApprovalInboxItem(GeneratedModel):
    action_summary: str | None = None
    allowed_approver_group_ids: list[str] | None = None
    allowed_approver_roles: list[str] | None = None
    allowed_approver_user_ids: list[str] | None = None
    approval_id: str | None = None
    artifact_id: Any = None
    artifact_kind: Any = None
    created_at: str | None = None
    decided_at: Any = None
    decided_by: Any = None
    decided_via: Any = None
    decision_notes: Any = None
    exclude_initiator: bool | None = None
    initiator_id: str | None = None
    interrupt_id: Any = None
    node_id: Any = None
    reason: str | None = None
    requested_payload: dict[str, Any] | None = None
    resumed_output: Any = None
    run_id: str | None = None
    slug: Any = None
    source_kind: str | None = None
    status: str | None = None
    tenant_id: str | None = None
    thread_id: Any = None
    title: str | None = None
    tool_name: Any = None
    trace_id: Any = None


class ApprovalInboxPage(GeneratedModel):
    has_more: bool | None = None
    items: list[Any] | None = None
    next_cursor: Any = None
    total_count: int | None = None


class ApprovePlan(GeneratedModel):
    notes: str | None = None


class ArchitectAdminInsightsResponse(GeneratedModel):
    demo_mode: bool | None = Field(default=None, alias="demoMode")
    fde_escalation_candidates: list[dict[str, Any]] | None = Field(default=None, alias="fdeEscalationCandidates")
    kpis: dict[str, Any] | None = None
    opportunity_map: list[dict[str, Any]] | None = Field(default=None, alias="opportunityMap")
    qualitative_analysis: Any = Field(default=None, alias="qualitativeAnalysis")


class ArchitectBuildResponse(GeneratedModel):
    agentic_layer: Any = Field(default=None, alias="agenticLayer")
    dual_ir: Any = Field(default=None, alias="dualIr")
    plan: dict[str, Any] | None = None
    production_app: Any = Field(default=None, alias="productionApp")
    studio_flow: Any = Field(default=None, alias="studioFlow")


class ArchitectCompileSopResponse(GeneratedModel):
    extracted_step_labels: list[str] | None = Field(default=None, alias="extractedStepLabels")
    six_pass_workflow_valid: bool | None = Field(default=None, alias="sixPassWorkflowValid")
    sop_artifact_bytes: Any = Field(default=None, alias="sopArtifactBytes")
    sop_artifact_mime_type: Any = Field(default=None, alias="sopArtifactMimeType")
    sop_artifact_sha256: Any = Field(default=None, alias="sopArtifactSha256")


class ArchitectPlanResponse(GeneratedModel):
    build_mode: Any = Field(default=None, alias="buildMode")
    clarifying_questions: list[dict[str, Any]] | None = Field(default=None, alias="clarifyingQuestions")
    created_at: Any = Field(default=None, alias="createdAt")
    deployment_blueprint: Any = Field(default=None, alias="deploymentBlueprint")
    llm_model: Any = Field(default=None, alias="llmModel")
    llm_provider: Any = Field(default=None, alias="llmProvider")
    persona_id: Any = Field(default=None, alias="personaId")
    plan_id: Any = Field(default=None, alias="planId")
    prd: Any = None
    prompt: Any = None
    stage: Any = None
    topology_kind: Any = Field(default=None, alias="topologyKind")


class ArchitectWorkspaceResponse(GeneratedModel):
    admin_insights: Any = Field(default=None, alias="adminInsights")
    admin_insights_preview_mode: Any = Field(default=None, alias="adminInsightsPreviewMode")
    apps: list[dict[str, Any]] | None = None
    personas: list[dict[str, Any]] | None = None
    plans: list[dict[str, Any]] | None = None
    prompt_library: list[dict[str, Any]] | None = Field(default=None, alias="promptLibrary")


class AssignApprovalMemberPayload(GeneratedModel):
    display_name: Any = Field(default=None, alias="displayName")
    principal_type: str | None = Field(default=None, alias="principalType")
    user_email: Any = Field(default=None, alias="userEmail")
    user_id: Any = Field(default=None, alias="userId")


class AssignComputeNodesRequest(GeneratedModel):
    capacity_type: str | None = None
    cpu_architecture: Any = None
    cpu_compute_nodes: int | None = None
    cpu_machine_type: Any = None
    kwok_virtual_gpu_nodes: int | None = None
    physical_gpu_spot_nodes: int | None = None
    simulated_accelerator_type: str | None = None
    simulated_gpus_per_cpu_node: int | None = None
    simulated_gpus_per_kwok_node: int | None = None


class AsyncRlBackendStatusResponse(GeneratedModel):
    backend_configured: bool | None = Field(default=None, alias="backendConfigured")
    enabled: bool | None = None
    live: bool | None = None
    rollout_pool_configured: bool | None = Field(default=None, alias="rolloutPoolConfigured")


class AsyncRlCapabilitiesResponse(GeneratedModel):
    agentic_rl_enabled: bool | None = Field(default=None, alias="agenticRlEnabled")
    async_rl: Any = Field(default=None, alias="asyncRl")
    async_rl_live: bool | None = Field(default=None, alias="asyncRlLive")
    pause_resume_enabled: bool | None = Field(default=None, alias="pauseResumeEnabled")
    pretrain_enabled: bool | None = Field(default=None, alias="pretrainEnabled")
    training_primitives_enabled: bool | None = Field(default=None, alias="trainingPrimitivesEnabled")


class AsyncRlStepRequest(GeneratedModel):
    actor_accelerator: str | None = Field(default=None, alias="actorAccelerator")
    candidate_outputs: dict[str, Any] | None = Field(default=None, alias="candidateOutputs")
    environment_slug: str | None = Field(default=None, alias="environmentSlug")
    group_size: int | None = Field(default=None, alias="groupSize")
    job_id: Any = Field(default=None, alias="jobId")
    learner_accelerator: str | None = Field(default=None, alias="learnerAccelerator")
    run_id: str | None = Field(default=None, alias="runId")
    weight_sync_latency_seconds: float | None = Field(default=None, alias="weightSyncLatencySeconds")


class AttestationEnvelopeResponse(GeneratedModel):
    payload: str | None = None
    payload_sha256: str | None = Field(default=None, alias="payloadSha256")
    payload_type: str | None = Field(default=None, alias="payloadType")
    schema_version: str | None = Field(default=None, alias="schemaVersion")
    signatures: list[Any] | None = None
    statement: dict[str, Any] | None = None


class AttestationSignatureModel(GeneratedModel):
    alg: str | None = None
    keyid: str | None = None
    sig: str | None = None


class AuthorizationCheckBody(GeneratedModel):
    estimated_acu: float | None = Field(default=None, alias="estimatedAcu")
    estimated_credits: Any = Field(default=None, alias="estimatedCredits")
    estimated_usd: Any = Field(default=None, alias="estimatedUsd")


class AutoDeployAgentFromRequestBody(GeneratedModel):
    adapter_artifact_id: Any = Field(default=None, alias="adapterArtifactId")
    agent_learning_enabled: Any = Field(default=None, alias="agentLearningEnabled")
    agent_plan_tier: Any = Field(default=None, alias="agentPlanTier")
    ai_node_pool: Any = Field(default=None, alias="aiNodePool")
    audio_base64: Any = Field(default=None, alias="audioBase64")
    auto_promote_on_flywheel_win: Any = Field(default=None, alias="autoPromoteOnFlywheelWin")
    auto_provision_mcp: bool | None = Field(default=None, alias="autoProvisionMcp")
    base_agent_id: Any = Field(default=None, alias="baseAgentId")
    cluster_id: Any = Field(default=None, alias="clusterId")
    compute_node_pool: Any = Field(default=None, alias="computeNodePool")
    compute_runtime: Any = Field(default=None, alias="computeRuntime")
    dedicated_compute_enabled: Any = Field(default=None, alias="dedicatedComputeEnabled")
    dedicated_compute_instance_count: Any = Field(default=None, alias="dedicatedComputeInstanceCount")
    dedicated_compute_instance_type: Any = Field(default=None, alias="dedicatedComputeInstanceType")
    dedicated_monthly_commitment_usd: Any = Field(default=None, alias="dedicatedMonthlyCommitmentUsd")
    disable_tools: bool | None = Field(default=None, alias="disableTools")
    dry_run: bool | None = Field(default=None, alias="dryRun")
    inference_tier: Any = Field(default=None, alias="inferenceTier")
    lane: Any = None
    language: str | None = None
    mcp_server_ids: list[str] | None = Field(default=None, alias="mcpServerIds")
    mime_type: str | None = Field(default=None, alias="mimeType")
    model_id: Any = Field(default=None, alias="modelId")
    name: Any = None
    packs: list[str] | None = None
    prompt: Any = None
    prompt_hint: Any = Field(default=None, alias="promptHint")
    sandbox_runtime: Any = Field(default=None, alias="sandboxRuntime")
    system_prompt: Any = Field(default=None, alias="systemPrompt")
    vault_ids: list[str] | None = Field(default=None, alias="vaultIds")


class AutoPlanRequest(GeneratedModel):
    acceptance_policy: Any = None
    dataset_id: str | None = None
    dispatch_after_approval: bool | None = None
    final_evaluation_provenance: Any = None
    final_evaluation_suites: Any = None
    intent: Any = None
    output_uri: Any = None
    recipe_id: Any = None


class AutoTrainingPlanResponse(GeneratedModel):
    base_model: Any = Field(default=None, alias="baseModel")
    cost_estimate: Any = Field(default=None, alias="costEstimate")
    job_id: Any = Field(default=None, alias="jobId")
    plan_hash: Any = Field(default=None, alias="planHash")
    plan_id: Any = Field(default=None, alias="planId")
    spec: Any = None
    status: str | None = None


class AutoTrainingPreviewResponse(GeneratedModel):
    candidates: list[dict[str, Any]] | None = None
    outcome: Any = None
    reason: Any = None
    rejected: list[dict[str, Any]] | None = None
    remaining_gpu_seconds: Any = Field(default=None, alias="remainingGpuSeconds")
    selected_model: Any = Field(default=None, alias="selectedModel")


class AutoTrainingTrialItem(GeneratedModel):
    acceptance: Any = None
    actions: list[str] | None = None
    artifact_id: Any = Field(default=None, alias="artifactId")
    comparison: Any = None
    control_version: Any = Field(default=None, alias="controlVersion")
    error_message: Any = Field(default=None, alias="errorMessage")
    job_id: str | None = Field(default=None, alias="jobId")
    metrics: Any = None
    status: str | None = None


class AutoTrainingTrialsResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    plan_id: str | None = Field(default=None, alias="planId")
    trials: list[Any] | None = None


class AwsGrantPackageResponse(GeneratedModel):
    connection_id: Any = Field(default=None, alias="connectionId")
    connection_state: Any = Field(default=None, alias="connectionState")
    package: dict[str, Any] | None = None
    validation: Any = None


class AwsGrantRegisterResponse(GeneratedModel):
    connection_id: str | None = Field(default=None, alias="connectionId")
    connection_state: str | None = Field(default=None, alias="connectionState")
    role_arn: str | None = Field(default=None, alias="roleArn")


class AwsGrantTemplateResponse(GeneratedModel):
    template: Any = None
    template_sha256: str | None = Field(default=None, alias="templateSha256")


class BackOfficeSopCompileInput(GeneratedModel):
    allow_desktop_rpa_fallback: bool | None = None
    bpms_edges: list[dict[str, Any]] | None = None
    bpms_nodes: list[dict[str, Any]] | None = None
    brazil_fiscal_validation_enabled: bool | None = None
    currency: str | None = None
    dual_approval_sod_above_tx: Any = None
    erp_company_code_default: str | None = None
    flowchart_base64: Any = None
    flowchart_mime_type: Any = None
    operator_name: str | None = None
    operator_slug: str | None = None
    process_description: str | None = None


class BackendCapabilities(GeneratedModel):
    backend_id: str | None = None
    base_weights_cache_mode: str | None = None
    display_name: str | None = None
    is_external_saas: bool | None = None
    max_model_params_billions: float | None = None
    preserves_accumulated_gradients_on_park: bool | None = None
    pricing_unit: str | None = None
    supported_loss_fns: list[str] | None = None
    supported_placement_policies: list[str] | None = None
    supported_regions: list[str] | None = None
    supported_tuning_modes: list[str] | None = None
    supports_lora_packing: bool | None = None
    supports_multimodal_inputs: bool | None = None
    supports_park_resume: bool | None = None


class BaselineListResponse(GeneratedModel):
    baselines: list[dict[str, Any]] | None = None
    schema_version: str | None = Field(default=None, alias="schemaVersion")


class BatchJobListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    jobs: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class BatchJobRecord(GeneratedModel):
    axiom_job_id: Any = Field(default=None, alias="axiomJobId")
    checkpoint_offset: int | None = Field(default=None, alias="checkpointOffset")
    cluster_id: Any = Field(default=None, alias="clusterId")
    created_at: str | None = Field(default=None, alias="createdAt")
    error: Any = None
    error_file_id: Any = Field(default=None, alias="errorFileId")
    id: str | None = None
    input_file_id: Any = Field(default=None, alias="inputFileId")
    input_uri: str | None = Field(default=None, alias="inputUri")
    model_id: str | None = Field(default=None, alias="modelId")
    output_file_id: Any = Field(default=None, alias="outputFileId")
    output_uri: str | None = Field(default=None, alias="outputUri")
    priority: str | None = None
    request_counts: Any = Field(default=None, alias="requestCounts")
    status: Any = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")


class BatchListResponse(GeneratedModel):
    data: list[Any] | None = None
    has_more: bool | None = None
    last_id: Any = None
    object: str | None = None


class BatchObjectRecord(GeneratedModel):
    endpoint: Any = None
    error_file_id: Any = None
    id: str | None = None
    input_file_id: Any = None
    object: str | None = None
    output_file_id: Any = None
    status: str | None = None


class BatchRequestCounts(GeneratedModel):
    completed: int | None = None
    failed: int | None = None
    total: int | None = None


class BenchmarkAttestationEnvelopeResponse(GeneratedModel):
    payload: str | None = None
    payload_sha256: str | None = Field(default=None, alias="payloadSha256")
    payload_type: str | None = Field(default=None, alias="payloadType")
    schema_version: str | None = Field(default=None, alias="schemaVersion")
    signatures: list[Any] | None = None
    statement: dict[str, Any] | None = None


class BenchmarkAttestationSignatureModel(GeneratedModel):
    alg: str | None = None
    keyid: str | None = None
    sig: str | None = None


class BenchmarkAttestationVerifyResponse(GeneratedModel):
    payload_sha256: Any = Field(default=None, alias="payloadSha256")
    reasons: list[str] | None = None
    statement: Any = None
    verified: bool | None = None


class BenchmarkRunListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    runs: list[Any] | None = None


class BenchmarkRunResponse(GeneratedModel):
    artifact_manifest: list[dict[str, Any]] | None = Field(default=None, alias="artifactManifest")
    attestation: dict[str, Any] | None = None
    baseline_id: str | None = Field(default=None, alias="baselineId")
    baseline_sha256: str | None = Field(default=None, alias="baselineSha256")
    checks: list[dict[str, Any]] | None = None
    cluster_id: Any = Field(default=None, alias="clusterId")
    created_at: str | None = Field(default=None, alias="createdAt")
    created_by: str | None = Field(default=None, alias="createdBy")
    package_sha256: str | None = Field(default=None, alias="packageSha256")
    profile: str | None = None
    recomputed: dict[str, Any] | None = None
    run_id: str | None = Field(default=None, alias="runId")
    schema_version: str | None = Field(default=None, alias="schemaVersion")
    series: dict[str, Any] | None = None
    supersedes_run_id: Any = Field(default=None, alias="supersedesRunId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    verdict: str | None = None
    verified: bool | None = None


class BenchmarkVerifyRequest(GeneratedModel):
    baseline_id: Any = Field(default=None, alias="baselineId")
    claimed_composite: Any = Field(default=None, alias="claimedComposite")
    claimed_fwdi_i: Any = Field(default=None, alias="claimedFwdiI")
    claimed_fwdi_t: Any = Field(default=None, alias="claimedFwdiT")
    claimed_tier: Any = Field(default=None, alias="claimedTier")
    per_gpu: list[Any] | None = Field(default=None, alias="perGpu")
    schema_version: str | None = Field(default=None, alias="schemaVersion")
    sku: Any = None
    tolerance: float | None = None


class BenchmarkVerifyResponse(GeneratedModel):
    attestation: dict[str, Any] | None = None
    baseline_id: str | None = Field(default=None, alias="baselineId")
    baseline_sha256: str | None = Field(default=None, alias="baselineSha256")
    checks: list[dict[str, Any]] | None = None
    recomputed: dict[str, Any] | None = None
    tolerance: float | None = None
    verified: bool | None = None


class BootProfileSpec(GeneratedModel):
    command: list[str] | None = None
    enabled: bool | None = None
    extra_prefetch_paths: list[str] | None = Field(default=None, alias="extraPrefetchPaths")
    timeout_seconds: Any = Field(default=None, alias="timeoutSeconds")


class BootstrapEntitlementsSummary(GeneratedModel):
    granted_keys: list[str] | None = Field(default=None, alias="grantedKeys")
    organization_id: str | None = Field(default=None, alias="organizationId")


class BootstrapMaintenanceBanner(GeneratedModel):
    enabled: bool | None = None
    link_label: Any = Field(default=None, alias="linkLabel")
    link_url: Any = Field(default=None, alias="linkUrl")
    message: str | None = None
    severity: str | None = None
    title: str | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class BootstrapOnboardingStatus(GeneratedModel):
    completed: bool | None = None
    has_api_key: bool | None = Field(default=None, alias="hasApiKey")
    invite_only: bool | None = Field(default=None, alias="inviteOnly")


class BootstrapQuotaAlert(GeneratedModel):
    breached: bool | None = None
    credits_per_acu: Any = Field(default=None, alias="creditsPerAcu")
    current: Any = None
    current_credits: Any = Field(default=None, alias="currentCredits")
    id: str | None = None
    limit: Any = None
    limit_credits: Any = Field(default=None, alias="limitCredits")
    message: Any = None
    metric: str | None = None
    severity: str | None = None
    source: Any = None
    source_status: Any = Field(default=None, alias="sourceStatus")
    usage_source_connected: Any = Field(default=None, alias="usageSourceConnected")


class BootstrapSnapshotResponse(GeneratedModel):
    active_quota_alert: Any = Field(default=None, alias="activeQuotaAlert")
    alerts: Any = None
    entitlements_summary: Any = Field(default=None, alias="entitlementsSummary")
    generated_at: str | None = Field(default=None, alias="generatedAt")
    maintenance_banner: Any = Field(default=None, alias="maintenanceBanner")
    onboarding_status: Any = Field(default=None, alias="onboardingStatus")
    tenant: Any = None


class BootstrapTenantContext(GeneratedModel):
    email: str | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")
    region_anchor: str | None = Field(default=None, alias="regionAnchor")
    region_anchor_url: str | None = Field(default=None, alias="regionAnchorUrl")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    user_id: str | None = Field(default=None, alias="userId")


class Budget(GeneratedModel):
    max_acu: Any = None
    max_credits: Any = None
    max_wall_clock_s: Any = None


class BuildSecretSpec(GeneratedModel):
    id: str | None = None
    value: str | None = None


class CPTJobRequest(GeneratedModel):
    base_model: str | None = Field(default=None, alias="baseModel")
    checkpoint_tier_config: Any = Field(default=None, alias="checkpointTierConfig")
    corpus_uri: str | None = Field(default=None, alias="corpusUri")
    dataset_id: Any = Field(default=None, alias="datasetId")
    engine: str | None = None
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: Any = Field(default=None, alias="gpuType")
    kueue_queue: Any = Field(default=None, alias="kueueQueue")
    learning_rate: float | None = Field(default=None, alias="learningRate")
    max_runtime_seconds: Any = Field(default=None, alias="maxRuntimeSeconds")
    max_steps: int | None = Field(default=None, alias="maxSteps")
    method: str | None = None
    orchestrator: str | None = None
    output_uri: Any = Field(default=None, alias="outputUri")
    promotion_profile: Any = Field(default=None, alias="promotionProfile")
    require8rail_rocev2: bool | None = Field(default=None, alias="require8railRocev2")
    tas_preferred_topology: Any = Field(default=None, alias="tasPreferredTopology")
    tas_required_topology: Any = Field(default=None, alias="tasRequiredTopology")


class CapacityReservationCheckRequest(GeneratedModel):
    accelerator_type: Any = Field(default=None, alias="acceleratorType")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    region: Any = None


class CapacityReservationCheckResponse(GeneratedModel):
    allocated_gpus: int | None = Field(default=None, alias="allocatedGpus")
    available_gpus: int | None = Field(default=None, alias="availableGpus")
    eligible: bool | None = None
    reasons: list[str] | None = None
    requested_gpus: int | None = Field(default=None, alias="requestedGpus")
    reservation_id: str | None = Field(default=None, alias="reservationId")
    status: str | None = None
    total_gpus: int | None = Field(default=None, alias="totalGpus")


class CapacityReservationListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    reservations: list[Any] | None = None


class CapacityReservationResponse(GeneratedModel):
    accelerator_type: str | None = Field(default=None, alias="acceleratorType")
    allocated_gpus: int | None = Field(default=None, alias="allocatedGpus")
    available_gpus: int | None = Field(default=None, alias="availableGpus")
    bound_cluster_ids: list[str] | None = Field(default=None, alias="boundClusterIds")
    cloud_provider: str | None = Field(default=None, alias="cloudProvider")
    created_at: str | None = Field(default=None, alias="createdAt")
    created_by: str | None = Field(default=None, alias="createdBy")
    ends_at: Any = Field(default=None, alias="endsAt")
    lock_mode: str | None = Field(default=None, alias="lockMode")
    name: str | None = None
    notes: Any = None
    oikos_contract_id: Any = Field(default=None, alias="oikosContractId")
    order_form_reference: Any = Field(default=None, alias="orderFormReference")
    provider_reservation_ref: str | None = Field(default=None, alias="providerReservationRef")
    region: str | None = None
    reservation_id: str | None = Field(default=None, alias="reservationId")
    starts_at: Any = Field(default=None, alias="startsAt")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    total_gpus: int | None = Field(default=None, alias="totalGpus")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    zone: Any = None


class ChatCompletionChoice(GeneratedModel):
    finish_reason: Any = None
    index: int | None = None
    message: Any = None


class ChatCompletionMessage(GeneratedModel):
    content: Any = None
    role: str | None = None
    tool_calls: Any = None


class ChatCompletionResponse(GeneratedModel):
    choices: list[Any] | None = None
    created: int | None = None
    id: str | None = None
    model: str | None = None
    object: str | None = None
    usage: Any = None


class ChatCompletionUsage(GeneratedModel):
    completion_tokens: int | None = None
    prompt_tokens: int | None = None
    total_tokens: int | None = None


class CheckpointListResponse(GeneratedModel):
    checkpoints: list[Any] | None = None
    session_id: Any = None


class ClaimAssessment(GeneratedModel):
    claim: str | None = None
    evidence: list[str] | None = None
    verdict: Any = None


class ClusterAccessApprovalEnvelope(GeneratedModel):
    approval: Any = None


class ClusterAccessApprovalRecord(GeneratedModel):
    access_level: Any = Field(default=None, alias="accessLevel")
    approval_id: Any = Field(default=None, alias="approvalId")
    approved_org_id: Any = Field(default=None, alias="approvedOrgId")
    cluster_id: Any = Field(default=None, alias="clusterId")
    id: Any = None
    members: list[dict[str, Any]] | None = None
    owner_org_id: Any = Field(default=None, alias="ownerOrgId")
    status: str | None = None


class ClusterAccessApprovalsResponse(GeneratedModel):
    approvals: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    owner_org_id: Any = Field(default=None, alias="ownerOrgId")
    viewer_role: Any = Field(default=None, alias="viewerRole")


class ClusterAccessDelegationRecord(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    delegation_id: Any = Field(default=None, alias="delegationId")
    expires_at: Any = Field(default=None, alias="expiresAt")
    id: Any = None
    principal_id: Any = Field(default=None, alias="principalId")
    role: Any = None
    status: str | None = None


class ClusterAccessDelegationsResponse(GeneratedModel):
    count: Any = None
    delegations: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterAccessMemberEnvelope(GeneratedModel):
    member: dict[str, Any] | None = None


class ClusterActionAuthorityResponse(GeneratedModel):
    actions: list[dict[str, Any]] | None = None
    count: int | None = None
    schema_version: Any = Field(default=None, alias="schemaVersion")


class ClusterActionRequestEnvelope(GeneratedModel):
    action_request: Any = Field(default=None, alias="actionRequest")


class ClusterActionRequestRecord(GeneratedModel):
    action: Any = None
    cluster_id: Any = Field(default=None, alias="clusterId")
    created_at: Any = Field(default=None, alias="createdAt")
    decided_by: Any = Field(default=None, alias="decidedBy")
    id: Any = None
    request_id: Any = Field(default=None, alias="requestId")
    requested_by: Any = Field(default=None, alias="requestedBy")
    status: str | None = None


class ClusterActionRequestsResponse(GeneratedModel):
    action_requests: list[Any] | None = Field(default=None, alias="actionRequests")
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterAttestationResponse(GeneratedModel):
    active_health_checks: dict[str, Any] | None = Field(default=None, alias="activeHealthChecks")
    attestation_posture: str | None = Field(default=None, alias="attestationPosture")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    cluster_status: str | None = Field(default=None, alias="clusterStatus")
    envelope: dict[str, Any] | None = None
    formal_validation: dict[str, Any] | None = Field(default=None, alias="formalValidation")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: str | None = Field(default=None, alias="gpuType")
    hardware_attestation: dict[str, Any] | None = Field(default=None, alias="hardwareAttestation")
    tenant_id: str | None = Field(default=None, alias="tenantId")


class ClusterAuditLogConfigResponse(GeneratedModel):
    active_sink_count: Any = Field(default=None, alias="activeSinkCount")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    delivery_mode: Any = Field(default=None, alias="deliveryMode")
    enabled: bool | None = None
    flush_interval_seconds: Any = Field(default=None, alias="flushIntervalSeconds")
    max_batch_bytes: Any = Field(default=None, alias="maxBatchBytes")
    oidc_issuer: Any = Field(default=None, alias="oidcIssuer")
    policy_profile: Any = Field(default=None, alias="policyProfile")
    query_ingest_enabled: Any = Field(default=None, alias="queryIngestEnabled")
    tenant_id: Any = Field(default=None, alias="tenantId")
    writer_service_account_email: Any = Field(default=None, alias="writerServiceAccountEmail")


class ClusterAuditLogEventsResponse(GeneratedModel):
    api_version: Any = Field(default=None, alias="apiVersion")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    count: int | None = None
    events: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    kind: Any = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterAuditLogIngestResponse(GeneratedModel):
    accepted: int | None = None
    cluster_id: Any = Field(default=None, alias="clusterId")
    status: str | None = None


class ClusterAuditLogOidcIdentityResponse(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    issuer: Any = None
    jwks: Any = None
    jwks_available: Any = Field(default=None, alias="jwksAvailable")
    jwks_uri: Any = Field(default=None, alias="jwksUri")
    openid_configuration_uri: Any = Field(default=None, alias="openidConfigurationUri")
    tenant_id: Any = Field(default=None, alias="tenantId")
    writer_service_account_email: Any = Field(default=None, alias="writerServiceAccountEmail")


class ClusterAuditLogSinkDeleteResponse(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    deleted: bool | None = None
    sink_id: str | None = Field(default=None, alias="sinkId")


class ClusterAuditLogSinkRecord(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    config: dict[str, Any] | None = None
    id: Any = None
    last_error: Any = Field(default=None, alias="lastError")
    last_verified_at: Any = Field(default=None, alias="lastVerifiedAt")
    name: Any = None
    sink_id: Any = Field(default=None, alias="sinkId")
    sink_type: Any = Field(default=None, alias="sinkType")
    status: Any = None
    tenant_id: Any = Field(default=None, alias="tenantId")
    verified: Any = None


class ClusterAuditLogSinksResponse(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    sinks: list[Any] | None = None


class ClusterCatalogResponse(GeneratedModel):
    catalog: list[dict[str, Any]] | None = None
    competitive_benchmarks: list[dict[str, Any]] | None = Field(default=None, alias="competitiveBenchmarks")
    cpu_compute_catalog: list[dict[str, Any]] | None = Field(default=None, alias="cpuComputeCatalog")
    drivers: list[dict[str, Any]] | None = None
    kubernetes_releases: list[dict[str, Any]] | None = Field(default=None, alias="kubernetesReleases")


class ClusterComputeNodesResponse(GeneratedModel):
    cluster: Any = None
    cluster_id: Any = Field(default=None, alias="clusterId")
    node_count: Any = Field(default=None, alias="nodeCount")
    status: str | None = None


class ClusterConnectionInfoResponse(GeneratedModel):
    access_level: Any = Field(default=None, alias="accessLevel")
    access_role: Any = Field(default=None, alias="accessRole")
    acting_org_id: Any = Field(default=None, alias="actingOrgId")
    allowed_namespaces: list[str] | None = Field(default=None, alias="allowedNamespaces")
    audience: Any = None
    cluster_id: Any = Field(default=None, alias="clusterId")


class ClusterCustomPricingResponse(GeneratedModel):
    competitive_benchmarks: list[dict[str, Any]] | None = Field(default=None, alias="competitiveBenchmarks")
    custom_pricing_profile: Any = Field(default=None, alias="customPricingProfile")
    has_custom_pricing_profile: bool | None = Field(default=None, alias="hasCustomPricingProfile")
    rate_card_version: Any = Field(default=None, alias="rateCardVersion")
    tenant_id: Any = Field(default=None, alias="tenantId")


class ClusterDeleteResponse(GeneratedModel):
    grafana_routes_deleted: Any = Field(default=None, alias="grafanaRoutesDeleted")
    id: str | None = None
    operation_id: Any = Field(default=None, alias="operationId")
    status: str | None = None


class ClusterFirewallResponse(GeneratedModel):
    allowed_cidrs: list[str] | None = Field(default=None, alias="allowedCidrs")
    cluster_id: Any = Field(default=None, alias="clusterId")
    status: str | None = None


class ClusterKubeconfigResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    context: Any = None
    expires_at: Any = Field(default=None, alias="expiresAt")
    kubeconfig: Any = None


class ClusterLogsResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    entries: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterLustreResizeResponse(GeneratedModel):
    capacity_gib: Any = Field(default=None, alias="capacityGib")
    cluster_id: Any = Field(default=None, alias="clusterId")
    status: str | None = None


class ClusterMaintenancePolicyResponse(GeneratedModel):
    auto_converge_gpu_nodes_when_idle: Any = Field(default=None, alias="autoConvergeGpuNodesWhenIdle")
    cluster_id: Any = Field(default=None, alias="clusterId")
    exclusion_scope: Any = Field(default=None, alias="exclusionScope")
    freeze_days: list[str] | None = Field(default=None, alias="freezeDays")
    recurrence: Any = None
    status: Any = None


class ClusterMaintenanceWindowEnvelope(GeneratedModel):
    maintenance_window: Any = Field(default=None, alias="maintenanceWindow")


class ClusterMaintenanceWindowRecord(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    end_time: Any = Field(default=None, alias="endTime")
    id: Any = None
    start_time: Any = Field(default=None, alias="startTime")
    status: str | None = None
    window_id: Any = Field(default=None, alias="windowId")


class ClusterMaintenanceWindowsResponse(GeneratedModel):
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    maintenance_windows: list[Any] | None = Field(default=None, alias="maintenanceWindows")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterManagedAddonItem(GeneratedModel):
    addon_id: str | None = Field(default=None, alias="addonId")
    artifact_verified: Any = Field(default=None, alias="artifactVerified")
    chart_ref: Any = Field(default=None, alias="chartRef")
    chart_sha256: Any = Field(default=None, alias="chartSha256")
    display_name: Any = Field(default=None, alias="displayName")
    image_digest: Any = Field(default=None, alias="imageDigest")
    image_ref: Any = Field(default=None, alias="imageRef")
    kind: Any = None
    protected_namespace: Any = Field(default=None, alias="protectedNamespace")
    rollback_versions: list[str] | None = Field(default=None, alias="rollbackVersions")
    status: Any = None
    version: Any = None


class ClusterManagedAddonOperationResponse(GeneratedModel):
    action: Any = None
    addon_id: Any = Field(default=None, alias="addonId")
    chart_ref: Any = Field(default=None, alias="chartRef")
    chart_sha256: Any = Field(default=None, alias="chartSha256")
    cluster_id: Any = Field(default=None, alias="clusterId")
    operation_id: Any = Field(default=None, alias="operationId")
    organization_id: Any = Field(default=None, alias="organizationId")
    previous_version: Any = Field(default=None, alias="previousVersion")
    protected_namespace: Any = Field(default=None, alias="protectedNamespace")
    status: str | None = None
    target_version: Any = Field(default=None, alias="targetVersion")


class ClusterManagedAddonsResponse(GeneratedModel):
    addons: list[Any] | None = None
    cluster_id: str | None = Field(default=None, alias="clusterId")
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: Any = Field(default=None, alias="organizationId")
    target_environment: Any = Field(default=None, alias="targetEnvironment")


class ClusterManifestsResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    manifests: Any = None


class ClusterNodeAccessResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    node_access_level: Any = Field(default=None, alias="nodeAccessLevel")
    node_admin_enabled: Any = Field(default=None, alias="nodeAdminEnabled")
    node_remote_access_enabled: Any = Field(default=None, alias="nodeRemoteAccessEnabled")
    requires_reimage_on_release: Any = Field(default=None, alias="requiresReimageOnRelease")
    status: Any = None


class ClusterObservabilityOptionsResponse(GeneratedModel):
    can_request_grafana: bool | None = Field(default=None, alias="canRequestGrafana")


class ClusterObservabilityResponse(GeneratedModel):
    can_manage: Any = Field(default=None, alias="canManage")
    public_grafana: bool | None = Field(default=None, alias="publicGrafana")
    status: str | None = None
    url: Any = None


class ClusterPrepaymentRemittanceResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    contract_id: Any = Field(default=None, alias="contractId")
    reference: Any = None
    status: str | None = None


class ClusterPrivateLinkRecord(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    created_at: Any = Field(default=None, alias="createdAt")
    deleted: Any = None
    id: Any = None
    link_id: Any = Field(default=None, alias="linkId")
    provider: Any = None
    service_name: Any = Field(default=None, alias="serviceName")
    status: Any = None
    verified: Any = None


class ClusterPrivateLinksResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    private_links: list[Any] | None = Field(default=None, alias="privateLinks")


class ClusterProvisioningStatusResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    stage: Any = None
    status: str | None = None
    steps: list[dict[str, Any]] | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class ClusterQuoteRequest(GeneratedModel):
    accelerator_type: str | None = None
    apply_customer_pricing_profile: bool | None = None
    billing_anniversary_day: Any = None
    billing_cycle_anchor_day: Any = None
    billing_mode: Any = None
    billing_time: Any = None
    clock_lock_mode: str | None = None
    cmek_key_uri: Any = None
    contract_start_date: Any = None
    cpu_architecture: str | None = None
    cpu_capacity_type: str | None = None
    cpu_compute_nodes: int | None = None
    cpu_machine_type: Any = None
    custom_lustre_rate_per_tib_month_usd: Any = None
    custom_pricing_profile_id: Any = None
    custom_unit_hourly_rate_usd: Any = None
    driver_version: Any = None
    gpudirect_rdma_enabled: Any = None
    gpudirect_storage_enabled: Any = None
    idle_lending_enabled: bool | None = None
    include_managed_high_memory_node: Any = None
    include_managed_platform_nodes: Any = None
    invoice_grace_period_days: Any = None
    is_custom_quote: bool | None = None
    isolation_tier: str | None = None
    kernel_module_type: Any = None
    kubernetes_track: Any = None
    kubernetes_version: Any = None
    local_nvme_mode: Any = None
    lustre_capacity_gib: Any = None
    lustre_enabled: Any = None
    lustre_tier_mbps_per_tib: Any = None
    mig_mode: Any = None
    mig_profile: str | None = None
    model_parameters_billions: float | None = None
    nccl_collective_profile: Any = None
    nccl_profile: Any = None
    net_payment_term_days: Any = None
    object_storage_capacity_gib: int | None = None
    payment_due_days_before_anniversary: Any = None
    payment_lead_calendar_days: Any = None
    prefer_hyperdisk_ml_weights: bool | None = None
    prepaid_credit_balance_usd: float | None = None
    prepayment_amortization_mode: Any = None
    prepayment_credit_application_mode: Any = None
    prepayment_rate_pct: Any = None
    rapid_cache_enabled: Any = None
    region: str | None = None
    reservation_id: Any = None
    reservation_lock_mode: Any = None
    reservation_name: Any = None
    shared_storage_group_id: Any = None
    storage_bucket_scope: Any = None
    storage_tier: Any = None
    storage_tier_group: Any = None
    subscription_at: Any = None
    term_months: int | None = None
    tier1_networking_enabled: bool | None = None
    vcluster_version: Any = None
    workload_mode: str | None = None
    xpu_count: int | None = None


class ClusterQuoteResponse(GeneratedModel):
    accelerator_type: Any = Field(default=None, alias="acceleratorType")
    breakdown: dict[str, Any] | None = None
    currency: str | None = None
    hourly_usd: Any = Field(default=None, alias="hourlyUsd")
    monthly_usd: Any = Field(default=None, alias="monthlyUsd")
    region: Any = None
    xpu_count: Any = Field(default=None, alias="xpuCount")


class ClusterReclaimP0Response(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    reclaimed_count: int | None = Field(default=None, alias="reclaimedCount")
    status: str | None = None


class ClusterS3MountRecord(GeneratedModel):
    bucket: Any = None
    deleted: Any = None
    id: Any = None
    mount_id: Any = Field(default=None, alias="mountId")
    mount_path: Any = Field(default=None, alias="mountPath")
    prefix: Any = None
    status: Any = None
    verified: Any = None


class ClusterS3MountsResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    mounts: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterSalesEscalationResponse(GeneratedModel):
    reasons: list[str] | None = None
    recommended_action: Any = Field(default=None, alias="recommendedAction")
    requires_escalation: bool | None = Field(default=None, alias="requiresEscalation")


class ClusterSelfHealResponse(GeneratedModel):
    actions: list[dict[str, Any]] | None = None
    cluster_id: Any = Field(default=None, alias="clusterId")
    status: str | None = None


class ClusterSharedListResponse(GeneratedModel):
    clusters: list[Any] | None = None
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ClusterSharedVclusterStatusResponse(GeneratedModel):
    available: bool | None = None
    endpoint: Any = None
    region: Any = None
    status: str | None = None


class ClusterSshAccessResponse(GeneratedModel):
    can_manage_keys: bool | None = Field(default=None, alias="canManageKeys")
    key_fingerprints: list[str] | None = Field(default=None, alias="keyFingerprints")
    node_access_level: Any = Field(default=None, alias="nodeAccessLevel")
    node_admin_enabled: Any = Field(default=None, alias="nodeAdminEnabled")
    node_remote_access_enabled: Any = Field(default=None, alias="nodeRemoteAccessEnabled")
    port_forward_command: Any = Field(default=None, alias="portForwardCommand")
    ready: bool | None = None
    ssh_command: Any = Field(default=None, alias="sshCommand")
    status: Any = None


class ClusterStorageAvailabilityResponse(GeneratedModel):
    regional_cells: list[Any] | None = Field(default=None, alias="regionalCells")


class ClusterStorageUpdateResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    lustre_capacity_gib: Any = Field(default=None, alias="lustreCapacityGib")
    lustre_enabled: Any = Field(default=None, alias="lustreEnabled")
    rapid_cache_enabled: Any = Field(default=None, alias="rapidCacheEnabled")
    status: Any = None
    storage_tier: Any = Field(default=None, alias="storageTier")


class ClusterSwapGenerationResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    status: str | None = None
    target_accelerator_type: Any = Field(default=None, alias="targetAcceleratorType")


class ClusterTestSpotProfileResponse(GeneratedModel):
    accelerator_type: Any = Field(default=None, alias="acceleratorType")
    enabled: bool | None = None
    max_xpu_count: Any = Field(default=None, alias="maxXpuCount")
    region: Any = None


class ClusterTestSpotVerifyResponse(GeneratedModel):
    checks: list[dict[str, Any]] | None = None
    status: str | None = None
    verified: bool | None = None


class ClusterUpgradeOperationResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    dispatch_mode: Any = Field(default=None, alias="dispatchMode")
    operation_id: Any = Field(default=None, alias="operationId")
    snapshot_id: Any = Field(default=None, alias="snapshotId")
    status: str | None = None
    temporal_task_queue: Any = Field(default=None, alias="temporalTaskQueue")
    temporal_workflow_id: Any = Field(default=None, alias="temporalWorkflowId")


class ClusterUpgradePathsResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    current_version: Any = Field(default=None, alias="currentVersion")
    paths: list[dict[str, Any]] | None = None


class ClusterVclusterResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    endpoint: Any = None
    namespace: Any = None
    status: str | None = None
    vcluster_id: Any = Field(default=None, alias="vclusterId")


class ClusterVclusterWorkloadsResponse(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    workload: Any = None
    workloads: list[dict[str, Any]] | None = None


class ColumnMapping(GeneratedModel):
    columns: dict[str, Any] | None = None
    field_1_schema: str | None = Field(default=None, alias="schema")
    version: int | None = None


class CommitVaultFileBody(GeneratedModel):
    allowed_group_ids: list[str] | None = Field(default=None, alias="allowedGroupIds")
    allowed_user_ids: list[str] | None = Field(default=None, alias="allowedUserIds")
    content: Any = None
    content_base64: Any = Field(default=None, alias="contentBase64")
    content_type: str | None = Field(default=None, alias="contentType")
    embedding_space_id: Any = Field(default=None, alias="embeddingSpaceId")
    file_id: Any = Field(default=None, alias="fileId")
    filename: str | None = None
    object_key: Any = Field(default=None, alias="objectKey")
    s3_uri: Any = Field(default=None, alias="s3Uri")
    sha256: Any = None
    size_bytes: Any = Field(default=None, alias="sizeBytes")


class CompleteNodeAccessReimageDowngradeRequest(GeneratedModel):
    hardware_erase_evidence: dict[str, Any] | None = Field(default=None, alias="hardwareEraseEvidence")
    provider_reimage_evidence: Any = Field(default=None, alias="providerReimageEvidence")
    workflow_id: str | None = Field(default=None, alias="workflowId")


class CompleteOnboardingRequest(GeneratedModel):
    invite_code: Any = Field(default=None, alias="inviteCode")


class CompletionChoice(GeneratedModel):
    finish_reason: Any = None
    index: int | None = None
    text: str | None = None


class CompletionResponse(GeneratedModel):
    choices: list[Any] | None = None
    created: int | None = None
    id: str | None = None
    model: str | None = None
    object: str | None = None
    usage: Any = None


class ComputeAvailabilityOffer(GeneratedModel):
    allowed_counts: list[int] | None = Field(default=None, alias="allowedCounts")
    availability_state: str | None = Field(default=None, alias="availabilityState")
    available: bool | None = None
    capacity_type: str | None = Field(default=None, alias="capacityType")
    cloud: str | None = None
    compute_kind: str | None = Field(default=None, alias="computeKind")
    currency: str | None = None
    estimated_obtainability: Any = Field(default=None, alias="estimatedObtainability")
    min_gpus: int | None = Field(default=None, alias="minGpus")
    min_preemption_notice_seconds: Any = Field(default=None, alias="minPreemptionNoticeSeconds")
    offer_id: str | None = Field(default=None, alias="offerId")
    price_quote_token: Any = Field(default=None, alias="priceQuoteToken")
    quote_expires_at: Any = Field(default=None, alias="quoteExpiresAt")
    quoted_hourly_rate_usd: Any = Field(default=None, alias="quotedHourlyRateUsd")
    region: str | None = None
    residency: str | None = None
    sku: str | None = None
    updated_at: str | None = Field(default=None, alias="updatedAt")
    whole_node_only: bool | None = Field(default=None, alias="wholeNodeOnly")


class ComputeAvailabilityResponse(GeneratedModel):
    accelerators: list[dict[str, Any]] | None = None
    offers: list[Any] | None = None
    regions: list[dict[str, Any]] | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class ComputePodListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    pods: list[Any] | None = None


class ComputePodLogsResponse(GeneratedModel):
    container: str | None = None
    fetched_at: str | None = Field(default=None, alias="fetchedAt")
    logs: str | None = None
    pod_id: str | None = Field(default=None, alias="podId")
    tail_lines: int | None = Field(default=None, alias="tailLines")
    truncated: bool | None = None


class ComputePodPortEndpoint(GeneratedModel):
    allowed_cidrs: list[str] | None = Field(default=None, alias="allowedCidrs")
    container_port: int | None = Field(default=None, alias="containerPort")
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    external_port: Any = Field(default=None, alias="externalPort")
    host: Any = None
    protocol: str | None = None
    require_auth: bool | None = Field(default=None, alias="requireAuth")
    status: str | None = None


class ComputePodPortSpec(GeneratedModel):
    allowed_cidrs: list[str] | None = Field(default=None, alias="allowedCidrs")
    container_port: int | None = Field(default=None, alias="containerPort")
    expose_tunnel: bool | None = Field(default=None, alias="exposeTunnel")
    protocol: str | None = None
    require_auth: bool | None = Field(default=None, alias="requireAuth")


class ComputePodPortsResponse(GeneratedModel):
    pod_id: str | None = Field(default=None, alias="podId")
    ports: list[Any] | None = None
    ssh_enabled: bool | None = Field(default=None, alias="sshEnabled")


class ComputePodRecord(GeneratedModel):
    args: Any = None
    backend_target: str | None = Field(default=None, alias="backendTarget")
    billing_ended_at: Any = Field(default=None, alias="billingEndedAt")
    billing_mode: str | None = Field(default=None, alias="billingMode")
    checkpoint_sync_interval_seconds: Any = Field(default=None, alias="checkpointSyncIntervalSeconds")
    cluster_endpoint: Any = Field(default=None, alias="clusterEndpoint")
    cluster_id: Any = Field(default=None, alias="clusterId")
    command: Any = None
    completed_attempts: list[int] | None = Field(default=None, alias="completedAttempts")
    compute_class: Any = Field(default=None, alias="computeClass")
    created_at: str | None = Field(default=None, alias="createdAt")
    disk_gib: int | None = Field(default=None, alias="diskGib")
    disruption_triggered: bool | None = Field(default=None, alias="disruptionTriggered")
    env_keys: list[str] | None = Field(default=None, alias="envKeys")
    exhausted_tiers: list[str] | None = Field(default=None, alias="exhaustedTiers")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: str | None = Field(default=None, alias="gpuType")
    handled_preemption_event_ids: list[str] | None = Field(default=None, alias="handledPreemptionEventIds")
    id: str | None = None
    image: str | None = None
    image_pull_secrets: list[str] | None = Field(default=None, alias="imagePullSecrets")
    interruption_policy: str | None = Field(default=None, alias="interruptionPolicy")
    last_checkpoint_uri: Any = Field(default=None, alias="lastCheckpointUri")
    last_metered_at: Any = Field(default=None, alias="lastMeteredAt")
    locked_hourly_rate_usd: Any = Field(default=None, alias="lockedHourlyRateUsd")
    marketplace_lease_id: Any = Field(default=None, alias="marketplaceLeaseId")
    max_requeues: int | None = Field(default=None, alias="maxRequeues")
    memory_gib: int | None = Field(default=None, alias="memoryGib")
    name: str | None = None
    namespace: str | None = None
    pending_cleanups: list[Any] | None = Field(default=None, alias="pendingCleanups")
    pending_settlement_attempt: Any = Field(default=None, alias="pendingSettlementAttempt")
    placement_zone: str | None = Field(default=None, alias="placementZone")
    pod_name: str | None = Field(default=None, alias="podName")
    ports: list[Any] | None = None
    price_hold_until: Any = Field(default=None, alias="priceHoldUntil")
    price_quote: Any = Field(default=None, alias="priceQuote")
    quote_lease_id: Any = Field(default=None, alias="quoteLeaseId")
    ready_at: Any = Field(default=None, alias="readyAt")
    region: str | None = None
    requeue_count: int | None = Field(default=None, alias="requeueCount")
    residency: Any = None
    restored_from_snapshot_id: Any = Field(default=None, alias="restoredFromSnapshotId")
    runtime_class: str | None = Field(default=None, alias="runtimeClass")
    runtime_pod_id: Any = Field(default=None, alias="runtimePodId")
    secret_bindings: list[Any] | None = Field(default=None, alias="secretBindings")
    secret_refs: list[str] | None = Field(default=None, alias="secretRefs")
    selected_cloud: Any = Field(default=None, alias="selectedCloud")
    selected_tier: Any = Field(default=None, alias="selectedTier")
    selected_zone: Any = Field(default=None, alias="selectedZone")
    settled_attempts: list[int] | None = Field(default=None, alias="settledAttempts")
    settlement_pending: bool | None = Field(default=None, alias="settlementPending")
    snapshot_id: Any = Field(default=None, alias="snapshotId")
    ssh_allowed_cidrs: list[str] | None = Field(default=None, alias="sshAllowedCidrs")
    ssh_enabled: bool | None = Field(default=None, alias="sshEnabled")
    ssh_host: Any = Field(default=None, alias="sshHost")
    ssh_port: Any = Field(default=None, alias="sshPort")
    status: str | None = None
    stop_reason: Any = Field(default=None, alias="stopReason")
    tcp_routes: list[Any] | None = Field(default=None, alias="tcpRoutes")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    tunnels: list[Any] | None = None
    updated_at: str | None = Field(default=None, alias="updatedAt")
    vcpus: int | None = None
    volume_mounts: list[Any] | None = Field(default=None, alias="volumeMounts")
    working_dir: Any = Field(default=None, alias="workingDir")


class ComputePodSecretRef(GeneratedModel):
    env_name: str | None = Field(default=None, alias="envName")
    secret_key: str | None = Field(default=None, alias="secretKey")
    secret_name: str | None = Field(default=None, alias="secretName")


class ComputePodSnapshotPolicy(GeneratedModel):
    enable_cpu_startup_boost: bool | None = Field(default=None, alias="enableCpuStartupBoost")
    enabled: bool | None = None
    include_gpu_memory: bool | None = Field(default=None, alias="includeGpuMemory")
    trigger_mode: str | None = Field(default=None, alias="triggerMode")
    ttl_seconds: int | None = Field(default=None, alias="ttlSeconds")


class ComputePodSnapshotResponse(GeneratedModel):
    artifact_handles: list[dict[str, Any]] | None = Field(default=None, alias="artifactHandles")
    bound_content_name: Any = Field(default=None, alias="boundContentName")
    capture_duration_seconds: Any = Field(default=None, alias="captureDurationSeconds")
    namespace: Any = None
    pod_id: str | None = Field(default=None, alias="podId")
    pod_name: Any = Field(default=None, alias="podName")
    provider_kind: Any = Field(default=None, alias="providerKind")
    snapshot_id: str | None = Field(default=None, alias="snapshotId")
    snapshot_store_name: Any = Field(default=None, alias="snapshotStoreName")
    status: str | None = None
    storage_uri: Any = Field(default=None, alias="storageUri")
    trigger_name: Any = Field(default=None, alias="triggerName")


class ComputePodSshTokenRequest(GeneratedModel):
    public_key: Any = Field(default=None, alias="publicKey")
    ttl_seconds: int | None = Field(default=None, alias="ttlSeconds")
    username: str | None = None


class ComputePodSshTokenResponse(GeneratedModel):
    allowed_cidrs: list[str] | None = Field(default=None, alias="allowedCidrs")
    certificate: str | None = None
    expires_at: str | None = Field(default=None, alias="expiresAt")
    pod_id: Any = Field(default=None, alias="podId")
    sandbox_id: Any = Field(default=None, alias="sandboxId")
    ssh_command: str | None = Field(default=None, alias="sshCommand")
    ssh_host: str | None = Field(default=None, alias="sshHost")
    ssh_port: int | None = Field(default=None, alias="sshPort")
    username: str | None = None


class ComputePodTcpRouteRecord(GeneratedModel):
    allowed_cidrs: list[str] | None = Field(default=None, alias="allowedCidrs")
    container_port: int | None = Field(default=None, alias="containerPort")
    created_at: str | None = Field(default=None, alias="createdAt")
    external_host: str | None = Field(default=None, alias="externalHost")
    external_port: int | None = Field(default=None, alias="externalPort")
    id: str | None = None
    kind: str | None = None
    pod_id: str | None = Field(default=None, alias="podId")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")


class ComputePodTunnelListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    tunnels: list[Any] | None = None


class ComputePodTunnelRecord(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    global_vanity_alias: bool | None = Field(default=None, alias="globalVanityAlias")
    https_url: str | None = Field(default=None, alias="httpsUrl")
    id: str | None = None
    pod_id: str | None = Field(default=None, alias="podId")
    require_auth: bool | None = Field(default=None, alias="requireAuth")
    status: str | None = None
    target_port: int | None = Field(default=None, alias="targetPort")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    vanity_https_url: Any = Field(default=None, alias="vanityHttpsUrl")


class ComputePodVolumeMount(GeneratedModel):
    mount_path: str | None = Field(default=None, alias="mountPath")
    read_only: bool | None = Field(default=None, alias="readOnly")
    volume_id: str | None = Field(default=None, alias="volumeId")


class ComputeSpec(GeneratedModel):
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    tensor_parallel_size: int | None = Field(default=None, alias="tensorParallelSize")


class ConfigureAgentFlywheelBody(GeneratedModel):
    auto_rl_enabled: bool | None = Field(default=None, alias="autoRlEnabled")
    min_trajectories_for_trigger: int | None = Field(default=None, alias="minTrajectoriesForTrigger")
    target_base_model: str | None = Field(default=None, alias="targetBaseModel")


class ConnectorFactorySynthesizeBody(GeneratedModel):
    allowed_staging_domain: str | None = None
    auth_scheme: str | None = None
    connector_slug: str | None = None
    include_write_tools: bool | None = None
    openapi_spec: dict[str, Any] | None = None
    pagination_style: str | None = None
    payload_format: str | None = None
    protected_system_tags: list[str] | None = None
    roe_attestation_id: Any = None
    spec_format: str | None = None
    target_git_repo: str | None = None


class ConsoleArchitectDeployBody(GeneratedModel):
    answers: dict[str, Any] | None = None
    app_id: Any = Field(default=None, alias="appId")
    build_mode: Any = Field(default=None, alias="buildMode")
    description: Any = None
    edges: Any = None
    flow_id: Any = Field(default=None, alias="flowId")
    max_acu_per_run: float | None = Field(default=None, alias="maxAcuPerRun")
    name: Any = None
    nodes: Any = None
    persona_id: Any = Field(default=None, alias="personaId")
    plan_id: Any = Field(default=None, alias="planId")
    prd_edits: dict[str, Any] | None = Field(default=None, alias="prdEdits")
    prompt: Any = None
    require_hitl_for_writes: bool | None = Field(default=None, alias="requireHitlForWrites")
    slug: Any = None


class ConsoleArchitectDeployResponse(GeneratedModel):
    app_url: str | None = Field(default=None, alias="appUrl")
    connected_integrations: list[dict[str, Any]] | None = Field(default=None, alias="connectedIntegrations")
    deployed: bool | None = None
    hosted_app: dict[str, Any] | None = Field(default=None, alias="hostedApp")
    llm_status: str | None = Field(default=None, alias="llmStatus")
    llm_warning: Any = Field(default=None, alias="llmWarning")
    missing_integrations: list[dict[str, Any]] | None = Field(default=None, alias="missingIntegrations")
    optional_setup_actions: list[dict[str, Any]] | None = Field(default=None, alias="optionalSetupActions")
    plan_id: Any = Field(default=None, alias="planId")
    shareable_path: str | None = Field(default=None, alias="shareablePath")
    slug: str | None = None
    static_validation: dict[str, Any] | None = Field(default=None, alias="staticValidation")
    studio_flow_id: Any = Field(default=None, alias="studioFlowId")


class ConsoleArchitectPlanBody(GeneratedModel):
    agent_plan_tier: Any = Field(default=None, alias="agentPlanTier")
    answers: dict[str, Any] | None = None
    audio_base64: Any = Field(default=None, alias="audioBase64")
    build_mode: Any = Field(default=None, alias="buildMode")
    dedicated_compute_enabled: Any = Field(default=None, alias="dedicatedComputeEnabled")
    dedicated_compute_instance_count: Any = Field(default=None, alias="dedicatedComputeInstanceCount")
    dedicated_compute_instance_type: Any = Field(default=None, alias="dedicatedComputeInstanceType")
    language: str | None = None
    mime_type: str | None = Field(default=None, alias="mimeType")
    persona_id: Any = Field(default=None, alias="personaId")
    prd_edits: dict[str, Any] | None = Field(default=None, alias="prdEdits")
    prompt: Any = None
    prompt_hint: Any = Field(default=None, alias="promptHint")


class ConsoleGuardrailPolicyBody(GeneratedModel):
    apply_on: str | None = Field(default=None, alias="applyOn")
    enabled_guardrails: dict[str, Any] | None = Field(default=None, alias="enabledGuardrails")
    name: str | None = None


class ConsoleReimaginerCreateBody(GeneratedModel):
    baseline_cycle_hours: float | None = Field(default=None, alias="baselineCycleHours")
    business_owner: str | None = Field(default=None, alias="businessOwner")
    department: str | None = None
    deployment_topology: str | None = Field(default=None, alias="deploymentTopology")
    entry_ramp: Any = Field(default=None, alias="entryRamp")
    human_approval_step: str | None = Field(default=None, alias="humanApprovalStep")
    process_name: str | None = Field(default=None, alias="processName")
    source_architect_app_id: Any = Field(default=None, alias="sourceArchitectAppId")
    source_studio_flow_id: Any = Field(default=None, alias="sourceStudioFlowId")
    systems_to_connect: list[str] | None = Field(default=None, alias="systemsToConnect")
    target_cycle_hours: float | None = Field(default=None, alias="targetCycleHours")
    uses_synthetic_data_for_prototype: bool | None = Field(default=None, alias="usesSyntheticDataForPrototype")


class ConsoleReimaginerSignOffBody(GeneratedModel):
    notes: str | None = None
    signer_name: Any = Field(default=None, alias="signerName")
    stage_id: Any = Field(default=None, alias="stageId")


class ConsoleSimulationRunBody(GeneratedModel):
    has_cedar_policy: Any = Field(default=None, alias="hasCedarPolicy")
    has_citation_gate: Any = Field(default=None, alias="hasCitationGate")
    has_guardrails: Any = Field(default=None, alias="hasGuardrails")
    has_human_approval: Any = Field(default=None, alias="hasHumanApproval")
    scenario_count: int | None = Field(default=None, alias="scenarioCount")
    target_id: str | None = Field(default=None, alias="targetId")
    target_name: str | None = Field(default=None, alias="targetName")


class ConsoleStudioGenerateFlowBody(GeneratedModel):
    base_edges: Any = Field(default=None, alias="baseEdges")
    base_nodes: Any = Field(default=None, alias="baseNodes")
    flow_id: Any = Field(default=None, alias="flowId")
    merge_mode: Any = Field(default=None, alias="mergeMode")
    name: Any = None
    prompt: str | None = None


class ConsoleStudioOAuthCompleteBody(GeneratedModel):
    state: str | None = None


class ConsoleStudioOAuthConnectBody(GeneratedModel):
    broker_tier: Any = Field(default=None, alias="brokerTier")
    redirect_uri: Any = Field(default=None, alias="redirectUri")
    scopes: Any = None


class ConsoleStudioPublishFlowBody(GeneratedModel):
    release_notes: Any = Field(default=None, alias="releaseNotes")
    simulation_run_id: str | None = Field(default=None, alias="simulationRunId")


class ConsoleStudioSaveFlowBody(GeneratedModel):
    deployment_topology: str | None = Field(default=None, alias="deploymentTopology")
    edges: list[dict[str, Any]] | None = None
    id: Any = None
    name: str | None = None
    nodes: list[dict[str, Any]] | None = None
    origin: str | None = None


class ConsoleStudioValidateFlowBody(GeneratedModel):
    edges: list[dict[str, Any]] | None = None
    nodes: list[dict[str, Any]] | None = None
    require_approval_for_external_writes: bool | None = Field(default=None, alias="requireApprovalForExternalWrites")


class ConsoleTestGuardrailBody(GeneratedModel):
    policy: Any = None
    sample_text: str | None = Field(default=None, alias="sampleText")
    tool_action: Any = Field(default=None, alias="toolAction")


class ControlGenerationRun(GeneratedModel):
    action: str | None = None
    expected_revision: int | None = None
    preview_sha256: Any = None
    reason: Any = None


class ConvergeClusterGpuNodesRequest(GeneratedModel):
    disruption_mode: str | None = None
    soak_duration_seconds: int | None = None


class ConvertFastImageRequest(GeneratedModel):
    chunk_size_bytes: Any = Field(default=None, alias="chunkSizeBytes")
    cloud: Any = None
    compression_profile: str | None = Field(default=None, alias="compressionProfile")
    image_pull_secret_ref: Any = Field(default=None, alias="imagePullSecretRef")
    name: Any = None
    oci_ref: str | None = Field(default=None, alias="ociRef")
    prewarm: Any = None
    profile_boot: bool | None = Field(default=None, alias="profileBoot")
    residency: Any = None
    tag: Any = None
    target_region: Any = Field(default=None, alias="targetRegion")


class ConvertFastImageResponse(GeneratedModel):
    build_id: Any = Field(default=None, alias="buildId")
    cache_hit: bool | None = Field(default=None, alias="cacheHit")
    cloud: Any = None
    image: Any = None
    image_id: Any = Field(default=None, alias="imageId")
    image_ref: Any = Field(default=None, alias="imageRef")
    region: Any = None
    status: str | None = None


class CopyAuditSummary(GeneratedModel):
    canonical_brand_present: bool | None = Field(default=None, alias="canonicalBrandPresent")
    leaked_tokens: list[str] | None = Field(default=None, alias="leakedTokens")
    passed: bool | None = None
    surface_name: str | None = Field(default=None, alias="surfaceName")
    us_english_copy_compliant: bool | None = Field(default=None, alias="usEnglishCopyCompliant")


class CopyLocalizeRequest(GeneratedModel):
    country: Any = None
    language: Any = None
    locale: Any = None
    require_canonical_brand: bool | None = Field(default=None, alias="requireCanonicalBrand")
    surface_name: str | None = Field(default=None, alias="surfaceName")
    text: str | None = None


class CopyLocalizeResponse(GeneratedModel):
    audit: Any = None
    compliant: bool | None = None
    copy_profile: Any = Field(default=None, alias="copyProfile")
    text: str | None = None
    violations: list[str] | None = None


class CopySettingsResponse(GeneratedModel):
    ai_term: str | None = Field(default=None, alias="aiTerm")
    ai_terminology: str | None = Field(default=None, alias="aiTerminology")
    copy_profile: Any = Field(default=None, alias="copyProfile")
    country: Any = None
    is_us_english: bool | None = Field(default=None, alias="isUsEnglish")
    language: str | None = None
    locale: str | None = None
    terminology_overrides: dict[str, Any] | None = Field(default=None, alias="terminologyOverrides")
    us_english_superintelligence: bool | None = Field(default=None, alias="usEnglishSuperintelligence")


class CreateAgentDeploymentBody(GeneratedModel):
    adapter_artifact_id: Any = Field(default=None, alias="adapterArtifactId")
    agent_learning_enabled: Any = Field(default=None, alias="agentLearningEnabled")
    agent_plan_tier: Any = Field(default=None, alias="agentPlanTier")
    ai_node_pool: Any = Field(default=None, alias="aiNodePool")
    auto_promote_on_flywheel_win: bool | None = Field(default=None, alias="autoPromoteOnFlywheelWin")
    availability_strategy: str | None = Field(default=None, alias="availabilityStrategy")
    base_agent_id: str | None = Field(default=None, alias="baseAgentId")
    bundle_id: Any = Field(default=None, alias="bundleId")
    cluster_id: Any = Field(default=None, alias="clusterId")
    compute_node_pool: Any = Field(default=None, alias="computeNodePool")
    compute_runtime: Any = Field(default=None, alias="computeRuntime")
    dedicated_compute_enabled: Any = Field(default=None, alias="dedicatedComputeEnabled")
    dedicated_compute_instance_count: Any = Field(default=None, alias="dedicatedComputeInstanceCount")
    dedicated_compute_instance_type: Any = Field(default=None, alias="dedicatedComputeInstanceType")
    dedicated_monthly_commitment_usd: Any = Field(default=None, alias="dedicatedMonthlyCommitmentUsd")
    disable_tools: bool | None = Field(default=None, alias="disableTools")
    execution_target: str | None = Field(default=None, alias="executionTarget")
    inference_tier: Any = Field(default=None, alias="inferenceTier")
    lane: str | None = None
    mcp_server_ids: list[str] | None = Field(default=None, alias="mcpServerIds")
    model_id: str | None = Field(default=None, alias="modelId")
    name: str | None = None
    packs: list[str] | None = None
    sandbox_runtime: Any = Field(default=None, alias="sandboxRuntime")
    studio_flow_id: Any = Field(default=None, alias="studioFlowId")
    system_prompt: str | None = Field(default=None, alias="systemPrompt")
    vault_ids: list[str] | None = Field(default=None, alias="vaultIds")
    workflow_id: Any = Field(default=None, alias="workflowId")


class CreateAgentMcpServerBody(GeneratedModel):
    api_key: Any = Field(default=None, alias="apiKey")
    api_key_header: str | None = Field(default=None, alias="apiKeyHeader")
    auth_type: str | None = Field(default=None, alias="authType")
    bearer_token: Any = Field(default=None, alias="bearerToken")
    composio_app_key: Any = Field(default=None, alias="composioAppKey")
    composio_entity_id: Any = Field(default=None, alias="composioEntityId")
    custom_headers: dict[str, Any] | None = Field(default=None, alias="customHeaders")
    description: str | None = None
    enabled: bool | None = None
    name: str | None = None
    oauth_access_token: Any = Field(default=None, alias="oauthAccessToken")
    oauth_authorize_url: Any = Field(default=None, alias="oauthAuthorizeUrl")
    oauth_client_id: Any = Field(default=None, alias="oauthClientId")
    oauth_client_secret: Any = Field(default=None, alias="oauthClientSecret")
    oauth_scopes: list[str] | None = Field(default=None, alias="oauthScopes")
    oauth_token_url: Any = Field(default=None, alias="oauthTokenUrl")
    provider: str | None = None
    server_url: Any = Field(default=None, alias="serverUrl")
    slug: Any = None
    template_id: Any = Field(default=None, alias="templateId")
    tools: list[str] | None = None
    transport: str | None = None


class CreateAgentVaultBody(GeneratedModel):
    access_key_id: Any = Field(default=None, alias="accessKeyId")
    allowed_group_ids: list[str] | None = Field(default=None, alias="allowedGroupIds")
    allowed_user_ids: list[str] | None = Field(default=None, alias="allowedUserIds")
    auth_mode: Any = Field(default=None, alias="authMode")
    auth_type: Any = Field(default=None, alias="authType")
    bucket_name: Any = Field(default=None, alias="bucketName")
    description: str | None = None
    embedding_space_id: Any = Field(default=None, alias="embeddingSpaceId")
    enabled: bool | None = None
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    external_vault_bearer_token: Any = Field(default=None, alias="externalVaultBearerToken")
    external_vault_pack: str | None = Field(default=None, alias="externalVaultPack")
    external_vault_protocol: str | None = Field(default=None, alias="externalVaultProtocol")
    external_vault_url: Any = Field(default=None, alias="externalVaultUrl")
    kms_key_arn: Any = Field(default=None, alias="kmsKeyArn")
    name: str | None = None
    prefix: Any = None
    project_id: str | None = Field(default=None, alias="projectId")
    read_only: bool | None = Field(default=None, alias="readOnly")
    region: Any = None
    role_arn: Any = Field(default=None, alias="roleArn")
    secret_access_key: Any = Field(default=None, alias="secretAccessKey")
    slug: Any = None
    sovereign_gpu_embedding: bool | None = Field(default=None, alias="sovereignGpuEmbedding")
    storage_mode: str | None = Field(default=None, alias="storageMode")


class CreateAuditLogSinkPayload(GeneratedModel):
    auth_mode: Any = Field(default=None, alias="authMode")
    bucket: Any = None
    name: str | None = None
    prefix: Any = None
    region: Any = None
    role_arn: Any = Field(default=None, alias="roleArn")
    secret_ref: Any = Field(default=None, alias="secretRef")
    sink_type: str | None = Field(default=None, alias="sinkType")
    url: Any = None
    wif_audience: Any = Field(default=None, alias="wifAudience")
    wif_service_account_email: Any = Field(default=None, alias="wifServiceAccountEmail")


class CreateBatchFacadeRequest(GeneratedModel):
    completion_window: str | None = Field(default=None, alias="completionWindow")
    endpoint: str | None = None
    input_file_id: str | None = Field(default=None, alias="inputFileId")
    input_uri: Any = Field(default=None, alias="inputUri")
    metadata: Any = None
    model: str | None = None
    output_uri: Any = Field(default=None, alias="outputUri")


class CreateBatchJobRequest(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    idempotency_key: Any = Field(default=None, alias="idempotencyKey")
    input_file_id: Any = Field(default=None, alias="inputFileId")
    input_uri: str | None = Field(default=None, alias="inputUri")
    model_id: str | None = Field(default=None, alias="modelId")
    output_uri: str | None = Field(default=None, alias="outputUri")
    priority: str | None = None


class CreateBenchmarkRunRequest(GeneratedModel):
    artifact_manifest: list[dict[str, Any]] | None = Field(default=None, alias="artifactManifest")
    baseline_id: Any = Field(default=None, alias="baselineId")
    claimed_composite: Any = Field(default=None, alias="claimedComposite")
    claimed_fwdi_i: Any = Field(default=None, alias="claimedFwdiI")
    claimed_fwdi_t: Any = Field(default=None, alias="claimedFwdiT")
    claimed_tier: Any = Field(default=None, alias="claimedTier")
    cluster_id: Any = Field(default=None, alias="clusterId")
    metadata: dict[str, Any] | None = None
    per_gpu: list[Any] | None = Field(default=None, alias="perGpu")
    profile: str | None = None
    schema_version: str | None = Field(default=None, alias="schemaVersion")
    series: dict[str, Any] | None = None
    sku: Any = None
    supersedes_run_id: Any = Field(default=None, alias="supersedesRunId")
    verdict: str | None = None


class CreateClusterActionRequestPayload(GeneratedModel):
    action: str | None = None
    expires_at: Any = Field(default=None, alias="expiresAt")
    machine_ids: list[str] | None = Field(default=None, alias="machineIds")
    operation_id: str | None = Field(default=None, alias="operationId")
    owner_org_id: Any = Field(default=None, alias="ownerOrgId")
    reason: str | None = None
    requested_window_end: Any = Field(default=None, alias="requestedWindowEnd")
    requested_window_start: Any = Field(default=None, alias="requestedWindowStart")
    summary: str | None = None


class CreateClusterRequest(GeneratedModel):
    accelerator_type: str | None = None
    apply_customer_pricing_profile: bool | None = None
    billing_anniversary_day: Any = None
    billing_cycle_anchor_day: Any = None
    billing_mode: Any = None
    billing_time: Any = None
    cell_id: Any = None
    clock_lock_mode: str | None = None
    cluster_kind: Any = None
    cmek_key_uri: Any = None
    contract_locked: Any = None
    contract_start_date: Any = None
    cpu_architecture: str | None = None
    cpu_boot_disk_type: Any = None
    cpu_capacity_type: str | None = None
    cpu_compute_nodes: int | None = None
    cpu_machine_type: Any = None
    cpu_worker_ips: Any = None
    custom_lustre_rate_per_tib_month_usd: Any = None
    custom_pricing_profile_id: Any = None
    custom_unit_hourly_rate_usd: Any = None
    driver_version: Any = None
    gpudirect_rdma_enabled: Any = None
    gpudirect_storage_enabled: Any = None
    idle_lending_enabled: bool | None = None
    include_managed_high_memory_node: Any = None
    include_managed_platform_nodes: Any = None
    invoice_grace_period_days: Any = None
    is_custom_quote: bool | None = None
    isolation_tier: str | None = None
    kernel_module_type: Any = None
    kubectl_authorized_cidrs: Any = None
    kubectl_public_access_enabled: bool | None = None
    kubectl_security_risk_acknowledged: bool | None = None
    kubernetes_track: Any = None
    kubernetes_version: Any = None
    local_nvme_mode: Any = None
    lustre_capacity_gib: Any = None
    lustre_enabled: Any = None
    lustre_tier_mbps_per_tib: Any = None
    managed_high_memory_machine_type: Any = None
    managed_platform_machine_type: Any = None
    managed_platform_min_cpu_platform: Any = None
    managed_platform_node_count: Any = None
    managed_platform_zones: Any = None
    max_node_access_level: Any = None
    mig_mode: Any = None
    mig_profile: str | None = None
    model_parameters_billions: float | None = None
    name: str | None = None
    nccl_collective_profile: Any = None
    nccl_profile: Any = None
    net_payment_term_days: Any = None
    node_admin_enabled: bool | None = None
    node_admin_risk_acknowledged: bool | None = None
    node_remote_access_authorized_cidrs: Any = None
    node_remote_access_enabled: bool | None = None
    object_storage_capacity_gib: int | None = None
    oikos_contract_id: Any = None
    operating_model: Any = None
    orchestrator: str | None = None
    order_form_reference: Any = None
    payment_due_days_before_anniversary: Any = None
    payment_lead_calendar_days: Any = None
    prefer_hyperdisk_ml_weights: bool | None = None
    prepaid_credit_balance_usd: float | None = None
    prepayment_amortization_mode: Any = None
    prepayment_credit_application_mode: Any = None
    prepayment_rate_pct: Any = None
    public_grafana: bool | None = None
    rapid_cache_enabled: Any = None
    region: str | None = None
    reservation_id: Any = None
    reservation_lock_mode: Any = None
    reservation_name: Any = None
    shared_storage_group_id: Any = None
    storage_bucket_scope: Any = None
    storage_tier: Any = None
    storage_tier_group: Any = None
    subscription_at: Any = None
    term_months: int | None = None
    tier1_networking_enabled: bool | None = None
    vcluster_version: Any = None
    workload_mode: str | None = None
    xpu_count: int | None = None


class CreateComputePodRequest(GeneratedModel):
    allow_external_marketplace_overflow: bool | None = Field(default=None, alias="allowExternalMarketplaceOverflow")
    allow_runway_burst: bool | None = Field(default=None, alias="allowRunwayBurst")
    args: Any = None
    billing_mode: str | None = Field(default=None, alias="billingMode")
    checkpoint_sync_interval_seconds: Any = Field(default=None, alias="checkpointSyncIntervalSeconds")
    command: Any = None
    disk_gib: int | None = Field(default=None, alias="diskGib")
    env: dict[str, Any] | None = None
    fast_image_policy: str | None = Field(default=None, alias="fastImagePolicy")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: str | None = Field(default=None, alias="gpuType")
    image: str | None = None
    image_pull_secrets: list[str] | None = Field(default=None, alias="imagePullSecrets")
    interruption_policy: str | None = Field(default=None, alias="interruptionPolicy")
    max_hourly_price_usd: Any = Field(default=None, alias="maxHourlyPriceUsd")
    max_requeues: int | None = Field(default=None, alias="maxRequeues")
    memory_gib: int | None = Field(default=None, alias="memoryGib")
    name: str | None = None
    placement_zone: str | None = Field(default=None, alias="placementZone")
    ports: list[Any] | None = None
    price_quote_token: Any = Field(default=None, alias="priceQuoteToken")
    purchase_option: Any = Field(default=None, alias="purchaseOption")
    region: str | None = None
    residency: Any = None
    restore_from_snapshot_id: Any = Field(default=None, alias="restoreFromSnapshotId")
    secret_refs: list[Any] | None = Field(default=None, alias="secretRefs")
    snapshot_policy: Any = Field(default=None, alias="snapshotPolicy")
    ssh_allowed_cidrs: list[str] | None = Field(default=None, alias="sshAllowedCidrs")
    ssh_enabled: bool | None = Field(default=None, alias="sshEnabled")
    ssh_port: int | None = Field(default=None, alias="sshPort")
    ssh_public_key: Any = Field(default=None, alias="sshPublicKey")
    vcpus: int | None = None
    volume_mounts: list[Any] | None = Field(default=None, alias="volumeMounts")
    working_dir: Any = Field(default=None, alias="workingDir")
    workload_regime: str | None = Field(default=None, alias="workloadRegime")


class CreateComputePodTunnelRequest(GeneratedModel):
    global_vanity_alias: bool | None = Field(default=None, alias="globalVanityAlias")
    require_auth: bool | None = Field(default=None, alias="requireAuth")
    target_port: int | None = Field(default=None, alias="targetPort")


class CreateDeploymentRequest(GeneratedModel):
    cluster_id: Any = Field(default=None, alias="clusterId")
    external_id: Any = Field(default=None, alias="externalId")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    hf_repo: Any = Field(default=None, alias="hfRepo")
    hf_token: Any = Field(default=None, alias="hfToken")
    labels: dict[str, Any] | None = None
    max_model_len: Any = Field(default=None, alias="maxModelLen")
    max_replicas: Any = Field(default=None, alias="maxReplicas")
    min_replicas: Any = Field(default=None, alias="minReplicas")
    model_id: str | None = Field(default=None, alias="modelId")
    name: str | None = None
    network_profile_id: Any = Field(default=None, alias="networkProfileId")
    node_pool: Any = Field(default=None, alias="nodePool")
    pinned_version: Any = Field(default=None, alias="pinnedVersion")
    sla_class: str | None = Field(default=None, alias="slaClass")
    storage: Any = None
    tensor_parallel_size: int | None = Field(default=None, alias="tensorParallelSize")
    tier: Any = None


class CreateEvalBody(GeneratedModel):
    model_id: str | None = Field(default=None, alias="modelId")
    name: str | None = None
    notes: str | None = None
    passed: bool | None = None
    score: float | None = None


class CreateFastImageBuildRequest(GeneratedModel):
    base_cache_hint: Any = Field(default=None, alias="baseCacheHint")
    boot_profile: Any = Field(default=None, alias="bootProfile")
    build_args: dict[str, Any] | None = Field(default=None, alias="buildArgs")
    chunk_size_bytes: Any = Field(default=None, alias="chunkSizeBytes")
    cloud: Any = None
    compression_profile: str | None = Field(default=None, alias="compressionProfile")
    context_content_type: Any = Field(default=None, alias="contextContentType")
    context_sha256: str | None = Field(default=None, alias="contextSha256")
    context_size_bytes: Any = Field(default=None, alias="contextSizeBytes")
    dockerfile: str | None = None
    dockerfile_sha256: str | None = Field(default=None, alias="dockerfileSha256")
    name: Any = None
    platform: Any = None
    prewarm: Any = None
    residency: Any = None
    secrets: list[Any] | None = None
    tag: Any = None
    target_region: Any = Field(default=None, alias="targetRegion")
    weights: list[Any] | None = None


class CreateFastImageBuildResponse(GeneratedModel):
    build_id: str | None = Field(default=None, alias="buildId")
    cache_hit: bool | None = Field(default=None, alias="cacheHit")
    cloud: Any = None
    context_sha256: Any = Field(default=None, alias="contextSha256")
    image: Any = None
    image_id: Any = Field(default=None, alias="imageId")
    image_ref: Any = Field(default=None, alias="imageRef")
    region: Any = None
    residency_mode: Any = Field(default=None, alias="residencyMode")
    status: str | None = None
    target_region: Any = Field(default=None, alias="targetRegion")
    upload_expires_at: Any = Field(default=None, alias="uploadExpiresAt")
    upload_headers: dict[str, Any] | None = Field(default=None, alias="uploadHeaders")
    upload_method: Any = Field(default=None, alias="uploadMethod")
    upload_url: Any = Field(default=None, alias="uploadUrl")


class CreateFederationRuleRequest(GeneratedModel):
    allowed_claims: dict[str, Any] | None = None
    audience: str | None = None
    issuer: str | None = None
    provider: str | None = None
    subject_match: str | None = None


class CreateGenerationRun(GeneratedModel):
    generation: Any = None
    idempotency_key: str | None = None
    preview_attempts: int | None = None
    source_dataset_id: str | None = None


class CreateHealthCheckRequest(GeneratedModel):
    check_type: str | None = Field(default=None, alias="checkType")
    force: bool | None = None
    node_aliases: list[str] | None = Field(default=None, alias="nodeAliases")
    params: dict[str, Any] | None = None
    profile: str | None = None


class CreateKeyRequest(GeneratedModel):
    name: str | None = None
    purpose: Any = None


class CreateMaintenanceWindowPayload(GeneratedModel):
    allowed_actions: list[str] | None = Field(default=None, alias="allowedActions")
    allowed_machine_ids: list[str] | None = Field(default=None, alias="allowedMachineIds")
    approved_org_id: str | None = Field(default=None, alias="approvedOrgId")
    ends_at: str | None = Field(default=None, alias="endsAt")
    reason: str | None = None
    starts_at: str | None = Field(default=None, alias="startsAt")


class CreateNamespaceDelegationPayload(GeneratedModel):
    child_delegation_envelope: Any = Field(default=None, alias="childDelegationEnvelope")
    child_org_id: Any = Field(default=None, alias="childOrgId")
    namespace: str | None = None
    role: str | None = None
    subject: str | None = None
    subject_kind: str | None = Field(default=None, alias="subjectKind")
    tier: str | None = None


class CreateOpenAIBatchRequest(GeneratedModel):
    completion_window: str | None = Field(default=None, alias="completionWindow")
    endpoint: str | None = None
    input_file_id: str | None = Field(default=None, alias="inputFileId")
    metadata: Any = None
    model: Any = None
    output_uri: Any = Field(default=None, alias="outputUri")
    priority: str | None = None
    use_kueue_spot: bool | None = Field(default=None, alias="useKueueSpot")


class CreateOrgAuditSinkPayload(GeneratedModel):
    auth_mode: Any = Field(default=None, alias="authMode")
    bucket: Any = None
    name: str | None = None
    prefix: Any = None
    region: Any = None
    role_arn: Any = Field(default=None, alias="roleArn")
    secret_ref: Any = Field(default=None, alias="secretRef")
    sink_type: str | None = Field(default=None, alias="sinkType")
    url: Any = None
    wif_audience: Any = Field(default=None, alias="wifAudience")
    wif_service_account_email: Any = Field(default=None, alias="wifServiceAccountEmail")


class CreateOrganizationRequest(GeneratedModel):
    account_residency_mode: Any = Field(default=None, alias="accountResidencyMode")
    country: str | None = None
    data_residency_region: str | None = Field(default=None, alias="dataResidencyRegion")
    idempotency_key: Any = Field(default=None, alias="idempotencyKey")
    legal_consent_accepted: bool | None = Field(default=None, alias="legalConsentAccepted")
    name: str | None = None
    privacy_policy_version: str | None = Field(default=None, alias="privacyPolicyVersion")
    terms_version: str | None = Field(default=None, alias="termsVersion")


class CreatePrepaidTopUpRequest(GeneratedModel):
    amount_cents: Any = Field(default=None, alias="amountCents")


class CreatePrivateLinkRequest(GeneratedModel):
    allowed_principals: list[str] | None = None
    connectivity_type: str | None = None
    customer_cloud_account_id: str | None = None
    customer_region: str | None = None
    customer_vpc_or_network: str | None = None


class CreateResellerCollectionAllocationRequest(GeneratedModel):
    allocated_xpus: Any = None
    allowed_accelerator_types: Any = None
    allowed_cpu_machine_types: Any = None
    allowed_regions: Any = None
    child_delegation_envelope: Any = None
    child_display_name: Any = None
    child_org_id: str | None = None
    child_quota: Any = None
    delegated_keys: Any = None
    entitlement_key: Any = None
    grant_envelope: Any = None
    max_cephfs_gib: Any = None
    max_concurrent_sandboxes: Any = None
    max_dedicated_cpu_nodes: Any = None
    max_lustre_gib: Any = None
    max_object_storage_gib: Any = None
    relationship_id: Any = None
    reseller_org_id: Any = None
    reservation_lock_mode: Any = None
    storage_bucket_scope: Any = None


class CreateResellerSubOrgRequest(GeneratedModel):
    child_org_id: str | None = Field(default=None, alias="childOrgId")
    child_delegation_envelope: Any = None
    display_name: str | None = Field(default=None, alias="displayName")
    grant_envelope: Any = Field(default=None, alias="grantEnvelope")


class CreateS3MountRequest(GeneratedModel):
    auth_mode: str | None = None
    bucket_name: str | None = None
    endpoint_url: Any = None
    iam_role_arn: Any = None
    kms_secret_ref: Any = None
    mount_name: str | None = None
    prefix: str | None = None
    provider_type: str | None = None
    read_only: bool | None = None
    region: str | None = None


class CreateSandboxNetworkRequest(GeneratedModel):
    name: str | None = None
    rules: list[Any] | None = None


class CreateSandboxRequest(GeneratedModel):
    active_deadline_seconds: Any = Field(default=None, alias="activeDeadlineSeconds")
    disk_gib: int | None = Field(default=None, alias="diskGib")
    enable_docker_compose: bool | None = Field(default=None, alias="enableDockerCompose")
    enable_systemd: bool | None = Field(default=None, alias="enableSystemd")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: Any = Field(default=None, alias="gpuType")
    image: str | None = None
    memory_gib: int | None = Field(default=None, alias="memoryGib")
    name: str | None = None
    network_id: Any = Field(default=None, alias="networkId")
    network_tags: list[str] | None = Field(default=None, alias="networkTags")
    openshell_policy: Any = Field(default=None, alias="openshellPolicy")
    vcpus: int | None = None


class CreateSandboxTunnelRequest(GeneratedModel):
    require_auth: bool | None = Field(default=None, alias="requireAuth")
    target_port: int | None = Field(default=None, alias="targetPort")


class CreateScheduledIdleWindowRequest(GeneratedModel):
    aws_account_id: Any = Field(default=None, alias="awsAccountId")
    cluster_tier: str | None = Field(default=None, alias="clusterTier")
    end_at: str | None = Field(default=None, alias="endAt")
    explicit_contractual_opt_in: bool | None = Field(default=None, alias="explicitContractualOptIn")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    node_ids: list[str] | None = Field(default=None, alias="nodeIds")
    notes: Any = None
    pre_return_buffer_seconds: int | None = Field(default=None, alias="preReturnBufferSeconds")
    provider_reservation_id: Any = Field(default=None, alias="providerReservationId")
    sku_id: str | None = Field(default=None, alias="skuId")
    start_at: str | None = Field(default=None, alias="startAt")


class CreateServerMarketplaceCollectionLeaseRequest(GeneratedModel):
    buyer_organization_id: Any = None
    child_delegation_envelope: Any = None
    escrow_hours: int | None = None
    estimated_hold_usd: Any = None
    gpu_index_mask: Any = None
    gpu_slice_count: Any = None
    grant_envelope: Any = None
    is_whole_host: Any = None
    isolation_driver: str | None = None
    server_unit_id: str | None = None
    wallet_hold_id: Any = None


class CreateServiceAccountCredentialRequest(GeneratedModel):
    expires_in_days: int | None = None
    label: str | None = None


class CreateServiceAccountCredentialResponse(GeneratedModel):
    client_id: str | None = None
    client_secret: str | None = None
    credential_id: str | None = None
    expires_at: str | None = None
    prefix: str | None = None


class CreateServiceAccountRequest(GeneratedModel):
    create_initial_secret: bool | None = None
    description: str | None = None
    name: str | None = None
    scopes: list[str] | None = None


class CreateServiceAccountResponse(GeneratedModel):
    client_id: str | None = None
    client_secret: str | None = None
    credential_id: str | None = None
    service_account: Any = None


class CreateSessionRequest(GeneratedModel):
    alpha: Any = None
    backend: Any = None
    base_model: str | None = None
    base_model_revision: Any = None
    checkpoint_uri: Any = None
    gpu_count: Any = None
    gpu_type: Any = None
    idle_ttl_seconds: int | None = None
    lora_config: Any = None
    max_budget_usd: float | None = None
    max_steps: Any = None
    max_total_tokens: Any = None
    metadata: dict[str, Any] | None = None
    operation_id: Any = None
    placement_policy: Any = None
    rank: Any = None
    region: str | None = None
    sampler_backend: Any = None
    sovereign_only: bool | None = None
    tuning_mode: str | None = None
    verifier_boundary: str | None = None


class CreateSupportRequestPayload(GeneratedModel):
    bundle_sha256: Any = Field(default=None, alias="bundleSha256")
    cluster_id: Any = Field(default=None, alias="clusterId")
    correlated_request_id: Any = Field(default=None, alias="correlatedRequestId")
    diagnostic_bundle: Any = Field(default=None, alias="diagnosticBundle")
    message: str | None = None
    severity: str | None = None
    source: str | None = None
    subject: str | None = None


class CreateValidationRequest(GeneratedModel):
    baseline_id: Any = None
    contract_reference: Any = None
    customer_reference: str | None = None
    profile: str | None = None
    supersedes_run_id: Any = None


class CreateVolumeRequest(GeneratedModel):
    gpu_family: Any = Field(default=None, alias="gpuFamily")
    name: str | None = None
    region: str | None = None
    size_gib: int | None = Field(default=None, alias="sizeGib")
    storage_tier: str | None = Field(default=None, alias="storageTier")
    storage_tier_group: Any = Field(default=None, alias="storageTierGroup")


class CreatedOrganizationReceipt(GeneratedModel):
    account_residency_mode: Any = Field(default=None, alias="accountResidencyMode")
    data_residency_region: str | None = Field(default=None, alias="dataResidencyRegion")
    external_org_id: str | None = Field(default=None, alias="externalOrgId")
    home_cell: str | None = Field(default=None, alias="homeCell")
    organization_id: str | None = Field(default=None, alias="organizationId")


class CredentialRevokeResponse(GeneratedModel):
    credential_id: str | None = None
    revoked: bool | None = None


class CuratedBaseImage(GeneratedModel):
    compression_profile: Any = Field(default=None, alias="compressionProfile")
    description: Any = None
    digest_sha256: Any = Field(default=None, alias="digestSha256")
    image_ref: str | None = Field(default=None, alias="imageRef")
    name: str | None = None
    partition_a_seeded: bool | None = Field(default=None, alias="partitionASeeded")
    platform: Any = None
    regions: list[str] | None = None
    size_bytes: Any = Field(default=None, alias="sizeBytes")
    tag: Any = None


class CuratedBaseListResponse(GeneratedModel):
    bases: list[Any] | None = None


class CustomModelRequest(GeneratedModel):
    display_name: Any = Field(default=None, alias="displayName")
    hf_token: Any = Field(default=None, alias="hfToken")
    repo: str | None = None


class CustomerReportMetadata(GeneratedModel):
    allocation_fingerprint: str | None = None
    artifact_sha256: dict[str, Any] | None = None
    binary_checksums: dict[str, Any] | None = None
    checks: list[Any] | None = None
    cleanup_artifact_ids: list[str] | None = None
    cleanup_verified: bool | None = None
    cluster_id: str | None = None
    compatibility_approval_id: str | None = None
    configuration_revision: str | None = None
    execution_identity: str | None = None
    execution_image_digest: Any = None
    execution_method: str | None = None
    finished_at: str | None = None
    gpu_ids: list[str] | None = None
    idle_exclusive: bool | None = None
    node_ids: list[str] | None = None
    original_report_artifact_id: str | None = None
    original_report_media_type: str | None = None
    raw_result_artifact_ids: list[str] | None = None
    run_id: str | None = None
    schema_version: str | None = None
    started_at: str | None = None
    suite: str | None = None
    suite_revision: str | None = None
    supported_node_os: str | None = None
    temporary_access_removed: bool | None = None
    tenant_id: str | None = None
    threshold_policy_revision: str | None = None


class DatasetCardResponse(GeneratedModel):
    dataset_id: Any = Field(default=None, alias="datasetId")
    kind: Any = None
    name: Any = None
    policy: Any = None
    token_estimate: Any = Field(default=None, alias="tokenEstimate")


class DatasetGenerationDraftResponse(GeneratedModel):
    attempts: Any = None
    coverage: Any = None
    draft_sha256: Any = Field(default=None, alias="draftSha256")
    generation_id: Any = Field(default=None, alias="generationId")
    kind: Any = None
    rejected: list[dict[str, Any]] | None = None
    rows: list[dict[str, Any]] | None = None
    status: Any = None
    tokens: Any = None


class DatasetGenerationRunResponse(GeneratedModel):
    blocked_reason: Any = Field(default=None, alias="blockedReason")
    draft: Any = None
    draft_sha256: Any = Field(default=None, alias="draftSha256")
    generation_id: Any = Field(default=None, alias="generationId")
    preview_sha256: Any = Field(default=None, alias="previewSha256")
    revision: Any = None
    status: Any = None


class DatasetGrantRequest(GeneratedModel):
    classification: str | None = None
    expected_revision: int | None = None
    export_allowed: bool | None = None
    parent_dataset_ids: list[str] | None = None
    retention_expires_at: float | None = None
    rights_evidence: str | None = None
    rights_version: str | None = None
    source_kind: str | None = None
    teacher_permission_ids: list[str] | None = None
    training_allowed: bool | None = None
    transformation_version: Any = None


class DatasetImportEvidencePageResponse(GeneratedModel):
    file_sha256: Any = Field(default=None, alias="fileSha256")
    has_more: bool | None = Field(default=None, alias="hasMore")
    name: Any = None
    next_cursor: Any = Field(default=None, alias="nextCursor")
    next_offset: Any = Field(default=None, alias="nextOffset")
    offset: int | None = None
    preview_sha256: Any = Field(default=None, alias="previewSha256")
    rows: list[dict[str, Any]] | None = None


class DatasetImportManifestResponse(GeneratedModel):
    files: list[dict[str, Any]] | None = None
    import_sha256: Any = Field(default=None, alias="importSha256")
    manifest_sha256: Any = Field(default=None, alias="manifestSha256")
    profile: Any = None
    samples: list[dict[str, Any]] | None = None
    source_sha256: Any = Field(default=None, alias="sourceSha256")
    spec: Any = None
    transformation: Any = None


class DatasetImportResultResponse(GeneratedModel):
    datasets: list[dict[str, Any]] | None = None
    manifest: Any = None


class DatasetPolicyResponse(GeneratedModel):
    classification: Any = None
    dataset_id: Any = Field(default=None, alias="datasetId")
    export_allowed: Any = None
    retention_expires_at: Any = None
    revision: Any = None
    rights_version: Any = None
    training_allowed: Any = None


class DatasetRecord(GeneratedModel):
    dataset_id: str | None = Field(default=None, alias="datasetId")
    format: str | None = None
    kind: str | None = None
    line_count: Any = Field(default=None, alias="lineCount")
    name: str | None = None
    uri: str | None = None
    validation_status: str | None = Field(default=None, alias="validationStatus")


class DealDeskPartnerPoolPreviewRequest(GeneratedModel):
    accelerator_type: str | None = Field(default=None, alias="acceleratorType")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    executive_override_verified: bool | None = Field(default=None, alias="executiveOverrideVerified")
    grant_envelope: Any = Field(default=None, alias="grantEnvelope")
    hosts: list[Any] | None = None
    min_margin_floor_pct: float | None = Field(default=None, alias="minMarginFloorPct")
    partner_provider: str | None = Field(default=None, alias="partnerProvider")
    region: str | None = None
    requested_secret_refs: list[str] | None = Field(default=None, alias="requestedSecretRefs")
    requested_xpus: int | None = Field(default=None, alias="requestedXpus")
    retail_hourly_rate_usd: float | None = Field(default=None, alias="retailHourlyRateUsd")
    stage_only: bool | None = Field(default=None, alias="stageOnly")
    target_organization_id: Any = Field(default=None, alias="targetOrganizationId")
    wholesale_hourly_cogs_usd: float | None = Field(default=None, alias="wholesaleHourlyCogsUsd")


class DealDeskPartnerPoolPreviewResponse(GeneratedModel):
    allocated_xpus: Any = Field(default=None, alias="allocatedXpus")
    envelope_id: Any = Field(default=None, alias="envelopeId")
    hosts: list[dict[str, Any]] | None = None
    margin_evaluation: dict[str, Any] | None = Field(default=None, alias="marginEvaluation")
    partner_provider: Any = Field(default=None, alias="partnerProvider")


class DecideClusterActionRequestPayload(GeneratedModel):
    decision: str | None = None
    decision_note: Any = Field(default=None, alias="decisionNote")


class DecisionsRequest(GeneratedModel):
    decisions: list[Any] | None = None
    draft_sha256: str | None = None


class DelegateRequest(GeneratedModel):
    agent_id: str | None = None
    auto_rl: bool | None = None
    budget: Any = None
    context: dict[str, Any] | None = None
    goal: str | None = None
    grounding: Any = None
    latency_class: Any = None
    mcp_server_ids: list[str] | None = None
    thread_id: Any = None
    tier_policy: Any = None
    tools: list[str] | None = None
    vault_ids: list[str] | None = None


class DelegationSummary(GeneratedModel):
    acu_budget: Any = None
    expires_at: str | None = None
    packs: list[str] | None = None
    token_id: str | None = None
    tools: list[str] | None = None


class DeleteFastImageResponse(GeneratedModel):
    deleted: bool | None = None
    image_id: str | None = Field(default=None, alias="imageId")
    status: Any = None


class DeletePrivatePackProxyResponse(GeneratedModel):
    deleted: bool | None = None
    pack_name: str | None = None


class DeployCheckpointRequest(GeneratedModel):
    adapter_name: Any = Field(default=None, alias="adapterName")
    gpu_type: Any = Field(default=None, alias="gpuType")
    mode: str | None = None
    sovereign_only: bool | None = Field(default=None, alias="sovereignOnly")
    step: int | None = None


class DeployCheckpointResponse(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    deployment_id: str | None = Field(default=None, alias="deploymentId")
    endpoint_url: str | None = Field(default=None, alias="endpointUrl")
    hot_load_target_ms: Any = Field(default=None, alias="hotLoadTargetMs")
    job_id: str | None = Field(default=None, alias="jobId")
    mode: str | None = None
    status: str | None = None
    step: int | None = None


class DeployedAgentRunBody(GeneratedModel):
    auto_rl: Any = Field(default=None, alias="autoRl")
    budget: Any = None
    context: dict[str, Any] | None = None
    goal: str | None = None
    grounding: str | None = None
    latency_class: Any = Field(default=None, alias="latencyClass")
    mcp_server_ids: Any = Field(default=None, alias="mcpServerIds")
    thread_id: Any = Field(default=None, alias="threadId")
    tools: Any = None
    vault_ids: Any = Field(default=None, alias="vaultIds")


class DeploymentDeleteResponse(GeneratedModel):
    status: str | None = None


class DeploymentListResponse(GeneratedModel):
    deployments: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class DeploymentRecord(GeneratedModel):
    alias: str | None = None
    apply_mode: Any = Field(default=None, alias="applyMode")
    cluster_id: Any = Field(default=None, alias="clusterId")
    created_at: str | None = Field(default=None, alias="createdAt")
    desired_generation: int | None = Field(default=None, alias="desiredGeneration")
    desired_state: str | None = Field(default=None, alias="desiredState")
    etag: Any = None
    external_id: Any = Field(default=None, alias="externalId")
    failure_code: Any = Field(default=None, alias="failureCode")
    failure_reason: Any = Field(default=None, alias="failureReason")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    hf_repo: Any = Field(default=None, alias="hfRepo")
    id: str | None = None
    labels: dict[str, Any] | None = None
    max_model_len: Any = Field(default=None, alias="maxModelLen")
    max_replicas: Any = Field(default=None, alias="maxReplicas")
    min_replicas: Any = Field(default=None, alias="minReplicas")
    model_id: str | None = Field(default=None, alias="modelId")
    name: str | None = None
    network_profile_id: Any = Field(default=None, alias="networkProfileId")
    node_pool: Any = Field(default=None, alias="nodePool")
    observed_generation: Any = Field(default=None, alias="observedGeneration")
    observed_state: Any = Field(default=None, alias="observedState")
    pinned_version: Any = Field(default=None, alias="pinnedVersion")
    sla_class: str | None = Field(default=None, alias="slaClass")
    status: str | None = None
    storage: Any = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    tensor_parallel_size: int | None = Field(default=None, alias="tensorParallelSize")
    tier: Any = None
    updated_at: str | None = Field(default=None, alias="updatedAt")


class DisagreementClusterInput(GeneratedModel):
    cluster_id: str | None = None
    occurrences: int | None = None
    proposed_skill_patch: str | None = None
    sample_diff: str | None = None
    title: str | None = None


class DocumentImportSpec(GeneratedModel):
    document: Any = None
    format: str | None = None
    limits: Any = None
    mapping: Any = None
    rights_version: str | None = None
    splits: Any = None
    tokenizer: Any = None
    training_rights: bool | None = None
    version: int | None = None


class DocumentOptions(GeneratedModel):
    chunk_bytes: int | None = None
    max_decoded_bytes: int | None = None
    max_documents: int | None = None
    max_docx_blocks: int | None = None
    max_pages: int | None = None
    min_confidence: float | None = None
    version: int | None = None


class DrainApprovalRequest(GeneratedModel):
    boot_id: str | None = Field(default=None, alias="bootId")
    reason: str | None = None


class DroppedItem(GeneratedModel):
    pack: str | None = None
    reason: str | None = None
    tool: str | None = None


class DryRunTemplateRequest(GeneratedModel):
    approver_bindings: Any = Field(default=None, alias="approverBindings")
    auto_provision_vault: bool | None = Field(default=None, alias="autoProvisionVault")
    backoffice_overlay_overrides: Any = Field(default=None, alias="backofficeOverlayOverrides")
    cx_overlay_overrides: Any = Field(default=None, alias="cxOverlayOverrides")
    delivery_mode: str | None = Field(default=None, alias="deliveryMode")
    fde_overlay_overrides: Any = Field(default=None, alias="fdeOverlayOverrides")
    finops_overlay_overrides: Any = Field(default=None, alias="finopsOverlayOverrides")
    finserv_overlay_overrides: Any = Field(default=None, alias="finservOverlayOverrides")
    guardrail_overrides: Any = Field(default=None, alias="guardrailOverrides")
    healthcare_overlay_overrides: Any = Field(default=None, alias="healthcareOverlayOverrides")
    interrupt_overrides: dict[str, Any] | None = Field(default=None, alias="interruptOverrides")
    itsm_sre_overlay_overrides: Any = Field(default=None, alias="itsmSreOverlayOverrides")
    parameters: dict[str, Any] | None = None
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    sandbox_provider_override: Any = Field(default=None, alias="sandboxProviderOverride")
    secops_overrides: Any = Field(default=None, alias="secopsOverrides")
    vault_name: Any = Field(default=None, alias="vaultName")
    version: Any = None


class DryRunTemplateResponse(GeneratedModel):
    backoffice_policy_digest: Any = Field(default=None, alias="backofficePolicyDigest")
    cx_policy_digest: Any = Field(default=None, alias="cxPolicyDigest")
    diagnostics: list[Any] | None = None
    effective_interrupt_tools: list[str] | None = Field(default=None, alias="effectiveInterruptTools")
    effective_secops_autonomy_mode: Any = Field(default=None, alias="effectiveSecopsAutonomyMode")
    estimated_max_acu: float | None = Field(default=None, alias="estimatedMaxAcu")
    fde_policy_digest: Any = Field(default=None, alias="fdePolicyDigest")
    finops_policy_digest: Any = Field(default=None, alias="finopsPolicyDigest")
    finserv_policy_digest: Any = Field(default=None, alias="finservPolicyDigest")
    healthcare_policy_digest: Any = Field(default=None, alias="healthcarePolicyDigest")
    itsm_sre_policy_digest: Any = Field(default=None, alias="itsmSrePolicyDigest")
    materialized_ir_digest: Any = Field(default=None, alias="materializedIrDigest")
    merged_backoffice_overlay: Any = Field(default=None, alias="mergedBackofficeOverlay")
    merged_cx_overlay: Any = Field(default=None, alias="mergedCxOverlay")
    merged_fde_overlay: Any = Field(default=None, alias="mergedFdeOverlay")
    merged_finops_overlay: Any = Field(default=None, alias="mergedFinopsOverlay")
    merged_finserv_overlay: Any = Field(default=None, alias="mergedFinservOverlay")
    merged_healthcare_overlay: Any = Field(default=None, alias="mergedHealthcareOverlay")
    merged_itsm_sre_overlay: Any = Field(default=None, alias="mergedItsmSreOverlay")
    provisioned_vault_id: Any = Field(default=None, alias="provisionedVaultId")
    recommended_compute_profile: str | None = Field(default=None, alias="recommendedComputeProfile")
    resolved_packs: list[str] | None = Field(default=None, alias="resolvedPacks")
    secops_overlay: Any = Field(default=None, alias="secopsOverlay")
    stages_passed: list[str] | None = Field(default=None, alias="stagesPassed")
    template_digest: str | None = Field(default=None, alias="templateDigest")
    template_id: str | None = Field(default=None, alias="templateId")
    template_version: str | None = Field(default=None, alias="templateVersion")
    valid: bool | None = None


class DualSodRadarSignOffBody(GeneratedModel):
    business_owner_principal: Any = None
    callback_channel: str | None = None
    callback_message_ref: Any = None
    notes: str | None = None
    role: Any = None
    security_approver_principal: Any = None
    sign_off_id: Any = None
    signer_principal: Any = None
    stage_id: str | None = None


class DynamicClientRegistrationRequest(GeneratedModel):
    client_name: str | None = None
    grant_types: list[str] | None = None
    redirect_uris: list[str] | None = None
    response_types: list[str] | None = None
    scope: str | None = None
    token_endpoint_auth_method: str | None = None


class DynamicClientRegistrationResponse(GeneratedModel):
    client_id: str | None = None
    client_name: str | None = None
    client_secret: str | None = None
    grant_types: list[str] | None = None
    redirect_uris: list[str] | None = None
    token_endpoint_auth_method: str | None = None


class EjectionRecord(GeneratedModel):
    decision: Any = None
    reason: str | None = None
    rule_id: str | None = None
    spans: int | None = None


class ElasticYieldClusterPolicy(GeneratedModel):
    accrued_rebate_credit_usd: float | None = Field(default=None, alias="accruedRebateCreditUsd")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    cluster_tier: str | None = Field(default=None, alias="clusterTier")
    default_lending_mode: str | None = Field(default=None, alias="defaultLendingMode")
    elastic_yield_enabled: bool | None = Field(default=None, alias="elasticYieldEnabled")
    floor_rate_usd_per_gpu_hour: float | None = Field(default=None, alias="floorRateUsdPerGpuHour")
    kill_switch_active: bool | None = Field(default=None, alias="killSwitchActive")
    kueue_cohort: str | None = Field(default=None, alias="kueueCohort")
    lago_rebate_metric_code: str | None = Field(default=None, alias="lagoRebateMetricCode")
    lending_limit: int | None = Field(default=None, alias="lendingLimit")
    lent_gpu_hours_mtd: float | None = Field(default=None, alias="lentGpuHoursMtd")
    min_owner_cooldown_seconds: int | None = Field(default=None, alias="minOwnerCooldownSeconds")
    owner_revenue_share: float | None = Field(default=None, alias="ownerRevenueShare")
    reclaim_sla_seconds: int | None = Field(default=None, alias="reclaimSlaSeconds")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")


class ElasticYieldKillSwitchReceipt(GeneratedModel):
    cancelled_window_ids: list[str] | None = Field(default=None, alias="cancelledWindowIds")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    cooldown_applied_nodes: list[str] | None = Field(default=None, alias="cooldownAppliedNodes")
    elastic_yield_disabled: bool | None = Field(default=None, alias="elasticYieldDisabled")
    kill_switch_activated_at: str | None = Field(default=None, alias="killSwitchActivatedAt")
    lending_limit_set_to: int | None = Field(default=None, alias="lendingLimitSetTo")
    reclaim_receipt: Any = Field(default=None, alias="reclaimReceipt")
    tenant_id: str | None = Field(default=None, alias="tenantId")


class ElasticYieldReclaimReceipt(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    completed_at: str | None = Field(default=None, alias="completedAt")
    cooldown_applied_nodes: list[str] | None = Field(default=None, alias="cooldownAppliedNodes")
    evicted_p3_pods: int | None = Field(default=None, alias="evictedP3Pods")
    hbm_zeroed: bool | None = Field(default=None, alias="hbmZeroed")
    lending_mode: str | None = Field(default=None, alias="lendingMode")
    local_nvme_scrubbed: bool | None = Field(default=None, alias="localNvmeScrubbed")
    min_owner_cooldown_seconds: int | None = Field(default=None, alias="minOwnerCooldownSeconds")
    reclaim_duration_ms: int | None = Field(default=None, alias="reclaimDurationMs")
    reclaim_id: str | None = Field(default=None, alias="reclaimId")
    sla_met: bool | None = Field(default=None, alias="slaMet")


class EmbeddingDatum(GeneratedModel):
    embedding: list[float] | None = None
    index: int | None = None
    object: str | None = None


class EmbeddingResponse(GeneratedModel):
    data: list[Any] | None = None
    model: str | None = None
    object: str | None = None
    usage: Any = None


class EnrollPartnerNodeRequest(GeneratedModel):
    availability_window: str | None = Field(default=None, alias="availabilityWindow")
    floor_price_usd_per_gpu_hour: float | None = Field(default=None, alias="floorPriceUsdPerGpuHour")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: str | None = Field(default=None, alias="gpuType")
    provider_name: str | None = Field(default=None, alias="providerName")
    region: str | None = None
    vcluster_private_node_id: str | None = Field(default=None, alias="vclusterPrivateNodeId")


class EnrollmentZoneOption(GeneratedModel):
    compute_region: str | None = Field(default=None, alias="computeRegion")
    display_name: str | None = Field(default=None, alias="displayName")
    gdpr_eu_resident: bool | None = Field(default=None, alias="gdprEuResident")
    home_cell: str | None = Field(default=None, alias="homeCell")
    is_default: bool | None = Field(default=None, alias="isDefault")
    region: str | None = None
    regional_api_domain: Any = Field(default=None, alias="regionalApiDomain")
    regional_bff_domain: Any = Field(default=None, alias="regionalBffDomain")
    short_code: str | None = Field(default=None, alias="shortCode")


class EnterpriseClusterListResponse(GeneratedModel):
    clusters: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class EnterpriseClusterRecord(GeneratedModel):
    accelerator_type: Any = Field(default=None, alias="acceleratorType")
    created_at: Any = Field(default=None, alias="createdAt")
    disabled_managed_features: list[str] | None = Field(default=None, alias="disabledManagedFeatures")
    id: str | None = None
    isolation_tier: Any = Field(default=None, alias="isolationTier")
    kubernetes_version: Any = Field(default=None, alias="kubernetesVersion")
    name: str | None = None
    node_access_level: Any = Field(default=None, alias="nodeAccessLevel")
    node_admin_enabled: Any = Field(default=None, alias="nodeAdminEnabled")
    node_admin_liability_notice_version: Any = Field(default=None, alias="nodeAdminLiabilityNoticeVersion")
    node_admin_risk_acknowledged_at: Any = Field(default=None, alias="nodeAdminRiskAcknowledgedAt")
    node_admin_risk_acknowledged_by: Any = Field(default=None, alias="nodeAdminRiskAcknowledgedBy")
    node_remote_access_authorized_cidrs: list[str] | None = Field(default=None, alias="nodeRemoteAccessAuthorizedCidrs")
    node_remote_access_enabled: Any = Field(default=None, alias="nodeRemoteAccessEnabled")
    orchestrator: Any = None
    region: Any = None
    requires_reimage_on_release: Any = Field(default=None, alias="requiresReimageOnRelease")
    status: str | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")
    workload_mode: Any = Field(default=None, alias="workloadMode")
    xpu_count: Any = Field(default=None, alias="xpuCount")


class EnvironmentListResponse(GeneratedModel):
    environments: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class EnvironmentRecord(GeneratedModel):
    axiom_dataset_policy_hash: Any = Field(default=None, alias="axiomDatasetPolicyHash")
    compatibility: list[str] | None = None
    created_at: str | None = Field(default=None, alias="createdAt")
    decontamination_checked: bool | None = Field(default=None, alias="decontaminationChecked")
    description: str | None = None
    execution_mode: str | None = Field(default=None, alias="executionMode")
    id: str | None = None
    image_scan_status: str | None = Field(default=None, alias="imageScanStatus")
    install_command: str | None = Field(default=None, alias="installCommand")
    interception_proxy_required: bool | None = Field(default=None, alias="interceptionProxyRequired")
    mirrored_image_ref: Any = Field(default=None, alias="mirroredImageRef")
    name: str | None = None
    oci_image_digest: str | None = Field(default=None, alias="ociImageDigest")
    platform_digests: list[str] | None = Field(default=None, alias="platformDigests")
    promoted_examples: list[dict[str, Any]] | None = Field(default=None, alias="promotedExamples")
    runtime_image: Any = Field(default=None, alias="runtimeImage")
    slug: str | None = None
    source_image: Any = Field(default=None, alias="sourceImage")
    task_count: int | None = Field(default=None, alias="taskCount")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    verifier_pack: str | None = Field(default=None, alias="verifierPack")
    version: str | None = None
    visibility: str | None = None
    wheel_sha256: Any = Field(default=None, alias="wheelSha256")


class ErrorResponse(GeneratedModel):
    code: Any = None
    detail: Any = None
    message: str | None = None
    missing_scope: Any = Field(default=None, alias="missingScope")
    request_id: str | None = Field(default=None, alias="requestId")
    retry_after_seconds: Any = Field(default=None, alias="retryAfterSeconds")
    retryable: bool | None = None


class EstimateRequest(GeneratedModel):
    goal: str | None = None
    history_length: int | None = None
    mcp_server_ids: list[str] | None = None
    tier_policy: Any = None
    tools: list[str] | None = None
    vault_ids: list[str] | None = None


class EstimateResponse(GeneratedModel):
    assumptions: list[str] | None = None
    billing_unit: str | None = None
    confidence: str | None = None
    credits_per_acu: int | None = None
    p50_acu: float | None = None
    p50_credits: int | None = None
    p50_usd: float | None = None
    p90_acu: float | None = None
    p90_credits: int | None = None
    p90_usd: float | None = None
    packs_resolved: list[str] | None = None
    table_version: str | None = None
    tools_expected: int | None = None
    usd_per_acu: float | None = None


class EvalLeaderboardEntry(GeneratedModel):
    ci95_half_width: float | None = Field(default=None, alias="ci95HalfWidth")
    cost_per_accepted_outcome_display: str | None = Field(default=None, alias="costPerAcceptedOutcomeDisplay")
    cost_per_accepted_outcome_usd: Any = Field(default=None, alias="costPerAcceptedOutcomeUsd")
    environment_slug: str | None = Field(default=None, alias="environmentSlug")
    latency_p50_ms: int | None = Field(default=None, alias="latencyP50Ms")
    latency_p95_ms: int | None = Field(default=None, alias="latencyP95Ms")
    latest_run_at: str | None = Field(default=None, alias="latestRunAt")
    mean_reward: float | None = Field(default=None, alias="meanReward")
    model_id: str | None = Field(default=None, alias="modelId")
    pass_rate: float | None = Field(default=None, alias="passRate")
    rank: int | None = None
    runs_count: int | None = Field(default=None, alias="runsCount")
    sandbox_fee_waived: bool | None = Field(default=None, alias="sandboxFeeWaived")
    slice_non_regression_passed: bool | None = Field(default=None, alias="sliceNonRegressionPassed")
    target_provider: str | None = Field(default=None, alias="targetProvider")
    total_accepted_outcomes: int | None = Field(default=None, alias="totalAcceptedOutcomes")
    total_tasks_evaluated: int | None = Field(default=None, alias="totalTasksEvaluated")


class EvalLeaderboardResponse(GeneratedModel):
    benchmark_suite: str | None = Field(default=None, alias="benchmarkSuite")
    entries: list[Any] | None = None
    environment_filter: Any = Field(default=None, alias="environmentFilter")
    total_runs_aggregated: int | None = Field(default=None, alias="totalRunsAggregated")


class EvalReportRecord(GeneratedModel):
    created_at: Any = Field(default=None, alias="createdAt")
    id: str | None = None
    model_id: str | None = Field(default=None, alias="modelId")
    name: str | None = None
    notes: Any = None
    passed: bool | None = None
    score: Any = None


class EvalReportsListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    reports: list[Any] | None = None


class EvaluateSalesEscalationRequest(GeneratedModel):
    estimated_duration_hours: float | None = None
    estimated_total_spend_usd: float | None = None
    is_dedicated_machine: bool | None = None
    product_pillar: str | None = None
    term_months: int | None = None
    xpu_count: int | None = None


class EvaluatorListResponse(GeneratedModel):
    evaluators: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class EvaluatorRecord(GeneratedModel):
    entrypoint: str | None = None
    evaluator_id: str | None = Field(default=None, alias="evaluatorId")
    kind: str | None = None
    name: str | None = None
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    test_cases: list[dict[str, Any]] | None = Field(default=None, alias="testCases")


class ExchangeAccessRequestRecord(GeneratedModel):
    created_at: Any = Field(default=None, alias="createdAt")
    id: str | None = None
    listing_id: str | None = Field(default=None, alias="listingId")
    status: str | None = None


class ExchangeAccessRequestsResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    requests: list[Any] | None = None


class ExchangeListingRecord(GeneratedModel):
    id: str | None = None
    pricing_model: Any = Field(default=None, alias="pricingModel")
    provider: Any = None
    resource_type: Any = Field(default=None, alias="resourceType")
    template: Any = None
    title: Any = None


class ExchangeListingsResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    listings: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ExecComputePodRequest(GeneratedModel):
    command: Any = None
    timeout_seconds: int | None = Field(default=None, alias="timeoutSeconds")
    workdir: str | None = None


class ExecComputePodResponse(GeneratedModel):
    command: str | None = None
    duration_ms: int | None = Field(default=None, alias="durationMs")
    exit_code: int | None = Field(default=None, alias="exitCode")
    output_truncated: bool | None = Field(default=None, alias="outputTruncated")
    pod_id: str | None = Field(default=None, alias="podId")
    stderr: str | None = None
    stdout: str | None = None


class ExecOnDemandRequest(GeneratedModel):
    command: str | None = None
    node_index: int | None = Field(default=None, alias="nodeIndex")
    timeout_seconds: int | None = Field(default=None, alias="timeoutSeconds")


class ExecOnDemandResponse(GeneratedModel):
    allocation_id: str | None = Field(default=None, alias="allocationId")
    command: str | None = None
    duration_ms: int | None = Field(default=None, alias="durationMs")
    exit_code: int | None = Field(default=None, alias="exitCode")
    output_truncated: bool | None = Field(default=None, alias="outputTruncated")
    pod_name: str | None = Field(default=None, alias="podName")
    stderr: str | None = None
    stdout: str | None = None


class ExecSandboxRequest(GeneratedModel):
    command: str | None = None
    timeout_seconds: int | None = Field(default=None, alias="timeoutSeconds")
    workdir: str | None = None


class ExecSandboxResponse(GeneratedModel):
    command: str | None = None
    duration_ms: int | None = Field(default=None, alias="durationMs")
    exit_code: int | None = Field(default=None, alias="exitCode")
    output_truncated: bool | None = Field(default=None, alias="outputTruncated")
    sandbox_id: str | None = Field(default=None, alias="sandboxId")
    stderr: str | None = None
    stdout: str | None = None


class ExportTracesToRolloutsRequest(GeneratedModel):
    candidate_model_revision: str | None = Field(default=None, alias="candidateModelRevision")
    limit: int | None = None
    partition: str | None = None
    sovereign_only: bool | None = Field(default=None, alias="sovereignOnly")
    template_id: Any = Field(default=None, alias="templateId")
    training_objective: str | None = Field(default=None, alias="trainingObjective")
    verifier_env_ref: str | None = Field(default=None, alias="verifierEnvRef")


class ExportTracesToRolloutsResponse(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    exported_count: int | None = Field(default=None, alias="exportedCount")
    rollout_payloads: list[dict[str, Any]] | None = Field(default=None, alias="rolloutPayloads")
    skipped_missing_signals_count: int | None = Field(default=None, alias="skippedMissingSignalsCount")
    skipped_test_partition_count: int | None = Field(default=None, alias="skippedTestPartitionCount")
    skipped_unconsented_count: int | None = Field(default=None, alias="skippedUnconsentedCount")
    sovereign_only: bool | None = Field(default=None, alias="sovereignOnly")
    template_id: Any = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    training_objective: str | None = Field(default=None, alias="trainingObjective")
    verifier_env_ref: str | None = Field(default=None, alias="verifierEnvRef")


class ExposureChange(GeneratedModel):
    public_grafana: bool | None = Field(default=None, alias="publicGrafana")


class ExternalWeightModelSpec(GeneratedModel):
    id: str | None = None
    mount_path: str | None = Field(default=None, alias="mountPath")
    preload_mode: str | None = Field(default=None, alias="preloadMode")
    source: str | None = None


class ExtractionReview(GeneratedModel):
    accept_rejections: bool | None = None
    accepted_row_ids: list[str] | None = None
    note: str | None = None


class FastImageBuildRecord(GeneratedModel):
    build_id: str | None = Field(default=None, alias="buildId")
    cache_hit: bool | None = Field(default=None, alias="cacheHit")
    cloud: Any = None
    completed_at: Any = Field(default=None, alias="completedAt")
    created_at: Any = Field(default=None, alias="createdAt")
    duration_seconds: Any = Field(default=None, alias="durationSeconds")
    error_code: Any = Field(default=None, alias="errorCode")
    error_message: Any = Field(default=None, alias="errorMessage")
    image: Any = None
    image_id: Any = Field(default=None, alias="imageId")
    image_ref: Any = Field(default=None, alias="imageRef")
    oci_ref: Any = Field(default=None, alias="ociRef")
    phase: Any = None
    region: Any = None
    residency_mode: Any = Field(default=None, alias="residencyMode")
    status: str | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class FastImageListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    images: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class FastImageRecord(GeneratedModel):
    base_inheritance_ratio: Any = Field(default=None, alias="baseInheritanceRatio")
    base_public_digest_sha256: Any = Field(default=None, alias="basePublicDigestSha256")
    bootstrap_sha256: Any = Field(default=None, alias="bootstrapSha256")
    chunk_dedup_ratio: Any = Field(default=None, alias="chunkDedupRatio")
    chunk_merkle_root: Any = Field(default=None, alias="chunkMerkleRoot")
    chunk_size_bytes: Any = Field(default=None, alias="chunkSizeBytes")
    compression_profile: Any = Field(default=None, alias="compressionProfile")
    created_at: Any = Field(default=None, alias="createdAt")
    fwdi_ref: Any = Field(default=None, alias="fwdiRef")
    image_id: str | None = Field(default=None, alias="imageId")
    name: str | None = None
    oci_ref: Any = Field(default=None, alias="ociRef")
    prefetch_bytes: Any = Field(default=None, alias="prefetchBytes")
    prefetch_ratio: Any = Field(default=None, alias="prefetchRatio")
    prewarm_snapshots: list[Any] | None = Field(default=None, alias="prewarmSnapshots")
    regional_rafs_status: list[Any] | None = Field(default=None, alias="regionalRafsStatus")
    source_digest_sha256: Any = Field(default=None, alias="sourceDigestSha256")
    status: str | None = None
    tag: Any = None
    total_bytes: Any = Field(default=None, alias="totalBytes")
    unique_tenant_bytes: Any = Field(default=None, alias="uniqueTenantBytes")
    updated_at: Any = Field(default=None, alias="updatedAt")
    weights: list[Any] | None = None


class FdeConnectorRegisterStagingResponse(GeneratedModel):
    run_id: Any = Field(default=None, alias="runId")
    staging_url: Any = Field(default=None, alias="stagingUrl")
    status: str | None = None


class FdeConnectorSynthesisResponse(GeneratedModel):
    allowed_staging_domain: Any = Field(default=None, alias="allowedStagingDomain")
    auth_scheme: Any = Field(default=None, alias="authScheme")
    bundle_digest: Any = Field(default=None, alias="bundleDigest")
    bundle_download_path: Any = Field(default=None, alias="bundleDownloadPath")
    cedar_rules: Any = Field(default=None, alias="cedarRules")
    passed: Any = None
    run_id: Any = Field(default=None, alias="runId")
    tenant_id: Any = Field(default=None, alias="tenantId")


class FdeHybridWorkbenchResponse(GeneratedModel):
    approved_skill_patches: list[dict[str, Any]] | None = Field(default=None, alias="approvedSkillPatches")
    disagreement_clusters: list[dict[str, Any]] | None = Field(default=None, alias="disagreementClusters")
    dual_sod_sign_offs: list[dict[str, Any]] | None = Field(default=None, alias="dualSodSignOffs")
    engagement_id: Any = Field(default=None, alias="engagementId")
    shadow_metrics: Any = Field(default=None, alias="shadowMetrics")


class FdeRlQualifyBody(GeneratedModel):
    base_model_id: str | None = None
    baseline_accepted_outcomes: int | None = None
    baseline_bench_pass_rate: Any = None
    baseline_total_cost_usd: Any = None
    candidate_accepted_outcomes: int | None = None
    candidate_bench_pass_rate: Any = None
    candidate_total_cost_usd: Any = None
    heldout_benchmark_texts: list[str] | None = None
    origin_customer_domains: list[str] | None = None
    origin_customer_names: list[str] | None = None
    raw_traces: list[dict[str, Any]] | None = None
    safety_or_grounding_bypasses: int | None = None


class FdeRoeKillSwitchResponse(GeneratedModel):
    reason: Any = None
    revoked: bool | None = None
    revoked_at_utc: Any = Field(default=None, alias="revokedAtUtc")
    revoked_connector_ids: list[str] | None = Field(default=None, alias="revokedConnectorIds")
    roe_attestation_id: str | None = Field(default=None, alias="roeAttestationId")


class FederationRuleDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    rule_id: str | None = None


class FederationRuleListResponse(GeneratedModel):
    rules: list[Any] | None = None


class FederationRuleRecord(GeneratedModel):
    allowed_claims: dict[str, Any] | None = None
    audience: str | None = None
    created_at: str | None = None
    issuer: str | None = None
    provider: str | None = None
    rule_id: str | None = None
    subject_match: str | None = None


class FileListResponse(GeneratedModel):
    data: list[Any] | None = None
    object: str | None = None


class FileObjectRecord(GeneratedModel):
    bytes: Any = None
    created_at: Any = None
    filename: Any = None
    id: str | None = None
    object: str | None = None
    purpose: Any = None


class FinalEvaluationProvenance(GeneratedModel):
    compiled_source_sha256: str | None = Field(default=None, alias="compiledSourceSha256")
    fixture_sha256: str | None = Field(default=None, alias="fixtureSha256")
    frozen_split_sha256: str | None = Field(default=None, alias="frozenSplitSha256")
    lock_sha256: str | None = Field(default=None, alias="lockSha256")
    oci_ref: str | None = Field(default=None, alias="ociRef")
    rendering_policy_sha256: str | None = Field(default=None, alias="renderingPolicySha256")
    source_revision: str | None = Field(default=None, alias="sourceRevision")
    source_sha256: str | None = Field(default=None, alias="sourceSha256")


class FinalEvaluationSuites(GeneratedModel):
    primary: Any = None
    regressions: dict[str, Any] | None = None


class ForkSandboxRequest(GeneratedModel):
    count: int | None = None
    name: Any = None
    with_memory: bool | None = Field(default=None, alias="withMemory")


class ForwardBackwardRequest(GeneratedModel):
    batch_ref: Any = None
    data: Any = None
    loss_fn: str | None = None
    loss_fn_config: dict[str, Any] | None = None
    operation_id: Any = None


class ForwardSelfEntitlementSummary(GeneratedModel):
    granted_keys: list[str] | None = Field(default=None, alias="grantedKeys")
    organization_id: str | None = Field(default=None, alias="organizationId")


class FourGateCertificationInput(GeneratedModel):
    dcgm_level3_passed: bool | None = Field(default=None, alias="dcgmLevel3Passed")
    egress_isolated: bool | None = Field(default=None, alias="egressIsolated")
    hbm_nvme_scrub_attested: bool | None = Field(default=None, alias="hbmNvmeScrubAttested")
    ior_min_floor_gbps: float | None = Field(default=None, alias="iorMinFloorGbps")
    ior_storage_gbps: float | None = Field(default=None, alias="iorStorageGbps")
    nccl_bus_bw_gbps: float | None = Field(default=None, alias="ncclBusBwGbps")
    nccl_min_floor_gbps: float | None = Field(default=None, alias="ncclMinFloorGbps")
    uncorrectable_ecc_errors: int | None = Field(default=None, alias="uncorrectableEccErrors")
    xid_fatal_errors: int | None = Field(default=None, alias="xidFatalErrors")


class FourGateVerdict(GeneratedModel):
    failure_reasons: list[str] | None = Field(default=None, alias="failureReasons")
    forward_verified: bool | None = Field(default=None, alias="forwardVerified")
    gate1_dcgm_l3: bool | None = Field(default=None, alias="gate1DcgmL3")
    gate2_nccl_bandwidth: bool | None = Field(default=None, alias="gate2NcclBandwidth")
    gate3_ior_storage: bool | None = Field(default=None, alias="gate3IorStorage")
    gate4_security_scrub: bool | None = Field(default=None, alias="gate4SecurityScrub")


class FrozenFinalSuite(GeneratedModel):
    sha256: str | None = None
    uri: str | None = None


class FutureListResponse(GeneratedModel):
    futures: list[Any] | None = None
    session_id: str | None = None


class GRPOSettings(GeneratedModel):
    beta: float | None = None
    max_completion_length: int | None = None
    num_generations: int | None = None
    reward_metric: str | None = None
    reward_version: str | None = None
    temperature: float | None = None


class GatewayReadinessResponse(GeneratedModel):
    checks: dict[str, Any] | None = None
    service: Any = None
    status: str | None = None


class GcatImportRequest(GeneratedModel):
    artifacts: dict[str, Any] | None = None
    metadata: Any = None


class GenerateRequest(GeneratedModel):
    generation: Any = None
    source_dataset_id: str | None = None


class GenerationRequest(GeneratedModel):
    engine: str | None = None
    goal: str | None = None
    max_attempts: int | None = None
    max_samples: int | None = None
    max_tokens: int | None = None
    mode: str | None = None
    question_language: str | None = None
    recipe: str | None = None
    seed: int | None = None
    seed_question: Any = None
    sources: list[Any] | None = None
    task: str | None = None


class GovernancePolicy(GeneratedModel):
    allowed_models: list[str] | None = Field(default=None, alias="allowedModels")
    data_residency: Any = Field(default=None, alias="dataResidency")
    max_monthly_spend_acu: Any = Field(default=None, alias="maxMonthlySpendAcu")
    max_monthly_spend_credits: Any = Field(default=None, alias="maxMonthlySpendCredits")
    max_monthly_spend_usd: Any = Field(default=None, alias="maxMonthlySpendUsd")
    require_private_tier: bool | None = Field(default=None, alias="requirePrivateTier")


class GpuMetricInput(GeneratedModel):
    bf16_tflops: Any = None
    fp8_tflops: Any = None
    gpu_alias: str | None = None
    hbm_bw_gbps: Any = None
    nccl_busbw_gbps: Any = None


class GrantCompanyApprovalPayload(GeneratedModel):
    access_level: str | None = Field(default=None, alias="accessLevel")
    allow_service_accounts: bool | None = Field(default=None, alias="allowServiceAccounts")
    allowed_namespaces: list[str] | None = Field(default=None, alias="allowedNamespaces")
    approved_org_id: str | None = Field(default=None, alias="approvedOrgId")
    expires_at: str | None = Field(default=None, alias="expiresAt")
    scope_kind: str | None = Field(default=None, alias="scopeKind")
    shell_data_access_acknowledged: bool | None = Field(default=None, alias="shellDataAccessAcknowledged")


class GrantPackageRequest(GeneratedModel):
    aws_account_id: str | None = Field(default=None, alias="awsAccountId")
    backend: Any = None
    capacity_block_reservation_ids: list[str] | None = Field(default=None, alias="capacityBlockReservationIds")
    connection_name: str | None = Field(default=None, alias="connectionName")
    ecr_repo_arn: str | None = Field(default=None, alias="ecrRepoArn")
    eks_cluster_arn: Any = Field(default=None, alias="eksClusterArn")
    hyperpod_cluster_arn: Any = Field(default=None, alias="hyperpodClusterArn")
    instance_types: list[str] | None = Field(default=None, alias="instanceTypes")
    job_name_prefix: str | None = Field(default=None, alias="jobNamePrefix")
    kms_key_arn: Any = Field(default=None, alias="kmsKeyArn")
    kubernetes_namespace: str | None = Field(default=None, alias="kubernetesNamespace")
    max_runtime_seconds: int | None = Field(default=None, alias="maxRuntimeSeconds")
    region: str | None = None
    s3_input_prefix: str | None = Field(default=None, alias="s3InputPrefix")
    s3_output_prefix: str | None = Field(default=None, alias="s3OutputPrefix")


class GridApprovalDecisionBody(GeneratedModel):
    decided_by: Any = Field(default=None, alias="decidedBy")
    decision: str | None = None
    edited_arguments: Any = Field(default=None, alias="editedArguments")
    form_data: Any = Field(default=None, alias="formData")
    notes: Any = None


class GridCreateHostedAppBody(GeneratedModel):
    agents_md: Any = Field(default=None, alias="agentsMd")
    bundle_id: Any = Field(default=None, alias="bundleId")
    description: str | None = None
    flow_id: Any = Field(default=None, alias="flowId")
    guardrails: Any = None
    hitl_trigger_keywords: Any = Field(default=None, alias="hitlTriggerKeywords")
    max_acu_per_run: float | None = Field(default=None, alias="maxAcuPerRun")
    name: str | None = None
    require_hitl_for_writes: bool | None = Field(default=None, alias="requireHitlForWrites")
    require_known_requester_for_approvals: bool | None = Field(default=None, alias="requireKnownRequesterForApprovals")
    screens: list[dict[str, Any]] | None = None
    skills: Any = None
    slug: str | None = None


class GridCronToggleBody(GeneratedModel):
    paused: bool | None = None


class GridDeleteHostedAppRunResponse(GeneratedModel):
    channel_events_deleted: int | None = None
    deleted: bool | None = None
    deleted_at: str | None = None
    guest_hitl_links_deleted: int | None = None
    hosted_app_approvals_deleted: int | None = None
    hosted_app_runs_deleted: int | None = None
    post_purge_remaining_count: int | None = None
    receipt_sha256: str | None = None
    run_id: str | None = None
    slug: str | None = None
    tenant_id: str | None = None
    traces_deleted: int | None = None


class GridMintGuestHitlLinkBody(GeneratedModel):
    approval_id: str | None = Field(default=None, alias="approvalId")
    reviewer_email: Any = Field(default=None, alias="reviewerEmail")
    ttl_seconds: int | None = Field(default=None, alias="ttlSeconds")


class GridPromoteCorrectionBody(GeneratedModel):
    override_agents_md: Any = Field(default=None, alias="overrideAgentsMd")
    override_guardrails: Any = Field(default=None, alias="overrideGuardrails")
    override_skills: Any = Field(default=None, alias="overrideSkills")


class GridProposeCorrectionBody(GeneratedModel):
    expect_blocked: bool | None = Field(default=None, alias="expectBlocked")
    expected_behavior: str | None = Field(default=None, alias="expectedBehavior")
    forbidden_phrases: Any = Field(default=None, alias="forbiddenPhrases")
    guardrail_patch: Any = Field(default=None, alias="guardrailPatch")
    operator_critique: str | None = Field(default=None, alias="operatorCritique")
    required_phrases: Any = Field(default=None, alias="requiredPhrases")
    skill_slug: Any = Field(default=None, alias="skillSlug")


class GridRunHostedAppBody(GeneratedModel):
    parameters: dict[str, Any] | None = None
    prompt: str | None = None
    requested_tool: Any = Field(default=None, alias="requestedTool")
    require_approval: bool | None = Field(default=None, alias="requireApproval")
    thread_id: Any = Field(default=None, alias="threadId")


class GridUpsertChannelBody(GeneratedModel):
    channel_type: str | None = Field(default=None, alias="channelType")
    config: dict[str, Any] | None = None
    enabled: bool | None = None


class GtcEnrollmentSummary(GeneratedModel):
    attribution_source: str | None = None
    campaign_code: str | None = None
    current_tranche: int | None = None
    enrollment_id: str | None = None
    lago_promo_wallet_id: Any = None
    program_track: str | None = None
    promo_expires_at: Any = None
    status: str | None = None
    total_granted_cents: int | None = None
    tranches: list[Any] | None = None


class GtcTrancheItem(GeneratedModel):
    amount_cents: int | None = None
    granted: bool | None = None
    requirement: str | None = None
    title: str | None = None
    tranche_number: int | None = None
    validity_days: int | None = None


class HTTPValidationError(GeneratedModel):
    detail: list[Any] | None = None


class HandoffRequest(GeneratedModel):
    action: str | None = None
    package_sha256: str | None = None


class HardwareFaultIncidentRecord(GeneratedModel):
    active_gpu_pods: Any = Field(default=None, alias="activeGpuPods")
    approval_required: Any = Field(default=None, alias="approvalRequired")
    approved_at: Any = Field(default=None, alias="approvedAt")
    approved_by: Any = Field(default=None, alias="approvedBy")
    boot_id: Any = Field(default=None, alias="bootId")
    cluster_id: Any = Field(default=None, alias="clusterId")
    dedup_key: Any = Field(default=None, alias="dedupKey")
    fault_code: Any = Field(default=None, alias="faultCode")
    forward_node: Any = Field(default=None, alias="forwardNode")
    incident_id: str | None = Field(default=None, alias="incidentId")
    remediation_mode: Any = Field(default=None, alias="remediationMode")
    status: str | None = None
    tenant_id: Any = Field(default=None, alias="tenantId")


class HardwareFaultIncidentsResponse(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    incidents: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class HardwareRemediationPolicyResponse(GeneratedModel):
    cluster_id: str | None = Field(default=None, alias="clusterId")
    customer_opt_in_receipt_id: Any = Field(default=None, alias="customerOptInReceiptId")
    fleet_circuit_breaker_pct: Any = Field(default=None, alias="fleetCircuitBreakerPct")
    idle_grace_seconds: Any = Field(default=None, alias="idleGraceSeconds")
    mode: str | None = None
    repeat_fault_max_count: Any = Field(default=None, alias="repeatFaultMaxCount")
    repeat_fault_window_hours: Any = Field(default=None, alias="repeatFaultWindowHours")
    require_customer_approval_for_busy_l2: Any = Field(default=None, alias="requireCustomerApprovalForBusyL2")
    tenant_id: Any = Field(default=None, alias="tenantId")
    updated_at: Any = Field(default=None, alias="updatedAt")
    updated_by: Any = Field(default=None, alias="updatedBy")


class HealthCheckCatalogItem(GeneratedModel):
    can_satisfy_contract_handoff: bool | None = Field(default=None, alias="canSatisfyContractHandoff")
    category: str | None = None
    check_type: str | None = Field(default=None, alias="checkType")
    default_params: dict[str, Any] | None = Field(default=None, alias="defaultParams")
    description: str | None = None
    display_name: str | None = Field(default=None, alias="displayName")
    eligible_skus: list[str] | None = Field(default=None, alias="eligibleSkus")
    estimated_minutes: int | None = Field(default=None, alias="estimatedMinutes")
    workload_impact: str | None = Field(default=None, alias="workloadImpact")


class HealthCheckCatalogResponse(GeneratedModel):
    checks: list[Any] | None = None
    cluster_id: str | None = Field(default=None, alias="clusterId")
    contract_handoff_separated: bool | None = Field(default=None, alias="contractHandoffSeparated")


class HealthCheckListResponse(GeneratedModel):
    checks: list[Any] | None = None
    cluster_id: str | None = Field(default=None, alias="clusterId")
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class HealthCheckNodeOutputResponse(GeneratedModel):
    check_run_id: str | None = Field(default=None, alias="checkRunId")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    node_alias: str | None = Field(default=None, alias="nodeAlias")
    output: str | None = None
    sanitized: bool | None = None


class HealthCheckNodeSummary(GeneratedModel):
    metrics: dict[str, Any] | None = None
    node_alias: str | None = Field(default=None, alias="nodeAlias")
    status: str | None = None
    summary: str | None = None


class HealthCheckRunResponse(GeneratedModel):
    check_run_id: str | None = Field(default=None, alias="checkRunId")
    check_type: str | None = Field(default=None, alias="checkType")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    contract_handoff_separated: bool | None = Field(default=None, alias="contractHandoffSeparated")
    created_at: str | None = Field(default=None, alias="createdAt")
    created_by: str | None = Field(default=None, alias="createdBy")
    node_aliases: list[str] | None = Field(default=None, alias="nodeAliases")
    nodes: list[Any] | None = None
    params: dict[str, Any] | None = None
    profile: str | None = None
    series: dict[str, Any] | None = None
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    verdict: str | None = None


class HealthResponse(GeneratedModel):
    service: str | None = None
    status: str | None = None


class HfModelMetadataResponse(GeneratedModel):
    context_window: Any = Field(default=None, alias="contextWindow")
    description: Any = None
    license: Any = None
    parameters: Any = None


class HostdCertRecoverBody(GeneratedModel):
    csr_pem: str | None = None
    ed25519_proof_signature_b64: Any = None
    fingerprint: dict[str, Any] | None = None
    host_id: str | None = None
    hostd_binary_sha256: str | None = None
    pure_host_verdict: dict[str, Any] | None = None
    recovery_nonce: str | None = None
    recovery_token: Any = None
    tpm2_quote_b64: Any = None
    tpm2_quote_signature_b64: Any = None


class HostdCertificateResponse(GeneratedModel):
    ca_bundle_pem: Any = None
    certificate_pem: Any = None
    expires_at_unix_s: Any = None
    host_id: Any = None
    serial_number: Any = None
    status: Any = None


class HostdChallengeResponse(GeneratedModel):
    challenge_id: Any = None
    host_id: Any = None
    status: Any = None
    verified: Any = None


class HostdEnrollBody(GeneratedModel):
    csr_pem: str | None = None
    enrollment_token: str | None = None
    fingerprint: dict[str, Any] | None = None
    hostd_binary_sha256: str | None = None
    identity_alg: str | None = None
    identity_pubkey_b64: str | None = None
    pure_host_verdict: dict[str, Any] | None = None
    tpm_ak_cert_pem: Any = None
    tpm_ak_pubkey_b64: Any = None
    tpm_ek_cert_pem: Any = None


class HostdHeartbeatResponse(GeneratedModel):
    action: Any = None
    detail: Any = None
    error_code: Any = None
    lease_actions: list[dict[str, Any]] | None = None
    lease_id: Any = None


class HostdHostStatusResponse(GeneratedModel):
    host_id: Any = None
    last_heartbeat_at: Any = None
    organization_id: Any = None
    status: Any = None
    tamper_reason_codes: list[str] | None = None
    verified: Any = None


class HostdNonceResponse(GeneratedModel):
    expires_at_unix_s: Any = None
    host_id: Any = None
    nonce: Any = None


class HostdRecoverNonceBody(GeneratedModel):
    host_id: str | None = None


class HostdSignedEnvelopeBody(GeneratedModel):
    host_fingerprint_sha256: str | None = None
    host_id: str | None = None
    hostd_binary_sha256: str | None = None
    payload: dict[str, Any] | None = None
    protocol_version: int | None = None
    sent_at_unix_ms: int | None = None
    seq_no: int | None = None
    sig_alg: str | None = None
    signature_b64: str | None = None


class HostdTokenResponse(GeneratedModel):
    expires_at: Any = Field(default=None, alias="expiresAt")
    host_id: Any = Field(default=None, alias="hostId")
    organization_id: Any = Field(default=None, alias="organizationId")
    token: Any = None
    token_id: Any = Field(default=None, alias="tokenId")


class HostedAppApprovalDecisionResponse(GeneratedModel):
    approval: Any = None
    resumed_run: Any = Field(default=None, alias="resumedRun")
    status: Any = None


class HostedAppApprovalResponse(GeneratedModel):
    action_type: Any = Field(default=None, alias="actionType")
    app_slug: Any = Field(default=None, alias="appSlug")
    approval_id: Any = Field(default=None, alias="approvalId")
    created_at: Any = Field(default=None, alias="createdAt")
    decided_at: Any = Field(default=None, alias="decidedAt")
    decided_by: Any = Field(default=None, alias="decidedBy")
    decision_note: Any = Field(default=None, alias="decisionNote")
    payload_preview: Any = Field(default=None, alias="payloadPreview")
    requested_by: Any = Field(default=None, alias="requestedBy")
    risk_level: Any = Field(default=None, alias="riskLevel")
    run_id: Any = Field(default=None, alias="runId")
    status: str | None = None
    summary: Any = None
    tool_name: Any = Field(default=None, alias="toolName")
    trace_id: Any = Field(default=None, alias="traceId")


class HostedAppApprovalsListResponse(GeneratedModel):
    approvals: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    slug: Any = None


class HostedAppChannelDeleteResponse(GeneratedModel):
    channel_type: str | None = None
    deleted: bool | None = None
    slug: str | None = None


class HostedAppChannelRecord(GeneratedModel):
    allowed_origins: list[str] | None = Field(default=None, alias="allowedOrigins")
    app_slug: Any = Field(default=None, alias="appSlug")
    channel_id: Any = Field(default=None, alias="channelId")
    channel_type: Any = Field(default=None, alias="channelType")
    config: dict[str, Any] | None = None
    cron_expression: Any = Field(default=None, alias="cronExpression")
    embed_snippet: Any = Field(default=None, alias="embedSnippet")
    enabled: bool | None = None
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    issued_credentials: Any = Field(default=None, alias="issuedCredentials")
    status: Any = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class HostedAppChannelsListResponse(GeneratedModel):
    channels: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    slug: Any = None


class HostedAppFlowRollbackResponse(GeneratedModel):
    artifact_kind: Any = None
    attestation: Any = None
    canonical_digest: Any = None
    flow_id: str | None = None
    rolled_back: bool | None = None
    rolled_back_from_version: Any = None
    version: Any = None


class HostedAppFlowVersionsResponse(GeneratedModel):
    artifact_kind: Any = None
    flow_id: str | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    versions: list[dict[str, Any]] | None = None


class HostedAppGuestHitlLinkResponse(GeneratedModel):
    app_slug: Any = Field(default=None, alias="appSlug")
    approval_id: Any = Field(default=None, alias="approvalId")
    expires_at: Any = Field(default=None, alias="expiresAt")
    guest_url: Any = Field(default=None, alias="guestUrl")
    reviewer_email: Any = Field(default=None, alias="reviewerEmail")
    single_use: bool | None = Field(default=None, alias="singleUse")
    token: str | None = None


class HostedAppMcpJsonRpcResponse(GeneratedModel):
    error: Any = None
    id: Any = None
    jsonrpc: str | None = None
    result: Any = None


class HostedAppRecord(GeneratedModel):
    active_version: Any = Field(default=None, alias="activeVersion")
    agent_id: Any = Field(default=None, alias="agentId")
    app_id: Any = Field(default=None, alias="appId")
    deployment_id: Any = Field(default=None, alias="deploymentId")
    description: Any = None
    embed_url: Any = Field(default=None, alias="embedUrl")
    flow_id: Any = Field(default=None, alias="flowId")
    mcp_endpoint_url: Any = Field(default=None, alias="mcpEndpointUrl")
    name: str | None = None
    public_url: Any = Field(default=None, alias="publicUrl")
    slug: str | None = None
    status: str | None = None
    versions: list[dict[str, Any]] | None = None
    visibility: Any = None


class HostedAppRunResponse(GeneratedModel):
    app_slug: Any = Field(default=None, alias="appSlug")
    app_version: Any = Field(default=None, alias="appVersion")
    created_at: Any = Field(default=None, alias="createdAt")
    error: Any = None
    output: Any = None
    pending_approval: Any = Field(default=None, alias="pendingApproval")
    receipt: Any = None
    run_id: Any = Field(default=None, alias="runId")
    status: str | None = None
    structured_output: Any = Field(default=None, alias="structuredOutput")
    thread_id: Any = Field(default=None, alias="threadId")
    tool_spans: list[dict[str, Any]] | None = Field(default=None, alias="toolSpans")
    trace_id: Any = Field(default=None, alias="traceId")


class HostedAppTracesListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    traces: list[dict[str, Any]] | None = None


class HostedAppsListResponse(GeneratedModel):
    apps: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class HostedEvalRunRecord(GeneratedModel):
    accepted_outcomes: int | None = Field(default=None, alias="acceptedOutcomes")
    anti_reward_hacking_blocks: int | None = Field(default=None, alias="antiRewardHackingBlocks")
    attested_arch: Any = Field(default=None, alias="attestedArch")
    attested_image_digests: list[str] | None = Field(default=None, alias="attestedImageDigests")
    baseline_mean_reward: Any = Field(default=None, alias="baselineMeanReward")
    baseline_reward_delta: Any = Field(default=None, alias="baselineRewardDelta")
    baseline_run_id: Any = Field(default=None, alias="baselineRunId")
    ci95_half_width: float | None = Field(default=None, alias="ci95HalfWidth")
    cost_per_accepted_outcome_display: str | None = Field(default=None, alias="costPerAcceptedOutcomeDisplay")
    cost_per_accepted_outcome_usd: Any = Field(default=None, alias="costPerAcceptedOutcomeUsd")
    created_at: str | None = Field(default=None, alias="createdAt")
    environment_slug: str | None = Field(default=None, alias="environmentSlug")
    error_message: Any = Field(default=None, alias="errorMessage")
    grading_sandboxes_executed: int | None = Field(default=None, alias="gradingSandboxesExecuted")
    id: str | None = None
    latency_p50_ms: int | None = Field(default=None, alias="latencyP50Ms")
    latency_p95_ms: int | None = Field(default=None, alias="latencyP95Ms")
    lease_expires_at: Any = Field(default=None, alias="leaseExpiresAt")
    mean_reward: float | None = Field(default=None, alias="meanReward")
    model_id: str | None = Field(default=None, alias="modelId")
    sandbox_cost_usd: float | None = Field(default=None, alias="sandboxCostUsd")
    sandbox_fee_waived: bool | None = Field(default=None, alias="sandboxFeeWaived")
    sandboxed_tasks_executed: int | None = Field(default=None, alias="sandboxedTasksExecuted")
    seeds: int | None = None
    slice_non_regression_passed: bool | None = Field(default=None, alias="sliceNonRegressionPassed")
    status: str | None = None
    target_provider: str | None = Field(default=None, alias="targetProvider")
    tasks_evaluated: int | None = Field(default=None, alias="tasksEvaluated")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    token_cost_usd: float | None = Field(default=None, alias="tokenCostUsd")
    worker_owner: Any = Field(default=None, alias="workerOwner")


class HostedEvalRunRequest(GeneratedModel):
    baseline_run_id: Any = Field(default=None, alias="baselineRunId")
    concurrency: int | None = None
    environment_slug: str | None = Field(default=None, alias="environmentSlug")
    external_api_base_url: Any = Field(default=None, alias="externalApiBaseUrl")
    max_tasks: int | None = Field(default=None, alias="maxTasks")
    model_id: str | None = Field(default=None, alias="modelId")
    seeds: int | None = None
    target_provider: str | None = Field(default=None, alias="targetProvider")
    training_opt_in: bool | None = Field(default=None, alias="trainingOptIn")


class HostedEvaluationListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    runs: list[Any] | None = None


class ImageRefChunk(GeneratedModel):
    expected_vision_tokens: int | None = None
    image_uri: str | None = None
    kind: str | None = None
    mime_type: str | None = None
    sha256: str | None = None


class ImportLimits(GeneratedModel):
    max_bytes: int | None = None
    max_output_bytes: int | None = None
    max_row_bytes: int | None = None
    max_rows: int | None = None
    max_seconds: float | None = None


class ImportRequest(GeneratedModel):
    accept_rejections: bool | None = None
    manifest_sha256: Any = None
    source_uri: str | None = None
    spec: Any = None


class ImportSpec(GeneratedModel):
    format: str | None = None
    limits: Any = None
    mapping: Any = None
    rights_version: str | None = None
    splits: Any = None
    tokenizer: Any = None
    training_rights: bool | None = None
    version: int | None = None


class IngestAuditLogEventsPayload(GeneratedModel):
    items: list[dict[str, Any]] | None = None


class IngestOrgAuditEventsPayload(GeneratedModel):
    events: list[dict[str, Any]] | None = None
    tenant_id: Any = Field(default=None, alias="tenantId")


class IngestTraceRequest(GeneratedModel):
    axiom_dataset_policy_hash: Any = Field(default=None, alias="axiomDatasetPolicyHash")
    completion: str | None = None
    episode_id: str | None = Field(default=None, alias="episodeId")
    expected_signals: dict[str, Any] | None = Field(default=None, alias="expectedSignals")
    family_id: str | None = Field(default=None, alias="familyId")
    model_id: str | None = Field(default=None, alias="modelId")
    partition: str | None = None
    prompt: str | None = None
    retention_days: int | None = Field(default=None, alias="retentionDays")
    reward: Any = None
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    run_id: str | None = Field(default=None, alias="runId")
    source: str | None = None
    template_id: Any = Field(default=None, alias="templateId")
    training_opt_in: bool | None = Field(default=None, alias="trainingOptIn")
    verifier_env_ref: Any = Field(default=None, alias="verifierEnvRef")


class InstantiateTemplateRequest(GeneratedModel):
    approver_bindings: Any = Field(default=None, alias="approverBindings")
    auto_provision_vault: bool | None = Field(default=None, alias="autoProvisionVault")
    backoffice_overlay_overrides: Any = Field(default=None, alias="backofficeOverlayOverrides")
    cx_overlay_overrides: Any = Field(default=None, alias="cxOverlayOverrides")
    delivery_mode: str | None = Field(default=None, alias="deliveryMode")
    fde_overlay_overrides: Any = Field(default=None, alias="fdeOverlayOverrides")
    finops_overlay_overrides: Any = Field(default=None, alias="finopsOverlayOverrides")
    finserv_overlay_overrides: Any = Field(default=None, alias="finservOverlayOverrides")
    guardrail_overrides: Any = Field(default=None, alias="guardrailOverrides")
    healthcare_overlay_overrides: Any = Field(default=None, alias="healthcareOverlayOverrides")
    hive_program_id: Any = Field(default=None, alias="hiveProgramId")
    hosted_app_slug: Any = Field(default=None, alias="hostedAppSlug")
    interrupt_overrides: dict[str, Any] | None = Field(default=None, alias="interruptOverrides")
    itsm_sre_overlay_overrides: Any = Field(default=None, alias="itsmSreOverlayOverrides")
    parameters: dict[str, Any] | None = None
    provision_dedicated_compute: bool | None = Field(default=None, alias="provisionDedicatedCompute")
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    sandbox_provider_override: Any = Field(default=None, alias="sandboxProviderOverride")
    secops_overrides: Any = Field(default=None, alias="secopsOverrides")
    target_instance_id: Any = Field(default=None, alias="targetInstanceId")
    vault_name: Any = Field(default=None, alias="vaultName")
    version: Any = None


class IssueVaultTemporaryCredentialsBody(GeneratedModel):
    access_mode: Any = Field(default=None, alias="accessMode")
    ttl_seconds: int | None = Field(default=None, alias="ttlSeconds")


class JwksDocument(GeneratedModel):
    keys: list[dict[str, Any]] | None = None


class KeyCreateResponse(GeneratedModel):
    key: Any = None
    secret: str | None = None


class KeyDeleteResponse(GeneratedModel):
    status: str | None = None


class KeyListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    keys: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class LegalConsentPolicy(GeneratedModel):
    privacy_policy_url: str | None = Field(default=None, alias="privacyPolicyUrl")
    privacy_policy_version: str | None = Field(default=None, alias="privacyPolicyVersion")
    terms_url: str | None = Field(default=None, alias="termsUrl")
    terms_version: str | None = Field(default=None, alias="termsVersion")


class ListScheduledIdleWindowsResponse(GeneratedModel):
    windows: list[Any] | None = None


class LlmReceipt(GeneratedModel):
    cache_hit: bool | None = None
    cache_reason: str | None = None
    call_id: str | None = None
    call_kind: str | None = None
    graph_cache_hit: bool | None = None
    latency_ms: float | None = None
    model_tier: Any = None
    router_decision: str | None = None
    system_cache_hit: bool | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None


class LoadStateRequest(GeneratedModel):
    checkpoint_uri: str | None = None
    operation_id: Any = None
    restore_optimizer: bool | None = None


class LustreResizeRequest(GeneratedModel):
    new_capacity_gib: int | None = None
    requested_tier_mbps_per_tib: Any = None


class ManagedSSHKeysRequest(GeneratedModel):
    public_keys: list[str] | None = None


class MarketplaceGaReadinessResponse(GeneratedModel):
    all_packs_ga_ready: bool | None = Field(default=None, alias="allPacksGaReady")
    decontamination_verified_count: int | None = Field(default=None, alias="decontaminationVerifiedCount")
    default_sandbox_runtime: Any = Field(default=None, alias="defaultSandboxRuntime")
    packs: list[dict[str, Any]] | None = None
    public_verifier_environment_count: int | None = Field(default=None, alias="publicVerifierEnvironmentCount")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    total_signed_templates: int | None = Field(default=None, alias="totalSignedTemplates")
    vertical_count: int | None = Field(default=None, alias="verticalCount")
    verticals: list[str] | None = None


class MarketplaceHostPricingResponse(GeneratedModel):
    host_id: Any = Field(default=None, alias="hostId")
    units: list[dict[str, Any]] | None = None


class MarketplaceServerLeaseResponse(GeneratedModel):
    lease_id: Any = Field(default=None, alias="leaseId")
    server_unit_id: Any = Field(default=None, alias="serverUnitId")
    started_at: Any = Field(default=None, alias="startedAt")
    status: str | None = None


class MarketplaceServerRecord(GeneratedModel):
    gpu_count: Any = Field(default=None, alias="gpuCount")
    gpu_type: Any = Field(default=None, alias="gpuType")
    hourly_rate_usd: Any = Field(default=None, alias="hourlyRateUsd")
    id: Any = None
    region: Any = None
    server_unit_id: Any = Field(default=None, alias="serverUnitId")
    status: Any = None


class MarketplaceServersResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    servers: list[Any] | None = None


class Member(GeneratedModel):
    id: str | None = None
    name: str | None = None


class ModelArtifactRecord(GeneratedModel):
    adapter_uri: Any = Field(default=None, alias="adapterUri")
    artifact_id: str | None = Field(default=None, alias="artifactId")
    artifact_uri: str | None = Field(default=None, alias="artifactUri")
    base_model: str | None = Field(default=None, alias="baseModel")
    metrics: Any = None
    source_job_id: Any = Field(default=None, alias="sourceJobId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    tuning_mode: str | None = Field(default=None, alias="tuningMode")


class ModelCapabilityRequirements(GeneratedModel):
    require_architecture: bool | None = None
    require_chat_template: bool | None = None
    require_license: bool | None = None
    require_tokenizer: bool | None = None
    require_topology: bool | None = None
    version: int | None = None


class ModelCatalogEntry(GeneratedModel):
    capabilities: list[str] | None = None
    compute: Any = None
    context_window: Any = Field(default=None, alias="contextWindow")
    default_profile: Any = Field(default=None, alias="defaultProfile")
    description: str | None = None
    display_name: str | None = Field(default=None, alias="displayName")
    effective_context_window: Any = Field(default=None, alias="effectiveContextWindow")
    hosting_provider: Any = Field(default=None, alias="hostingProvider")
    id: str | None = None
    kind: Any = None
    lane: Any = None
    license: Any = None
    parameters: Any = None
    recommended_objectives: Any = Field(default=None, alias="recommendedObjectives")
    routing_guardrail: Any = Field(default=None, alias="routingGuardrail")
    tier: str | None = None
    training_role: Any = Field(default=None, alias="trainingRole")
    vetted_tier: Any = Field(default=None, alias="vettedTier")
    weights: Any = None


class ModelCatalogResponse(GeneratedModel):
    models: list[Any] | None = None


class ModelInput(GeneratedModel):
    chunks: list[Any] | None = None


class ModelStorageSpec(GeneratedModel):
    cmek_key_uri: Any = Field(default=None, alias="cmekKeyUri")
    kv_offload_tier: str | None = Field(default=None, alias="kvOffloadTier")
    lora_adapter_ref: Any = Field(default=None, alias="loraAdapterRef")
    weight_cache_tier: str | None = Field(default=None, alias="weightCacheTier")


class MsspFleetRollbackRequest(GeneratedModel):
    child_org_ids: Any = None
    reason: str | None = None


class MsspFleetUpgradeRequest(GeneratedModel):
    child_org_ids: Any = None
    observed_canary_error_rate: Any = None
    observed_canary_eval_pass_rate: Any = None
    stage: str | None = None
    target_version: str | None = None


class MsspPublishPrivateTemplateResponse(GeneratedModel):
    canonical_digest: Any = Field(default=None, alias="canonicalDigest")
    derived_from_template_id: Any = Field(default=None, alias="derivedFromTemplateId")
    partner_org_id: str | None = Field(default=None, alias="partnerOrgId")
    template_id: str | None = Field(default=None, alias="templateId")
    version: str | None = None


class MsspRegisterClientRequest(GeneratedModel):
    active_version: str | None = None
    canary_wave: str | None = None
    clickhouse_partition_isolated: bool | None = None
    client_display_name: str | None = None
    client_org_id: str | None = None
    installation_id: str | None = None
    ioc_grounding_blocks: int | None = None
    kms_dek_key_version: str | None = None
    monthly_hive_acu: float | None = None
    monthly_lake_storage_gib: float | None = None
    monthly_ocsf_ingest_gib: float | None = None
    monthly_wholesale_cogs_usd: float | None = None
    pending_critical_alerts: int | None = None
    rls_verified: bool | None = None
    roe_attestation_id: str | None = None
    storage_bucket_scope: str | None = None
    template_id: str | None = None


class MsspWhiteLabelDossierResponse(GeneratedModel):
    child_org_id: Any = Field(default=None, alias="childOrgId")
    generated_at_utc: Any = Field(default=None, alias="generatedAtUtc")
    partner_org_id: Any = Field(default=None, alias="partnerOrgId")
    sections: Any = None


class NonGenerativeEvalRequest(GeneratedModel):
    candidate_output: str | None = Field(default=None, alias="candidateOutput")
    choices: list[str] | None = None
    model: str | None = None
    output_kind: str | None = Field(default=None, alias="outputKind")
    prompt: str | None = None
    rubric: str | None = None
    scorer_mode: str | None = Field(default=None, alias="scorerMode")


class NonGenerativeEvalResponse(GeneratedModel):
    choice_probabilities: Any = Field(default=None, alias="choiceProbabilities")
    confidence: Any = None
    created_at: str | None = Field(default=None, alias="createdAt")
    id: str | None = None
    input_tokens: int | None = Field(default=None, alias="inputTokens")
    latency_ms: int | None = Field(default=None, alias="latencyMs")
    model: str | None = None
    model_revision: Any = Field(default=None, alias="modelRevision")
    opendetector_scoping_note: Any = Field(default=None, alias="opendetectorScopingNote")
    output_kind: str | None = Field(default=None, alias="outputKind")
    output_tokens: int | None = Field(default=None, alias="outputTokens")
    score: float | None = None
    scorer_mode: str | None = Field(default=None, alias="scorerMode")
    verdict_bool: Any = Field(default=None, alias="verdictBool")
    verdict_choice: Any = Field(default=None, alias="verdictChoice")


class OAuthTokenRequest(GeneratedModel):
    audience: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    grant_type: str | None = None
    scope: str | None = None
    subject_token: str | None = None
    subject_token_type: str | None = None


class OAuthTokenResponse(GeneratedModel):
    access_token: str | None = None
    expires_in: int | None = None
    scope: str | None = None
    token_type: str | None = None


class Observability(GeneratedModel):
    can_manage: bool | None = Field(default=None, alias="canManage")
    public_grafana: bool | None = Field(default=None, alias="publicGrafana")
    status: str | None = None
    url: Any = None


class OcsfBucketPullRequest(GeneratedModel):
    archive_to_cold_parquet: bool | None = None
    bucket_uri: str | None = None
    external_subscription_id: Any = None
    source_tier: str | None = None


class OcsfIngestBatchRequest(GeneratedModel):
    archive_to_cold_parquet: bool | None = None
    events: list[dict[str, Any]] | None = None
    external_subscription_id: Any = None
    pipeline_mode: str | None = None
    source_tier: str | None = None


class OmniRuntimeStatusResponse(GeneratedModel):
    cas_store_backend: Any = None
    last_replicas_epoch_id: Any = None
    live_supply_sources: Any = None
    mode: str | None = None
    offers_count: Any = None
    shadow_decisions: Any = None
    stuck_releasing_leases: Any = None
    supply_epoch_id: Any = None
    verified_snapshot_present: Any = None


class OnDemandAllocationsListResponse(GeneratedModel):
    allocations: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class OnDemandGpuSkuSpec(GeneratedModel):
    allowed_counts: list[int] | None = Field(default=None, alias="allowedCounts")
    availability_state: str | None = Field(default=None, alias="availabilityState")
    guardrail_note: Any = Field(default=None, alias="guardrailNote")
    hourly_rate_usd: float | None = Field(default=None, alias="hourlyRateUsd")
    max_gpus: int | None = Field(default=None, alias="maxGpus")
    min_gpus: int | None = Field(default=None, alias="minGpus")
    name: str | None = None
    region: str | None = None
    self_serve_eligible: bool | None = Field(default=None, alias="selfServeEligible")
    sku_id: str | None = Field(default=None, alias="skuId")
    vram_gb: int | None = Field(default=None, alias="vramGb")
    waterfall_tiers: list[str] | None = Field(default=None, alias="waterfallTiers")


class OnDemandLaunchRecord(GeneratedModel):
    billed_amount_usd: float | None = Field(default=None, alias="billedAmountUsd")
    billing_ended_at: Any = Field(default=None, alias="billingEndedAt")
    billing_started_at: Any = Field(default=None, alias="billingStartedAt")
    consumed_gpu_hours: float | None = Field(default=None, alias="consumedGpuHours")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    hourly_rate_usd: float | None = Field(default=None, alias="hourlyRateUsd")
    id: str | None = None
    image_pull_billed_usd: float | None = Field(default=None, alias="imagePullBilledUsd")
    machine_shape: str | None = Field(default=None, alias="machineShape")
    name: str | None = None
    ready_at: Any = Field(default=None, alias="readyAt")
    region: str | None = None
    selected_waterfall_tier: str | None = Field(default=None, alias="selectedWaterfallTier")
    sku_id: str | None = Field(default=None, alias="skuId")
    ssh_command: str | None = Field(default=None, alias="sshCommand")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    unconfirmed_since: Any = Field(default=None, alias="unconfirmedSince")


class OnDemandLaunchRequest(GeneratedModel):
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    image: str | None = None
    name: str | None = None
    region: str | None = None
    sku_id: str | None = Field(default=None, alias="skuId")
    ssh_public_key: Any = Field(default=None, alias="sshPublicKey")


class OnDemandSkusListResponse(GeneratedModel):
    skus: list[Any] | None = None


class OnboardingStatusResponse(GeneratedModel):
    completed: bool | None = None
    invite_only: Any = Field(default=None, alias="inviteOnly")


class OpenAIBatchListResponse(GeneratedModel):
    data: list[Any] | None = None
    first_id: Any = None
    has_more: bool | None = None
    last_id: Any = None
    object: str | None = None


class OpenAIFileDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    id: str | None = None
    object: str | None = None


class OpenAIModelListResponse(GeneratedModel):
    data: list[Any] | None = None
    object: str | None = None


class OpenAIModelObject(GeneratedModel):
    created: Any = None
    id: str | None = None
    object: str | None = None
    owned_by: Any = None


class OpenIdConfiguration(GeneratedModel):
    grant_types_supported: list[str] | None = None
    issuer: str | None = None
    jwks_uri: str | None = None
    registration_endpoint: str | None = None
    scopes_supported: list[str] | None = None
    token_endpoint: str | None = None


class OpenRouterModelsResponse(GeneratedModel):
    data: list[dict[str, Any]] | None = None


class OpenShellK8sBundleResponse(GeneratedModel):
    declarative_policy: Any = Field(default=None, alias="declarativePolicy")


class OpenShellPolicySpec(GeneratedModel):
    air_gapped: bool | None = Field(default=None, alias="airGapped")
    allowed_egress_domains: list[str] | None = Field(default=None, alias="allowedEgressDomains")
    block_private_metadata: bool | None = Field(default=None, alias="blockPrivateMetadata")
    enabled: bool | None = None
    opaque_secret_headers: list[str] | None = Field(default=None, alias="opaqueSecretHeaders")


class OpenShellProverVerifyResponse(GeneratedModel):
    findings: list[dict[str, Any]] | None = None
    proposed_rule: Any = Field(default=None, alias="proposedRule")
    verdict: Any = None
    verified: bool | None = None


class OpenShellTelemetryResponse(GeneratedModel):
    active_sandboxes: int | None = Field(default=None, alias="activeSandboxes")
    pools: list[dict[str, Any]] | None = None
    status: str | None = None


class OptimStepRequest(GeneratedModel):
    adam_params: Any = None
    operation_id: Any = None


class OrgAuditLogConfigResponse(GeneratedModel):
    active_sink_count: int | None = Field(default=None, alias="activeSinkCount")
    available_categories: list[str] | None = Field(default=None, alias="availableCategories")
    flush_interval_seconds: Any = Field(default=None, alias="flushIntervalSeconds")
    include_categories: list[str] | None = Field(default=None, alias="includeCategories")
    retention_days: Any = Field(default=None, alias="retentionDays")
    streaming_enabled: bool | None = Field(default=None, alias="streamingEnabled")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: Any = Field(default=None, alias="updatedAt")
    verified_sink_count: int | None = Field(default=None, alias="verifiedSinkCount")
    writer_service_account_email: Any = Field(default=None, alias="writerServiceAccountEmail")


class OrgAuditLogEventsResponse(GeneratedModel):
    count: int | None = None
    events: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    tenant_id: str | None = Field(default=None, alias="tenantId")


class OrgAuditLogFlushResponse(GeneratedModel):
    deliveries: list[dict[str, Any]] | None = None
    streaming_enabled: bool | None = Field(default=None, alias="streamingEnabled")
    tenant_id: str | None = Field(default=None, alias="tenantId")


class OrgAuditLogIngestResponse(GeneratedModel):
    accepted: int | None = None
    status: str | None = None
    tenant_id: Any = Field(default=None, alias="tenantId")


class OrgAuditLogSinkDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    id: str | None = None
    name: Any = None


class OrgAuditLogSinkRecord(GeneratedModel):
    config: dict[str, Any] | None = None
    id: str | None = None
    last_error: Any = Field(default=None, alias="lastError")
    last_verified_at: Any = Field(default=None, alias="lastVerifiedAt")
    name: str | None = None
    sink_type: str | None = Field(default=None, alias="sinkType")
    status: Any = None
    tenant_id: Any = Field(default=None, alias="tenantId")
    verified: Any = None


class OrgAuditLogSinksResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    sinks: list[Any] | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")


class OrganizationEnrollmentDisclosures(GeneratedModel):
    gdpr: Any = None
    lgpd: Any = None


class OrganizationEnrollmentPolicy(GeneratedModel):
    allowed_countries: Any = Field(default=None, alias="allowedCountries")
    default_region: str | None = Field(default=None, alias="defaultRegion")
    default_residency_mode: str | None = Field(default=None, alias="defaultResidencyMode")
    disclosures: Any = None
    existing_external_org_id: Any = Field(default=None, alias="existingExternalOrgId")
    existing_organization_id: Any = Field(default=None, alias="existingOrganizationId")
    has_organization: bool | None = Field(default=None, alias="hasOrganization")
    legal_consent: Any = Field(default=None, alias="legalConsent")
    recommended_eu_countries: list[str] | None = Field(default=None, alias="recommendedEuCountries")
    zones: list[Any] | None = None


class OrganizationResidencyPolicy(GeneratedModel):
    account_residency_mode: str | None = Field(default=None, alias="accountResidencyMode")
    data_residency_region: str | None = Field(default=None, alias="dataResidencyRegion")
    explicit_cross_region_allowed: bool | None = Field(default=None, alias="explicitCrossRegionAllowed")
    home_cell: str | None = Field(default=None, alias="homeCell")
    home_compute_region: str | None = Field(default=None, alias="homeComputeRegion")
    locked_by_compliance_policy: bool | None = Field(default=None, alias="lockedByCompliancePolicy")
    organization_id: str | None = Field(default=None, alias="organizationId")


class OrganizationSettingsResponse(GeneratedModel):
    id: Any = None
    name: Any = None
    slug: Any = None


class OrganizationSettingsUpdate(GeneratedModel):
    name: str | None = None


class PackReceipt(GeneratedModel):
    closure_order: list[str] | None = None
    manifest_versions: list[str] | None = None
    packs_declared: list[str] | None = None
    packs_resolved: list[str] | None = None
    tool_packs: dict[str, Any] | None = None
    tools_resolved: list[str] | None = None


class ParkSessionRequest(GeneratedModel):
    operation_id: Any = None
    reason: str | None = None


class PartialBatchAccounting(GeneratedModel):
    billable_completion_tokens: int | None = Field(default=None, alias="billableCompletionTokens")
    billable_prompt_tokens: int | None = Field(default=None, alias="billablePromptTokens")
    billable_tokens: int | None = Field(default=None, alias="billableTokens")
    completed: int | None = None
    dropped_stale: int | None = Field(default=None, alias="droppedStale")
    failed: int | None = None
    requested: int | None = None
    staleness_violations: int | None = Field(default=None, alias="stalenessViolations")


class PartnerCanaryObservationBody(GeneratedModel):
    acu_burn_ratio: Any = None
    client_org_id: str | None = None
    error_rate: Any = None
    observed_version: str | None = None
    p95_latency_regression_pct: Any = None
    shadow_agreement_rate: Any = None


class PartnerFleetClientEnrollBody(GeneratedModel):
    active_prod_deployments: int | None = None
    active_version: str | None = None
    canary_wave: str | None = None
    client_display_name: str | None = None
    client_org_id: str | None = None
    compute_placement: str | None = None
    installation_id: str | None = None
    kms_dek_key_version: str | None = None
    monthly_hive_acu: Any = None
    monthly_non_gen_eval_calls: int | None = None
    monthly_sandbox_vcpu_hours: Any = None
    monthly_traces_gib: Any = None
    monthly_wholesale_cogs_usd: Any = None
    rls_nobybassrls_verified: bool | None = None
    roe_attestation_id: str | None = None
    storage_bucket_scope: str | None = None
    template_id: str | None = None


class PartnerFleetClientResponse(GeneratedModel):
    active_version: Any = Field(default=None, alias="activeVersion")
    canary_wave: Any = Field(default=None, alias="canaryWave")
    client_display_name: Any = Field(default=None, alias="clientDisplayName")
    client_org_id: Any = Field(default=None, alias="clientOrgId")
    isolation_valid: Any = Field(default=None, alias="isolationValid")
    partner_org_id: Any = Field(default=None, alias="partnerOrgId")
    template_id: Any = Field(default=None, alias="templateId")


class PartnerFleetOverviewResponse(GeneratedModel):
    all_clients_isolated: Any = Field(default=None, alias="allClientsIsolated")
    clients: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    managed_client_count: int | None = Field(default=None, alias="managedClientCount")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    partner_org_id: str | None = Field(default=None, alias="partnerOrgId")
    total_monthly_wholesale_cogs_usd: Any = Field(default=None, alias="totalMonthlyWholesaleCogsUsd")


class PartnerFleetRollbackBody(GeneratedModel):
    bad_version: str | None = None
    reason: str | None = None
    template_id: str | None = None


class PartnerFleetRolloutResponse(GeneratedModel):
    decision: Any = None
    partner_org_id: Any = Field(default=None, alias="partnerOrgId")
    rolled_back_client_org_ids: list[str] | None = Field(default=None, alias="rolledBackClientOrgIds")
    synced_hosted_app_slugs: list[str] | None = Field(default=None, alias="syncedHostedAppSlugs")
    target_version: Any = Field(default=None, alias="targetVersion")
    template_id: Any = Field(default=None, alias="templateId")
    upgraded_client_org_ids: list[str] | None = Field(default=None, alias="upgradedClientOrgIds")


class PartnerFleetTwinDryRunResponse(GeneratedModel):
    partner_org_id: str | None = Field(default=None, alias="partnerOrgId")
    passed: bool | None = None
    recorded_at_utc: Any = Field(default=None, alias="recordedAtUtc")
    target_version: str | None = Field(default=None, alias="targetVersion")
    template_id: str | None = Field(default=None, alias="templateId")


class PartnerFleetUpgradeBody(GeneratedModel):
    target_version: str | None = None
    template_id: str | None = None
    wave: str | None = None


class PartnerHostTelemetryPayload(GeneratedModel):
    accelerator_type: str | None = Field(default=None, alias="acceleratorType")
    cgroup_v2_controllers_present: bool | None = Field(default=None, alias="cgroupV2ControllersPresent")
    container_runtime: str | None = Field(default=None, alias="containerRuntime")
    datacenter_id: str | None = Field(default=None, alias="datacenterId")
    datacenter_iso27001_soc2_vetted: bool | None = Field(default=None, alias="datacenterIso27001Soc2Vetted")
    dcgm_level3_passed: bool | None = Field(default=None, alias="dcgmLevel3Passed")
    ecc_uncorrectable_errors: int | None = Field(default=None, alias="eccUncorrectableErrors")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    host_id: str | None = Field(default=None, alias="hostId")
    node_ip: str | None = Field(default=None, alias="nodeIp")
    nvlink_or_roce_healthy: bool | None = Field(default=None, alias="nvlinkOrRoceHealthy")
    pcie_bandwidth_gbps: float | None = Field(default=None, alias="pcieBandwidthGbps")
    secure_boot_verified: bool | None = Field(default=None, alias="secureBootVerified")
    vastai_kaalia_purged: bool | None = Field(default=None, alias="vastaiKaaliaPurged")


class PartnerNodeHeartbeatRequest(GeneratedModel):
    nccl_bus_bw_gbps: float | None = Field(default=None, alias="ncclBusBwGbps")
    uncorrectable_ecc_errors: int | None = Field(default=None, alias="uncorrectableEccErrors")
    xid_fatal_errors: int | None = Field(default=None, alias="xidFatalErrors")


class PartnerNodeListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    partner_nodes: list[Any] | None = Field(default=None, alias="partnerNodes")


class PartnerNodeRecord(GeneratedModel):
    availability_window: str | None = Field(default=None, alias="availabilityWindow")
    created_at: str | None = Field(default=None, alias="createdAt")
    floor_price_usd_per_gpu_hour: float | None = Field(default=None, alias="floorPriceUsdPerGpuHour")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: str | None = Field(default=None, alias="gpuType")
    id: str | None = None
    provider_name: str | None = Field(default=None, alias="providerName")
    quarantine_reason: Any = Field(default=None, alias="quarantineReason")
    region: str | None = None
    settled_payout_usd: float | None = Field(default=None, alias="settledPayoutUsd")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    vcluster_private_node_id: str | None = Field(default=None, alias="vclusterPrivateNodeId")
    verdict: Any = None


class PartnerNodeWithdrawResponse(GeneratedModel):
    id: str | None = None
    provider_name: str | None = Field(default=None, alias="providerName")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    withdrawn: bool | None = None
    withdrawn_at: str | None = Field(default=None, alias="withdrawnAt")


class PartnerPrivateTemplatePublishRequest(GeneratedModel):
    base_template_id: str | None = None
    display_name: str | None = None
    partner_template_slug: str | None = None
    summary: str | None = None
    version: str | None = None


class PartnerTwinDryRunBody(GeneratedModel):
    contract_tests_passed: bool | None = None
    grounding_100pct_verified: bool | None = None
    target_version: str | None = None
    template_id: str | None = None
    twin_id: str | None = None
    zero_raw_secrets_verified: bool | None = None


class PauseTrainingJobRequest(GeneratedModel):
    reason: Any = None


class PendingPodCleanupRecord(GeneratedModel):
    attempt: int | None = None
    backend_target: str | None = Field(default=None, alias="backendTarget")
    cluster_endpoint: Any = Field(default=None, alias="clusterEndpoint")
    cluster_id: Any = Field(default=None, alias="clusterId")
    event_id: str | None = Field(default=None, alias="eventId")
    marketplace_lease_id: Any = Field(default=None, alias="marketplaceLeaseId")
    namespace: str | None = None
    node_name: str | None = Field(default=None, alias="nodeName")
    pod_name: str | None = Field(default=None, alias="podName")
    region: Any = None
    runtime_pod_id: Any = Field(default=None, alias="runtimePodId")
    tcp_route_ids: list[str] | None = Field(default=None, alias="tcpRouteIds")
    tunnel_ids: list[str] | None = Field(default=None, alias="tunnelIds")


class PinnedRolloutRequest(GeneratedModel):
    block_network: bool | None = Field(default=None, alias="blockNetwork")
    group_size: int | None = Field(default=None, alias="groupSize")
    max_staleness_lag: int | None = Field(default=None, alias="maxStalenessLag")
    max_tokens: int | None = Field(default=None, alias="maxTokens")
    metadata: dict[str, Any] | None = None
    model: str | None = None
    policy_revision_id: str | None = Field(default=None, alias="policyRevisionId")
    policy_version: int | None = Field(default=None, alias="policyVersion")
    pool_id: Any = Field(default=None, alias="poolId")
    rollout_engine: Any = Field(default=None, alias="rolloutEngine")
    rollout_pool_url: Any = Field(default=None, alias="rolloutPoolUrl")
    run_id: str | None = Field(default=None, alias="runId")
    sandbox_runtime: str | None = Field(default=None, alias="sandboxRuntime")
    tasks: list[Any] | None = None
    temperature: float | None = None
    tenant_id: Any = Field(default=None, alias="tenantId")
    top_p: float | None = Field(default=None, alias="topP")


class PinnedRolloutTask(GeneratedModel):
    ground_truth: Any = Field(default=None, alias="groundTruth")
    group_id: str | None = Field(default=None, alias="groupId")
    max_turns: int | None = Field(default=None, alias="maxTurns")
    metadata: dict[str, Any] | None = None
    prompt: str | None = None
    sibling_index: int | None = Field(default=None, alias="siblingIndex")
    task_id: str | None = Field(default=None, alias="taskId")
    tools: list[str] | None = None


class PlacementSelectorPayload(GeneratedModel):
    cloud: str | None = None
    regions: list[str] | None = None
    zone: str | None = None
    zone_pin: Any = None


class PolicyRevisionSyncReceipt(GeneratedModel):
    model: str | None = None
    policy_version: int | None = Field(default=None, alias="policyVersion")
    receipt_sha256: str | None = Field(default=None, alias="receiptSha256")
    replica_acks: list[dict[str, Any]] | None = Field(default=None, alias="replicaAcks")
    revision_id: str | None = Field(default=None, alias="revisionId")
    revision_sha256: str | None = Field(default=None, alias="revisionSha256")
    rolled_back: bool | None = Field(default=None, alias="rolledBack")
    run_id: str | None = Field(default=None, alias="runId")
    status: str | None = None
    synced_at: str | None = Field(default=None, alias="syncedAt")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    transport: str | None = None


class PolicyRevisionSyncRequest(GeneratedModel):
    delta_uri: Any = Field(default=None, alias="deltaUri")
    model: str | None = None
    nixl_descriptors: list[dict[str, Any]] | None = Field(default=None, alias="nixlDescriptors")
    policy_version: int | None = Field(default=None, alias="policyVersion")
    pool_id: Any = Field(default=None, alias="poolId")
    previous_revision_id: Any = Field(default=None, alias="previousRevisionId")
    previous_weights_uri: Any = Field(default=None, alias="previousWeightsUri")
    replica_urls: list[str] | None = Field(default=None, alias="replicaUrls")
    rollout_engine: str | None = Field(default=None, alias="rolloutEngine")
    rollout_pool_url: Any = Field(default=None, alias="rolloutPoolUrl")
    run_id: str | None = Field(default=None, alias="runId")
    tenant_id: Any = Field(default=None, alias="tenantId")
    transport: str | None = None
    weights_uri: str | None = Field(default=None, alias="weightsUri")


class PrepReceipt(GeneratedModel):
    latency_ms: float | None = None
    reason: str | None = None
    status: Any = None
    step: str | None = None


class PrepaidBalanceSnapshot(GeneratedModel):
    activated: bool | None = None
    balance_cents: Any = None
    can_manage_billing: bool | None = None
    currency: str | None = None
    maximum_top_up_cents: Any = None
    minimum_top_up_cents: Any = None
    top_ups: list[Any] | None = None


class PrepaidTopUpRecord(GeneratedModel):
    amount_cents: int | None = None
    created_at: str | None = None
    id: str | None = None
    payment_url: Any = None
    status: str | None = None


class PresignVaultUploadBody(GeneratedModel):
    content_type: str | None = Field(default=None, alias="contentType")
    filename: str | None = None
    ttl_seconds: int | None = Field(default=None, alias="ttlSeconds")


class PretrainJobRequest(GeneratedModel):
    base_model: str | None = Field(default=None, alias="baseModel")
    batch_size: int | None = Field(default=None, alias="batchSize")
    checkpoint_every_steps: Any = Field(default=None, alias="checkpointEverySteps")
    checkpoint_tier_config: Any = Field(default=None, alias="checkpointTierConfig")
    corpus_uri: str | None = Field(default=None, alias="corpusUri")
    dataset_credential_ref: Any = Field(default=None, alias="datasetCredentialRef")
    dataset_id: Any = Field(default=None, alias="datasetId")
    distributed: Any = None
    engine: str | None = None
    global_batch_size: Any = Field(default=None, alias="globalBatchSize")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: Any = Field(default=None, alias="gpuType")
    kueue_queue: Any = Field(default=None, alias="kueueQueue")
    learning_rate: float | None = Field(default=None, alias="learningRate")
    max_seq_length: int | None = Field(default=None, alias="maxSeqLength")
    max_steps: int | None = Field(default=None, alias="maxSteps")
    node_count: int | None = Field(default=None, alias="nodeCount")
    orchestrator: str | None = None
    output_credential_ref: Any = Field(default=None, alias="outputCredentialRef")
    output_uri: str | None = Field(default=None, alias="outputUri")
    promotion_profile: Any = Field(default=None, alias="promotionProfile")
    require8rail_rocev2: bool | None = Field(default=None, alias="require8railRocev2")
    resume_from_checkpoint: Any = Field(default=None, alias="resumeFromCheckpoint")
    tas_preferred_topology: Any = Field(default=None, alias="tasPreferredTopology")
    tas_required_topology: Any = Field(default=None, alias="tasRequiredTopology")


class PrewarmReadinessProbeSpec(GeneratedModel):
    http_get: str | None = Field(default=None, alias="httpGet")
    port: int | None = None
    timeout_seconds: Any = Field(default=None, alias="timeoutSeconds")


class PrewarmSnapshotStatus(GeneratedModel):
    cloud: Any = None
    created_at: Any = Field(default=None, alias="createdAt")
    driver_major: Any = Field(default=None, alias="driverMajor")
    region: Any = None
    sku: str | None = None
    snapshot_id: Any = Field(default=None, alias="snapshotId")
    status: str | None = None


class PrewarmSpec(GeneratedModel):
    enabled: bool | None = None
    readiness_probe: Any = Field(default=None, alias="readinessProbe")
    target_skus: list[str] | None = Field(default=None, alias="targetSkus")


class PrimitiveAdamParams(GeneratedModel):
    beta1: float | None = None
    beta2: float | None = None
    eps: float | None = None
    grad_clip_norm: float | None = None
    learning_rate: float | None = None
    lora_plus_lr_ratio: float | None = None
    weight_decay: float | None = None


class PrimitiveBatchRef(GeneratedModel):
    batch_sha256: str | None = None
    batch_uri: str | None = None
    byte_size: int | None = None
    estimated_input_tokens: int | None = None
    estimated_target_tokens: int | None = None
    format: str | None = None
    num_datums: int | None = None


class PrimitiveCapabilitiesResponse(GeneratedModel):
    backends: list[dict[str, Any]] | None = None
    default_backend: Any = None
    max_inline_batch_bytes: Any = None


class PrimitiveCheckpointRecord(GeneratedModel):
    adapter_name: Any = None
    base_model: str | None = None
    base_model_revision: Any = None
    checkpoint_id: str | None = None
    created_at: float | None = None
    dataset_policy_hash: Any = None
    dsse_signature_ref: Any = None
    gc_expires_at: Any = None
    kind: str | None = None
    manifest_sha256: str | None = None
    metadata: dict[str, Any] | None = None
    session_id: str | None = None
    step: int | None = None
    storage_uri: str | None = None
    tenant_id: str | None = None


class PrimitiveCheckpointsListResponse(GeneratedModel):
    checkpoints: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    session_id: Any = None


class PrimitiveDatum(GeneratedModel):
    advantages: Any = None
    input_tokens: Any = None
    logprobs: Any = None
    model_input: Any = None
    ref_logprobs: Any = None
    rejected_input_tokens: Any = None
    rejected_target_tokens: Any = None
    rejected_weights: Any = None
    target_tokens: Any = None
    weights: Any = None


class PrimitiveFutureRecord(GeneratedModel):
    completed_at: Any = None
    created_at: float | None = None
    error: Any = None
    future_id: str | None = None
    idempotency_key: Any = None
    operation: str | None = None
    payload_sha256: Any = None
    payload_uri: Any = None
    result: Any = None
    seq_no: Any = None
    session_id: str | None = None
    started_at: Any = None
    status: str | None = None
    tenant_id: str | None = None
    token_usage: Any = None


class PrimitiveFuturesListResponse(GeneratedModel):
    futures: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    session_id: Any = None


class PrimitiveLoRAConfig(GeneratedModel):
    alpha: Any = None
    dropout: float | None = None
    freeze_moe_router: bool | None = None
    gradient_checkpointing: bool | None = None
    max_seq_length: int | None = None
    precision: str | None = None
    rank: int | None = None
    seed: int | None = None
    train_attn: bool | None = None
    train_mlp: bool | None = None
    train_unembed: bool | None = None


class PrimitiveParkRequest(GeneratedModel):
    reason: Any = None


class PrimitiveResumeRequest(GeneratedModel):
    checkpoint_uri: Any = None


class PrimitiveSessionRecord(GeneratedModel):
    backend: Any = None
    base_model: Any = None
    base_model_revision: Any = None
    optimizer_step: Any = None
    region: Any = None
    session_id: str | None = None
    status: str | None = None
    tenant_id: Any = None
    training_client_id: Any = None
    tuning_mode: Any = None


class PrimitiveSessionsListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    sessions: list[Any] | None = None


class PrimitiveTokenUsage(GeneratedModel):
    estimated_cost_usd: float | None = None
    gpu_seconds_internal: float | None = None
    sample_completion_tokens: int | None = None
    sample_prompt_tokens: int | None = None
    train_input_tokens: int | None = None
    train_target_tokens: int | None = None


class PrivatePackListProxyResponse(GeneratedModel):
    packs: list[Any] | None = None


class PrivatePackManifestModel(GeneratedModel):
    dependencies: list[str] | None = None
    description: str | None = None
    name: str | None = None
    signature: str | None = None
    tools: list[Any] | None = None
    version: str | None = None


class PrivatePackProxyResponse(GeneratedModel):
    created_at: str | None = None
    manifest: Any = None
    owner_tenant_id: str | None = None
    published_by: str | None = None
    visibility: str | None = None


class PrivatePackToolRefModel(GeneratedModel):
    name: str | None = None
    scoped: bool | None = None
    source: str | None = None
    version: str | None = None


class PromoteAdapterRequest(GeneratedModel):
    adapter_uri: str | None = Field(default=None, alias="adapterUri")
    artifact_id: str | None = Field(default=None, alias="artifactId")
    base_model: str | None = Field(default=None, alias="baseModel")
    name: str | None = None
    profile: str | None = None


class PromoteAgentArtifactBody(GeneratedModel):
    artifact_id: str | None = Field(default=None, alias="artifactId")


class PromoteArtifactRequest(GeneratedModel):
    adapter_name: Any = Field(default=None, alias="adapterName")
    artifact_id: Any = Field(default=None, alias="artifactId")
    mode: str | None = None
    target_profile: str | None = Field(default=None, alias="targetProfile")


class PromoteCorrectionResponse(GeneratedModel):
    app_slug: Any = Field(default=None, alias="appSlug")
    artifact_kind: Any = None
    attestation: Any = None
    canonical_digest: Any = None
    correction: Any = None
    correction_id: Any = Field(default=None, alias="correctionId")
    eval_report: Any = None
    flow_id: Any = Field(default=None, alias="flowId")
    promoted: bool | None = None


class PromoteTraceRequest(GeneratedModel):
    corrected_completion: Any = Field(default=None, alias="correctedCompletion")
    partition: Any = None
    require_training_opt_in: bool | None = Field(default=None, alias="requireTrainingOptIn")
    target_kind: str | None = Field(default=None, alias="targetKind")
    target_name: str | None = Field(default=None, alias="targetName")


class PromoteTraceResponse(GeneratedModel):
    axiom_dataset_policy_hash: str | None = Field(default=None, alias="axiomDatasetPolicyHash")
    created_at: str | None = Field(default=None, alias="createdAt")
    dataset_id: Any = Field(default=None, alias="datasetId")
    family_id: str | None = Field(default=None, alias="familyId")
    partition: str | None = None
    promotion_id: str | None = Field(default=None, alias="promotionId")
    status: str | None = None
    target_kind: str | None = Field(default=None, alias="targetKind")
    target_name: str | None = Field(default=None, alias="targetName")
    trace_id: str | None = Field(default=None, alias="traceId")


class ProvisionDedicatedVClusterRequest(GeneratedModel):
    force_reconcile: bool | None = None


class PublicCopyProfile(GeneratedModel):
    ai_term: str | None = Field(default=None, alias="aiTerm")
    ai_terminology: str | None = Field(default=None, alias="aiTerminology")
    country: Any = None
    is_us_english: bool | None = Field(default=None, alias="isUsEnglish")
    language: str | None = None
    locale: str | None = None
    terminology_overrides: dict[str, Any] | None = Field(default=None, alias="terminologyOverrides")
    us_english_superintelligence: bool | None = Field(default=None, alias="usEnglishSuperintelligence")


class PublicKeyMetadata(GeneratedModel):
    can_manage: Any = Field(default=None, alias="canManage")
    created_at: str | None = Field(default=None, alias="createdAt")
    created_by_user_id: Any = Field(default=None, alias="createdByUserId")
    id: str | None = None
    name: str | None = None
    prefix: str | None = None
    provider: Any = None
    purpose: Any = None
    tenant_id: Any = Field(default=None, alias="tenantId")


class PublicStatusBannerResponse(GeneratedModel):
    enabled: bool | None = None
    link_label: Any = Field(default=None, alias="linkLabel")
    link_url: Any = Field(default=None, alias="linkUrl")
    message: str | None = None
    severity: str | None = None
    title: str | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class PublicStatusResponse(GeneratedModel):
    components: list[dict[str, Any]] | None = None
    status: str | None = None


class PublishPrivatePackProxyRequest(GeneratedModel):
    dependencies: list[str] | None = None
    description: str | None = None
    name: str | None = None
    tools: list[Any] | None = None
    version: str | None = None


class PublishTemplateRequest(GeneratedModel):
    run_eval_gate: bool | None = Field(default=None, alias="runEvalGate")
    spec: dict[str, Any] | None = None
    visibility: str | None = None


class PurpleTeamProbeSpec(GeneratedModel):
    expected_rule_id: str | None = None
    mitre_technique: str | None = None
    probe_id: str | None = None
    probe_kind: str | None = None
    target_entity: str | None = None
    target_tags: list[str] | None = None


class PurpleTeamValidateRequest(GeneratedModel):
    probes: Any = None
    protected_asset_tags: list[str] | None = None
    purple_pod_template_id: str | None = None
    secops_template_id: str | None = None


class QueryPointNeighbor(GeneratedModel):
    cluster_id: int | None = None
    coords: list[Any] | None = None
    distance_3d: float | None = None
    doc_id: str | None = None
    snippet: str | None = None
    source_scope: Any = None
    title: str | None = None


class QueryPointRequest(GeneratedModel):
    query: str | None = None
    top_k: int | None = None


class QueryPointResponse(GeneratedModel):
    coords: list[Any] | None = None
    embedding_space_id: Any = None
    map_id: Any = None
    neighbors: list[Any] | None = None


class QuotaWebhookRequest(GeneratedModel):
    url: str | None = None


class QuotaWebhookStatusResponse(GeneratedModel):
    configured: bool | None = None
    status: Any = None
    url: Any = None


class ReclaimP0CapacityRequest(GeneratedModel):
    borrowed_seconds: int | None = None
    reclaimed_accelerators: int | None = None


class RegionStorageAvailabilityItem(GeneratedModel):
    cluster_provisioning_enabled: Any = Field(default=None, alias="clusterProvisioningEnabled")
    compute_zone: Any = Field(default=None, alias="computeZone")
    default_rapid_storage_class: Any = Field(default=None, alias="defaultRapidStorageClass")
    fallback_mode_when_rapid_unavailable: Any = Field(default=None, alias="fallbackModeWhenRapidUnavailable")
    local_nvme_dedicated_available: Any = Field(default=None, alias="localNvmeDedicatedAvailable")
    lustre_availability_status: Any = Field(default=None, alias="lustreAvailabilityStatus")
    lustre_available_max_gib: Any = Field(default=None, alias="lustreAvailableMaxGib")
    lustre_backend_enabled: Any = Field(default=None, alias="lustreBackendEnabled")
    lustre_self_serve_ui_enabled: Any = Field(default=None, alias="lustreSelfServeUiEnabled")
    rapid_cache_available: Any = Field(default=None, alias="rapidCacheAvailable")
    rapid_zonal_bucket_available: Any = Field(default=None, alias="rapidZonalBucketAvailable")
    recommended_primary_storage_class: Any = Field(default=None, alias="recommendedPrimaryStorageClass")
    recommended_primary_tier: Any = Field(default=None, alias="recommendedPrimaryTier")
    region: str | None = None


class RegionalRafsStatus(GeneratedModel):
    block_image_uri: Any = Field(default=None, alias="blockImageUri")
    bootstrap_uri: Any = Field(default=None, alias="bootstrapUri")
    cloud: str | None = None
    dsse_verified: Any = Field(default=None, alias="dsseVerified")
    kms_key_version: Any = Field(default=None, alias="kmsKeyVersion")
    region: str | None = None
    status: str | None = None
    updated_at: Any = Field(default=None, alias="updatedAt")


class RegisterEnvironmentRequest(GeneratedModel):
    axiom_dataset_policy_hash: Any = Field(default=None, alias="axiomDatasetPolicyHash")
    compatibility: list[str] | None = None
    decontamination_checked: bool | None = Field(default=None, alias="decontaminationChecked")
    description: str | None = None
    execution_mode: str | None = Field(default=None, alias="executionMode")
    interception_proxy_required: bool | None = Field(default=None, alias="interceptionProxyRequired")
    name: str | None = None
    oci_image_digest: str | None = Field(default=None, alias="ociImageDigest")
    promoted_examples: list[dict[str, Any]] | None = Field(default=None, alias="promotedExamples")
    slug: str | None = None
    source_image: Any = Field(default=None, alias="sourceImage")
    task_count: int | None = Field(default=None, alias="taskCount")
    verifier_pack: str | None = Field(default=None, alias="verifierPack")
    version: str | None = None
    visibility: str | None = None
    wheel_sha256: Any = Field(default=None, alias="wheelSha256")


class RegisterGrantRequest(GeneratedModel):
    role_arn: str | None = Field(default=None, alias="roleArn")


class RegisterStagingConnectorBody(GeneratedModel):
    business_owner_approver: str | None = None
    connector_mcp_url: Any = None
    security_approver: Any = None
    studio_workspace_id: str | None = None


class ReimaginerEngagementResponse(GeneratedModel):
    business_owner: Any = Field(default=None, alias="businessOwner")
    created_at: Any = Field(default=None, alias="createdAt")
    current_stage: Any = Field(default=None, alias="currentStage")
    department: Any = None
    engagement_id: Any = Field(default=None, alias="engagementId")
    process_name: Any = Field(default=None, alias="processName")
    radar_stages: list[dict[str, Any]] | None = Field(default=None, alias="radarStages")
    updated_at: Any = Field(default=None, alias="updatedAt")


class ReimaginerWorkspaceResponse(GeneratedModel):
    engagements: list[Any] | None = None
    entry_offers: list[dict[str, Any]] | None = Field(default=None, alias="entryOffers")
    pod_roles: list[dict[str, Any]] | None = Field(default=None, alias="podRoles")
    radar_stages: list[dict[str, Any]] | None = Field(default=None, alias="radarStages")


class RemediationPolicyUpdateRequest(GeneratedModel):
    customer_opt_in_receipt_id: Any = Field(default=None, alias="customerOptInReceiptId")
    fleet_circuit_breaker_pct: float | None = Field(default=None, alias="fleetCircuitBreakerPct")
    idle_grace_seconds: int | None = Field(default=None, alias="idleGraceSeconds")
    mode: str | None = None
    repeat_fault_max_count: int | None = Field(default=None, alias="repeatFaultMaxCount")
    repeat_fault_window_hours: int | None = Field(default=None, alias="repeatFaultWindowHours")


class RenderedDatasetSampleItem(GeneratedModel):
    line: int | None = None
    text_preview: str | None = Field(default=None, alias="textPreview")
    token_estimate: int | None = Field(default=None, alias="tokenEstimate")


class ReplicateFastImageRequest(GeneratedModel):
    regions: list[str] | None = None


class ReplicateFastImageResponse(GeneratedModel):
    image_id: str | None = Field(default=None, alias="imageId")
    regions: list[Any] | None = None
    status: str | None = None


class RerankResponse(GeneratedModel):
    id: Any = None
    model: Any = None
    results: list[Any] | None = None
    usage: Any = None


class RerankResultItem(GeneratedModel):
    document: Any = None
    index: Any = None
    relevance_score: Any = None
    rerank_score: Any = Field(default=None, alias="rerankScore")


class ResellerAllocationRecord(GeneratedModel):
    allocation_id: Any = Field(default=None, alias="allocationId")
    child_org_id: Any = Field(default=None, alias="childOrgId")
    entitlement_key: Any = Field(default=None, alias="entitlementKey")
    parent_reseller_org_id: Any = Field(default=None, alias="parentResellerOrgId")
    remaining_pool_xpus: Any = Field(default=None, alias="remainingPoolXpus")
    status: Any = None


class ResellerAllocationsReconcileResponse(GeneratedModel):
    checked_count: int | None = Field(default=None, alias="checkedCount")
    drift_count: int | None = Field(default=None, alias="driftCount")
    drifts: list[dict[str, Any]] | None = None
    in_sync: bool | None = Field(default=None, alias="inSync")
    reseller_org_id: str | None = Field(default=None, alias="resellerOrgId")


class ResellerAllocationsResponse(GeneratedModel):
    allocations: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ResellerChildAllocationRequest(GeneratedModel):
    child_delegation_envelope: Any = None
    entitlement_key: str | None = Field(default=None, alias="entitlementKey")
    grant_envelope: Any = Field(default=None, alias="grantEnvelope")
    quota_envelope: Any = Field(default=None, alias="quotaEnvelope")


class ResellerChildQuotaPayload(GeneratedModel):
    allow_public_kubectl_cidr_override: bool | None = Field(default=None, alias="allowPublicKubectlCidrOverride")
    allow_sovereign_psc_cmek: bool | None = Field(default=None, alias="allowSovereignPscCmek")
    allowed_accelerator_types: list[str] | None = Field(default=None, alias="allowedAcceleratorTypes")
    allowed_cpu_machine_types: list[str] | None = Field(default=None, alias="allowedCpuMachineTypes")
    allowed_regions: list[str] | None = Field(default=None, alias="allowedRegions")
    max_cephfs_gib: int | None = Field(default=None, alias="maxCephfsGib")
    max_concurrent_sandboxes: int | None = Field(default=None, alias="maxConcurrentSandboxes")
    max_dedicated_cpu_nodes: int | None = Field(default=None, alias="maxDedicatedCpuNodes")
    max_lustre_gib: int | None = Field(default=None, alias="maxLustreGib")
    max_object_storage_gib: int | None = Field(default=None, alias="maxObjectStorageGib")
    max_xpus: int | None = Field(default=None, alias="maxXpus")
    reservation_lock_mode: str | None = Field(default=None, alias="reservationLockMode")
    storage_bucket_scope: str | None = Field(default=None, alias="storageBucketScope")


class ResellerCommissionStatementResponse(GeneratedModel):
    lines: list[dict[str, Any]] | None = None
    period: Any = None
    reseller_org_id: str | None = Field(default=None, alias="resellerOrgId")
    total_commission_usd: Any = Field(default=None, alias="totalCommissionUsd")


class ResellerConsoleChildQuotaInput(GeneratedModel):
    allowed_accelerator_types: Any = None
    allowed_cpu_machine_types: Any = None
    allowed_regions: Any = None
    max_cephfs_gib: Any = None
    max_concurrent_sandboxes: Any = None
    max_concurrent_xpus: Any = None
    max_dedicated_cpu_nodes: Any = None
    max_lustre_gib: Any = None
    max_object_storage_gib: Any = None
    parent_organization_id: Any = None
    reseller_relationship_id: Any = None
    reservation_lock_mode: Any = None
    storage_bucket_scope: Any = None


class ResellerLinkEnvelope(GeneratedModel):
    link: Any = None


class ResellerLinkPayload(GeneratedModel):
    client_org_id: str | None = None
    earning_model: str | None = None
    ends_at: Any = None
    operating_role: str | None = None
    parent_contract_id: Any = None
    reseller_org_id: Any = None
    starts_at: Any = None


class ResellerLinkRecord(GeneratedModel):
    code: Any = None
    id: Any = None
    status: Any = None
    url: Any = None


class ResellerLinksResponse(GeneratedModel):
    count: int | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    links: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class ResellerSubOrgCreateResponse(GeneratedModel):
    child_org_id: Any = Field(default=None, alias="childOrgId")
    name: Any = None
    parent_reseller_org_id: Any = Field(default=None, alias="parentResellerOrgId")
    status: str | None = None


class ResellerSubOrgSuspendResponse(GeneratedModel):
    child_org_id: str | None = Field(default=None, alias="childOrgId")
    parent_reseller_org_id: str | None = Field(default=None, alias="parentResellerOrgId")
    reason: Any = None
    status: str | None = None


class ResellerUsageEmitPayload(GeneratedModel):
    billable_code: str | None = None
    customer_org_id: str | None = None
    properties: dict[str, Any] | None = None
    transaction_id: str | None = None
    units: float | None = None


class ResellerUsageResponse(GeneratedModel):
    billable_code: Any = Field(default=None, alias="billableCode")
    customer_org_id: str | None = Field(default=None, alias="customerOrgId")
    parent_reseller_org_id: str | None = Field(default=None, alias="parentResellerOrgId")
    status: str | None = None
    suppress_end_customer_retail_invoice: Any = Field(default=None, alias="suppressEndCustomerRetailInvoice")


class ResidencyDisclosure(GeneratedModel):
    country: Any = None
    framework: str | None = None
    recommended_region: Any = Field(default=None, alias="recommendedRegion")
    region: Any = None
    summary: str | None = None


class ResumeRequest(GeneratedModel):
    additional_acu: float | None = None
    additional_credits: Any = None
    decision: str | None = None
    note: Any = None


class ResumeSessionRequest(GeneratedModel):
    checkpoint_uri: Any = None
    operation_id: Any = None


class RetrievalReceipt(GeneratedModel):
    dropped: list[Any] | None = None
    method: str | None = None
    per_tool_cap: int | None = None
    round_id: str | None = None
    selected: list[Any] | None = None
    top_k: int | None = None


class RetrievalTraceEntry(GeneratedModel):
    embedding_space_id: str | None = None
    query_digest: str | None = None
    retrieval_mode: str | None = None
    retrieved_chunk_ids: list[str] | None = None
    scores: list[float] | None = None
    vault_id: str | None = None


class ReviewDecision(GeneratedModel):
    action: str | None = None
    end: Any = None
    question: Any = None
    reason: Any = None
    sample_id: str | None = None
    start: Any = None


class RevocationEvent(GeneratedModel):
    cred_hash: str | None = None
    issued_before: int | None = None
    new_authz_epoch: int | None = None
    org_hash: str | None = None
    revoked_at_ms: int | None = None
    sa_hash: str | None = None


class RevocationsFeed(GeneratedModel):
    cursor_ms: int | None = None
    events: list[Any] | None = None
    has_more: bool | None = None
    hash_alg: str | None = None
    next_offset: int | None = None
    org_epochs: dict[str, Any] | None = None
    schema_version: int | None = None
    server_time_ms: int | None = None


class RevokeCompanyApprovalPayload(GeneratedModel):
    reason: str | None = None


class RevokeRoeAttestationRequest(GeneratedModel):
    reason: str | None = None


class RevokeTemplateVersionRequest(GeneratedModel):
    reason: str | None = None
    version: str | None = None


class RoeApprovalRequestCreate(GeneratedModel):
    authorized_staging_env_ids: list[str] | None = Field(default=None, alias="authorizedStagingEnvIds")
    extra_scope_fields: dict[str, Any] | None = Field(default=None, alias="extraScopeFields")
    regulatory_framework: list[str] | None = Field(default=None, alias="regulatoryFramework")
    request_id: Any = Field(default=None, alias="requestId")
    target_cidrs: list[str] | None = Field(default=None, alias="targetCidrs")
    target_domains: list[str] | None = Field(default=None, alias="targetDomains")
    template_id: Any = Field(default=None, alias="templateId")
    template_version: Any = Field(default=None, alias="templateVersion")
    valid_from: str | None = Field(default=None, alias="validFrom")
    valid_until: str | None = Field(default=None, alias="validUntil")


class RoeApprovalRequestRecord(GeneratedModel):
    approved_by: Any = Field(default=None, alias="approvedBy")
    attestation_id: Any = Field(default=None, alias="attestationId")
    consumed_at: Any = Field(default=None, alias="consumedAt")
    created_at: str | None = Field(default=None, alias="createdAt")
    installation_id: Any = Field(default=None, alias="installationId")
    regulatory_framework: list[str] | None = Field(default=None, alias="regulatoryFramework")
    request_id: str | None = Field(default=None, alias="requestId")
    request_signature: str | None = Field(default=None, alias="requestSignature")
    requested_by: str | None = Field(default=None, alias="requestedBy")
    scope: dict[str, Any] | None = None
    scope_digest: str | None = Field(default=None, alias="scopeDigest")
    status: str | None = None
    template_id: str | None = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    valid_from: str | None = Field(default=None, alias="validFrom")
    valid_until: str | None = Field(default=None, alias="validUntil")


class RoeAttestationRecord(GeneratedModel):
    active: bool | None = None
    approved_by: str | None = Field(default=None, alias="approvedBy")
    attestation_id: str | None = Field(default=None, alias="attestationId")
    compiled_cedar_policy: Any = Field(default=None, alias="compiledCedarPolicy")
    compiled_egress_allowlist: list[str] | None = Field(default=None, alias="compiledEgressAllowlist")
    created_at: str | None = Field(default=None, alias="createdAt")
    dual_approval_verified: Any = Field(default=None, alias="dualApprovalVerified")
    installation_id: Any = Field(default=None, alias="installationId")
    openshell_landlock_policy: Any = Field(default=None, alias="openshellLandlockPolicy")
    policy_digest: Any = Field(default=None, alias="policyDigest")
    regulatory_framework: list[str] | None = Field(default=None, alias="regulatoryFramework")
    requested_by: str | None = Field(default=None, alias="requestedBy")
    revocation_reason: Any = Field(default=None, alias="revocationReason")
    revoked_at: Any = Field(default=None, alias="revokedAt")
    scope: dict[str, Any] | None = None
    signature_digest: str | None = Field(default=None, alias="signatureDigest")
    template_id: str | None = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    valid_from: str | None = Field(default=None, alias="validFrom")
    valid_until: str | None = Field(default=None, alias="validUntil")


class RoeAttestationRequest(GeneratedModel):
    approved_by: Any = Field(default=None, alias="approvedBy")
    attestation_id: Any = Field(default=None, alias="attestationId")
    authorized_staging_env_ids: list[str] | None = Field(default=None, alias="authorizedStagingEnvIds")
    extra_scope_fields: dict[str, Any] | None = Field(default=None, alias="extraScopeFields")
    regulatory_framework: list[str] | None = Field(default=None, alias="regulatoryFramework")
    request_id: Any = Field(default=None, alias="requestId")
    requested_by: Any = Field(default=None, alias="requestedBy")
    target_cidrs: list[str] | None = Field(default=None, alias="targetCidrs")
    target_domains: list[str] | None = Field(default=None, alias="targetDomains")
    template_id: Any = Field(default=None, alias="templateId")
    template_version: Any = Field(default=None, alias="templateVersion")
    valid_from: Any = Field(default=None, alias="validFrom")
    valid_until: Any = Field(default=None, alias="validUntil")


class RoeAuditReceiptDto(GeneratedModel):
    decision: str | None = None
    hitl_approver_id: Any = Field(default=None, alias="hitlApproverId")
    hitl_decision: str | None = Field(default=None, alias="hitlDecision")
    principal_role: str | None = Field(default=None, alias="principalRole")
    reason: str | None = None
    receipt_digest: str | None = Field(default=None, alias="receiptDigest")
    receipt_id: str | None = Field(default=None, alias="receiptId")
    roe_attestation_id: str | None = Field(default=None, alias="roeAttestationId")
    run_id: str | None = Field(default=None, alias="runId")
    target_host: Any = Field(default=None, alias="targetHost")
    template_id: str | None = Field(default=None, alias="templateId")
    temporal_workflow_id: Any = Field(default=None, alias="temporalWorkflowId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    thread_id: str | None = Field(default=None, alias="threadId")
    timestamp_utc: str | None = Field(default=None, alias="timestampUtc")
    tool_name: str | None = Field(default=None, alias="toolName")


class RoeAuditReceiptsListResponse(GeneratedModel):
    attestation_id: str | None = Field(default=None, alias="attestationId")
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    receipts: list[Any] | None = None


class RoeKillSwitchBody(GeneratedModel):
    reason: str | None = None
    roe_attestation_id: str | None = None


class RollbackInstallationRequest(GeneratedModel):
    reason: str | None = None


class RolloutBatchReceipt(GeneratedModel):
    accounting: Any = None
    batch_id: str | None = Field(default=None, alias="batchId")
    created_at: str | None = Field(default=None, alias="createdAt")
    episodes: list[Any] | None = None
    max_staleness_lag: int | None = Field(default=None, alias="maxStalenessLag")
    model: str | None = None
    parquet_partition_uris: list[str] | None = Field(default=None, alias="parquetPartitionUris")
    policy_revision_id: str | None = Field(default=None, alias="policyRevisionId")
    policy_version: int | None = Field(default=None, alias="policyVersion")
    receipt_sha256: str | None = Field(default=None, alias="receiptSha256")
    run_id: str | None = Field(default=None, alias="runId")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")


class RolloutEpisodeSummary(GeneratedModel):
    completion_tokens: int | None = Field(default=None, alias="completionTokens")
    episode_id: str | None = Field(default=None, alias="episodeId")
    error: Any = None
    group_id: str | None = Field(default=None, alias="groupId")
    output_text: str | None = Field(default=None, alias="outputText")
    policy_revision_id: str | None = Field(default=None, alias="policyRevisionId")
    policy_version: int | None = Field(default=None, alias="policyVersion")
    prompt_tokens: int | None = Field(default=None, alias="promptTokens")
    reward: float | None = None
    sandbox_receipt_sha256: Any = Field(default=None, alias="sandboxReceiptSha256")
    sandbox_receipts: list[dict[str, Any]] | None = Field(default=None, alias="sandboxReceipts")
    sandbox_runtime: str | None = Field(default=None, alias="sandboxRuntime")
    sibling_index: int | None = Field(default=None, alias="siblingIndex")
    staleness_lag: int | None = Field(default=None, alias="stalenessLag")
    status: str | None = None
    task_id: str | None = Field(default=None, alias="taskId")


class RolloutPoolStatusResponse(GeneratedModel):
    active_policy_version: int | None = Field(default=None, alias="activePolicyVersion")
    configured: bool | None = None
    engine: str | None = None
    model: Any = None
    pool_id: str | None = Field(default=None, alias="poolId")
    revision_id: Any = Field(default=None, alias="revisionId")


class RoutingPolicy(GeneratedModel):
    allowed_models: list[str] | None = Field(default=None, alias="allowedModels")
    default_alias: Any = Field(default=None, alias="defaultAlias")
    failover_alias: Any = Field(default=None, alias="failoverAlias")
    max_concurrency: Any = Field(default=None, alias="maxConcurrency")


class RunDedicatedVClusterWorkloadRequest(GeneratedModel):
    gpu_count: int | None = None
    model: str | None = None
    verify_isolation: bool | None = None
    workload_kind: str | None = None


class RunReceipt(GeneratedModel):
    agent_id: str | None = None
    billing_unit: str | None = None
    budget_max_acu: Any = None
    budget_max_credits: Any = None
    budget_max_usd: Any = None
    credits_per_acu: int | None = None
    ejections: list[Any] | None = None
    generated_at: str | None = None
    lane: Any = None
    retrieval_traces: list[Any] | None = None
    run_id: str | None = None
    steps: list[Any] | None = None
    table_version: str | None = None
    tenant_id: str | None = None
    thread_id: str | None = None
    tier_policy: Any = None
    total_acu: float | None = None
    total_credits: int | None = None
    total_usd: float | None = None
    usd_per_acu: float | None = None
    verification: Any = None
    within_budget: Any = None


class RunRecord(GeneratedModel):
    agent_id: str | None = None
    auto_rl: bool | None = None
    budget: Any = None
    context: dict[str, Any] | None = None
    created_at: str | None = None
    delegation: Any = None
    ejections: list[Any] | None = None
    error: Any = None
    goal: str | None = None
    grounding: Any = None
    idempotency_key: Any = None
    interrupt_reason: Any = None
    lane: Any = None
    latency_class: Any = None
    llm_receipts: list[Any] | None = None
    output: Any = None
    pack_receipt: Any = None
    prep_receipts: list[Any] | None = None
    retrieval_receipts: list[Any] | None = None
    retrieval_traces: list[Any] | None = None
    router_decision: Any = None
    run_id: str | None = None
    sandbox_receipts: list[Any] | None = None
    status: Any = None
    tenant_id: str | None = None
    thread_id: str | None = None
    tier_policy: Any = None
    timings: dict[str, Any] | None = None
    updated_at: str | None = None
    verification: Any = None


class RuntimeA2ATaskRequest(GeneratedModel):
    agent_id: str | None = None
    input: str | None = None
    metadata: dict[str, Any] | None = None


class RuntimeA2ATaskResponse(GeneratedModel):
    agent_id: str | None = None
    output: str | None = None
    status: str | None = None
    task_id: str | None = None


class RuntimeAgentCardResponse(GeneratedModel):
    agents: list[str] | None = None
    capabilities: dict[str, Any] | None = None
    name: str | None = None
    protocol_version: str | None = None


class RuntimeAssistantItem(GeneratedModel):
    assistant_id: str | None = None
    metadata: dict[str, Any] | None = None
    model: str | None = None
    skills: list[str] | None = None
    tool_categories: list[str] | None = None


class RuntimeAssistantsResponse(GeneratedModel):
    assistants: list[Any] | None = None


class RuntimeCreateThreadRequest(GeneratedModel):
    metadata: dict[str, Any] | None = None


class RuntimeMcpCallRequest(GeneratedModel):
    arguments: dict[str, Any] | None = None


class RuntimeMcpCallResponse(GeneratedModel):
    error: Any = None
    ok: bool | None = None
    output: Any = None


class RuntimeMcpToolItem(GeneratedModel):
    category: str | None = None
    description: str | None = None
    name: str | None = None
    read_only: bool | None = None


class RuntimeMcpToolsResponse(GeneratedModel):
    tools: list[Any] | None = None


class RuntimeResponsesRequest(GeneratedModel):
    input: Any = None
    metadata: dict[str, Any] | None = None
    model: str | None = None
    stream: bool | None = None


class RuntimeResponsesResponse(GeneratedModel):
    id: str | None = None
    model: str | None = None
    object: str | None = None
    output_text: str | None = None
    run_id: Any = None
    status: str | None = None
    thread_id: Any = None


class RuntimeRunRequest(GeneratedModel):
    assistant_id: str | None = None
    input: Any = None
    metadata: dict[str, Any] | None = None


class RuntimeRunResponse(GeneratedModel):
    assistant_id: str | None = None
    checkpoint_id: Any = None
    output: str | None = None
    run_id: str | None = None
    status: str | None = None
    thread_id: str | None = None


class RuntimeThreadResponse(GeneratedModel):
    created_at: str | None = None
    metadata: dict[str, Any] | None = None
    tenant_id: str | None = None
    thread_id: str | None = None


class SampleRequest(GeneratedModel):
    adapter_name: Any = None
    after_seq_no: Any = None
    compute_logprobs: bool | None = None
    model_input: Any = None
    model_path: Any = None
    num_samples: int | None = None
    operation_id: Any = None
    prompt_tokens: Any = None
    sampler_backend: Any = None
    sampler_weights_uri: Any = None
    sampling_params: Any = None


class SandboxCapabilitiesResponse(GeneratedModel):
    default_runtime: Any = Field(default=None, alias="defaultRuntime")
    gpu_types: list[str] | None = Field(default=None, alias="gpuTypes")
    openshell_tiers: list[str] | None = Field(default=None, alias="openshellTiers")
    runtimes: list[dict[str, Any]] | None = None


class SandboxForkResponse(GeneratedModel):
    sandboxes: list[Any] | None = None


class SandboxListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    sandboxes: list[Any] | None = None


class SandboxMeteringSummary(GeneratedModel):
    disk_gib_hours: float | None = Field(default=None, alias="diskGibHours")
    estimated_cost_usd: float | None = Field(default=None, alias="estimatedCostUsd")
    gpu_hours: float | None = Field(default=None, alias="gpuHours")
    memory_gib_hours: float | None = Field(default=None, alias="memoryGibHours")
    paused_disk_only_billing: bool | None = Field(default=None, alias="pausedDiskOnlyBilling")
    vcpu_hours: float | None = Field(default=None, alias="vcpuHours")


class SandboxNetworkListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    networks: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class SandboxNetworkRecord(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    dns_suffix: str | None = Field(default=None, alias="dnsSuffix")
    id: str | None = None
    name: str | None = None
    rules: list[Any] | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")


class SandboxReceipt(GeneratedModel):
    cgroup_slice: Any = None
    compute_node_pool: Any = None
    duration_ms: float | None = None
    ephemeral_uid: Any = None
    landlock_enforced: bool | None = None
    memory_snapshot_used: bool | None = None
    network_blocked: bool | None = None
    pack: str | None = None
    provider: str | None = None
    sandbox_id: str | None = None
    seccomp_enforced: bool | None = None
    shared_base_layer_digest: Any = None
    slot_id: Any = None
    tool: str | None = None
    vm_machine_type: Any = None
    vm_node_id: Any = None
    workspace_path: Any = None


class SandboxRecord(GeneratedModel):
    active_deadline_seconds: Any = Field(default=None, alias="activeDeadlineSeconds")
    checkpoints: list[str] | None = None
    created_at: str | None = Field(default=None, alias="createdAt")
    disk_gib: int | None = Field(default=None, alias="diskGib")
    forked_with_memory: bool | None = Field(default=None, alias="forkedWithMemory")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    gpu_type: Any = Field(default=None, alias="gpuType")
    id: str | None = None
    image: str | None = None
    internal_dns: Any = Field(default=None, alias="internalDns")
    memory_gib: int | None = Field(default=None, alias="memoryGib")
    metering: Any = None
    name: str | None = None
    network_id: Any = Field(default=None, alias="networkId")
    network_tags: list[str] | None = Field(default=None, alias="networkTags")
    openshell_policy: Any = Field(default=None, alias="openshellPolicy")
    parent_sandbox_id: Any = Field(default=None, alias="parentSandboxId")
    runtime_class: Any = Field(default=None, alias="runtimeClass")
    runtime_tier: str | None = Field(default=None, alias="runtimeTier")
    snapshots: list[str] | None = None
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    vcpus: int | None = None
    warm_fork_latency_ms: Any = Field(default=None, alias="warmForkLatencyMs")


class SandboxTagRule(GeneratedModel):
    port: int | None = None
    protocol: str | None = None
    source_tag: str | None = Field(default=None, alias="sourceTag")
    target_tag: str | None = Field(default=None, alias="targetTag")


class SandboxTunnelListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    tunnels: list[Any] | None = None


class SandboxTunnelRecord(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    https_url: str | None = Field(default=None, alias="httpsUrl")
    id: str | None = None
    require_auth: bool | None = Field(default=None, alias="requireAuth")
    sandbox_id: str | None = Field(default=None, alias="sandboxId")
    status: str | None = None
    target_port: int | None = Field(default=None, alias="targetPort")
    tenant_id: str | None = Field(default=None, alias="tenantId")


class SaveStateRequest(GeneratedModel):
    dataset_policy_hash: Any = None
    gc_ttl_seconds: Any = None
    include_optimizer: bool | None = None
    name: Any = None
    operation_id: Any = None


class SaveWeightsForSamplerRequest(GeneratedModel):
    gc_ttl_seconds: int | None = None
    name: Any = None
    operation_id: Any = None
    promote: bool | None = None


class ScheduledIdleWindow(GeneratedModel):
    admitted_workload_ids: list[str] | None = Field(default=None, alias="admittedWorkloadIds")
    clearing_rate_multiplier: float | None = Field(default=None, alias="clearingRateMultiplier")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    cluster_tier: str | None = Field(default=None, alias="clusterTier")
    created_at: str | None = Field(default=None, alias="createdAt")
    end_at: str | None = Field(default=None, alias="endAt")
    gpu_count: int | None = Field(default=None, alias="gpuCount")
    lending_mode: str | None = Field(default=None, alias="lendingMode")
    node_ids: list[str] | None = Field(default=None, alias="nodeIds")
    notes: Any = None
    pre_return_buffer_seconds: int | None = Field(default=None, alias="preReturnBufferSeconds")
    pre_return_drain_at: str | None = Field(default=None, alias="preReturnDrainAt")
    pre_return_workflow_id: Any = Field(default=None, alias="preReturnWorkflowId")
    returned_clean_at: Any = Field(default=None, alias="returnedCleanAt")
    scrub_attested: bool | None = Field(default=None, alias="scrubAttested")
    sku_id: str | None = Field(default=None, alias="skuId")
    start_at: str | None = Field(default=None, alias="startAt")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    window_id: str | None = Field(default=None, alias="windowId")


class SchedulerQuoteRequestPayload(GeneratedModel):
    allow_external_marketplace_overflow: bool | None = None
    allow_spot: bool | None = None
    artifact_gb_by_source: dict[str, Any] | None = None
    artifact_neutral_origin: bool | None = None
    artifact_via_interconnect: bool | None = None
    artifact_via_nat: bool | None = None
    checkpoint_interval_hours: float | None = None
    checkpoint_reload_hours: float | None = None
    checkpoint_size_gb: Any = None
    cold_start_hours: float | None = None
    completion_deadline_hours: float | None = None
    compute_kind: Any = None
    estimated_runtime_hours: float | None = None
    explain: bool | None = None
    gpus_per_unit: int | None = None
    local_ssd_gb_per_unit: int | None = None
    max_attempts: int | None = None
    max_hourly_price_usd: Any = None
    max_rtt_ms: Any = None
    min_preemption_notice_seconds: int | None = None
    objective: str | None = None
    placement: Any = None
    requires_gvisor_gpu: bool | None = None
    requires_rdma_fabric: bool | None = None
    sku_id: str | None = None
    sovereign_p0b: bool | None = None
    units_requested: int | None = None
    vcpus_per_unit: int | None = None
    workload_id: Any = None
    workload_kind: str | None = None


class SchedulerQuoteResponse(GeneratedModel):
    candidates: list[dict[str, Any]] | None = None
    currency: str | None = None
    estimated_hourly_usd: Any = Field(default=None, alias="estimatedHourlyUsd")
    quote_id: Any = Field(default=None, alias="quoteId")


class SecOpsAlertDispatchesReplayResponse(GeneratedModel):
    dispatches: list[dict[str, Any]] | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")
    replayed_count: int | None = Field(default=None, alias="replayedCount")


class SecOpsAlertDispatchesResponse(GeneratedModel):
    dispatches: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsAlertRouteCreateResponse(GeneratedModel):
    mode_a_webhook_path_template: Any = Field(default=None, alias="modeAWebhookPathTemplate")
    mode_a_webhook_signing_secret: Any = Field(default=None, alias="modeAWebhookSigningSecret")
    organization_id: str | None = Field(default=None, alias="organizationId")
    route: dict[str, Any] | None = None


class SecOpsAlertRouteDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")
    route_id: str | None = Field(default=None, alias="routeId")


class SecOpsAlertRouteUpsertRequest(GeneratedModel):
    autonomy_mode: str | None = None
    class_uids: list[int] | None = None
    enabled: bool | None = None
    hosted_app_slug: str | None = None
    installation_id: str | None = None
    min_severity_id: int | None = None
    rotate_secret: bool | None = None
    route_id: Any = None
    rule_ids: list[str] | None = None
    template_id: str | None = None


class SecOpsAlertRoutesResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")
    routes: list[dict[str, Any]] | None = None


class SecOpsConnectorBindingUpsertRequest(GeneratedModel):
    allowed_domains: list[str] | None = None
    base_url: str | None = None
    broker_secret_ref: str | None = None
    default_channel: str | None = None
    enabled: bool | None = None
    timeout_s: float | None = None
    workspace_id: str | None = None


class SecOpsConnectorDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")
    vendor: str | None = None


class SecOpsConnectorTestResponse(GeneratedModel):
    broker_secret_ref: Any = Field(default=None, alias="brokerSecretRef")
    connector: Any = None
    detail: Any = None
    ok: bool | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsConnectorUpsertResponse(GeneratedModel):
    connector: dict[str, Any] | None = None
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsConnectorsResponse(GeneratedModel):
    connectors: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsIngestReceiptResponse(GeneratedModel):
    accepted_bytes: Any = Field(default=None, alias="acceptedBytes")
    accepted_count: int | None = Field(default=None, alias="acceptedCount")
    alert_dispatches: list[dict[str, Any]] | None = Field(default=None, alias="alertDispatches")
    alerts_emitted: list[dict[str, Any]] | None = Field(default=None, alias="alertsEmitted")
    archive_id: Any = Field(default=None, alias="archiveId")
    billed_gib: Any = Field(default=None, alias="billedGib")
    duplicate_count: Any = Field(default=None, alias="duplicateCount")
    organization_id: Any = Field(default=None, alias="organizationId")


class SecOpsLakeAlertsResponse(GeneratedModel):
    alerts: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")
    query_fee_usd: Any = Field(default=None, alias="queryFeeUsd")


class SecOpsLakeEventsResponse(GeneratedModel):
    events: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")
    query_fee_usd: Any = Field(default=None, alias="queryFeeUsd")


class SecOpsLakeMeteringReplayResponse(GeneratedModel):
    organization_id: str | None = Field(default=None, alias="organizationId")
    redpanda_delivered_count: int | None = Field(default=None, alias="redpandaDeliveredCount")
    redpanda_remaining_queued_count: int | None = Field(default=None, alias="redpandaRemainingQueuedCount")


class SecOpsLakeMeteringResponse(GeneratedModel):
    cold_storage_bytes: int | None = Field(default=None, alias="coldStorageBytes")
    delivered_lago_events_count: Any = Field(default=None, alias="deliveredLagoEventsCount")
    export_fee_usd: Any = Field(default=None, alias="exportFeeUsd")
    hot_storage_bytes: int | None = Field(default=None, alias="hotStorageBytes")
    organization_id: Any = Field(default=None, alias="organizationId")


class SecOpsLakeMeteringSnapshotResponse(GeneratedModel):
    export_fee_usd: Any = Field(default=None, alias="exportFeeUsd")
    organization_id: str | None = Field(default=None, alias="organizationId")
    snapshot_events: list[dict[str, Any]] | None = Field(default=None, alias="snapshotEvents")


class SecOpsOverlaySummaryDto(GeneratedModel):
    default_autonomy_mode: str | None = Field(default=None, alias="defaultAutonomyMode")
    detection_rule_count: int | None = Field(default=None, alias="detectionRuleCount")
    indirect_injection_block_threshold: str | None = Field(default=None, alias="indirectInjectionBlockThreshold")
    ingest_mode: str | None = Field(default=None, alias="ingestMode")
    ioc_grounding_required: bool | None = Field(default=None, alias="iocGroundingRequired")
    ocsf_class_uids: list[int] | None = Field(default=None, alias="ocsfClassUids")
    requires_containment_roe: bool | None = Field(default=None, alias="requiresContainmentRoe")


class SecOpsPurpleTeamValidationResponse(GeneratedModel):
    passed: bool | None = None
    scenarios: list[dict[str, Any]] | None = None
    score: Any = None


class SecOpsRlDispatchResponse(GeneratedModel):
    chunk_batch_ids: list[str] | None = Field(default=None, alias="chunkBatchIds")
    dispatch: Any = None
    dispatched_chunks: int | None = Field(default=None, alias="dispatchedChunks")
    job_id: Any = None
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsRlDispatchesResponse(GeneratedModel):
    dispatches: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    organization_id: str | None = Field(default=None, alias="organizationId")


class SecOpsRlQualifyResponse(GeneratedModel):
    qualification: dict[str, Any] | None = None
    rollout_payload: Any = Field(default=None, alias="rolloutPayload")


class SecOpsShadowFeedbackRequest(GeneratedModel):
    agreed: bool | None = None
    incident_id: str | None = Field(default=None, alias="incidentId")


class SecOpsShadowFeedbackResponse(GeneratedModel):
    analyst_agreement_rate: str | None = Field(default=None, alias="analystAgreementRate")
    evaluated_incidents: int | None = Field(default=None, alias="evaluatedIncidents")
    incident_id: str | None = Field(default=None, alias="incidentId")
    installation_id: str | None = Field(default=None, alias="installationId")
    ready_for_auto_contain: bool | None = Field(default=None, alias="readyForAutoContain")
    recorded: bool | None = None
    shadow_days_elapsed: float | None = Field(default=None, alias="shadowDaysElapsed")
    template_id: str | None = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    verified_by_store: bool | None = Field(default=None, alias="verifiedByStore")


class SecOpsShadowPromoteRequest(GeneratedModel):
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    target_mode: str | None = Field(default=None, alias="targetMode")


class SecOpsShadowPromoteResponse(GeneratedModel):
    current_autonomy_mode: str | None = Field(default=None, alias="currentAutonomyMode")
    installation: Any = None
    previous_autonomy_mode: str | None = Field(default=None, alias="previousAutonomyMode")
    readiness: Any = None
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")


class SecOpsShadowReadinessResponse(GeneratedModel):
    agreed_incidents: int | None = Field(default=None, alias="agreedIncidents")
    analyst_agreement_rate: str | None = Field(default=None, alias="analystAgreementRate")
    blocking_reasons: list[str] | None = Field(default=None, alias="blockingReasons")
    current_autonomy_mode: str | None = Field(default=None, alias="currentAutonomyMode")
    eligible_for_hitl_gated: bool | None = Field(default=None, alias="eligibleForHitlGated")
    eligible_for_selective_auto_contain: bool | None = Field(default=None, alias="eligibleForSelectiveAutoContain")
    evaluated_incidents: int | None = Field(default=None, alias="evaluatedIncidents")
    has_active_roe: bool | None = Field(default=None, alias="hasActiveRoe")
    installation_id: str | None = Field(default=None, alias="installationId")
    min_analyst_agreement_rate_required: str | None = Field(default=None, alias="minAnalystAgreementRateRequired")
    min_evaluated_incidents_required: int | None = Field(default=None, alias="minEvaluatedIncidentsRequired")
    min_shadow_days_required: int | None = Field(default=None, alias="minShadowDaysRequired")
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    shadow_days_elapsed: float | None = Field(default=None, alias="shadowDaysElapsed")
    template_id: str | None = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    verified_by_store: bool | None = Field(default=None, alias="verifiedByStore")


class SelectedItem(GeneratedModel):
    pack: str | None = None
    rank: int | None = None
    score: float | None = None
    tool: str | None = None


class ServerCapabilitiesResponse(GeneratedModel):
    api_version: str | None = None
    backends: list[Any] | None = None
    brand: str | None = None
    default_backend: str | None = None
    default_placement_policy: str | None = None
    max_datums_per_step: int | None = None
    max_inline_batch_bytes: int | None = None
    max_tokens_per_step: int | None = None
    pricing_model: str | None = None
    verifier_boundaries: list[str] | None = None


class ServerMarketplaceLeaseRequest(GeneratedModel):
    escrow_hours: int | None = None
    gpu_index_mask: int | None = Field(default=None, alias="gpuIndexMask")
    gpu_slice_count: int | None = Field(default=None, alias="gpuSliceCount")
    grant_envelope: Any = Field(default=None, alias="grantEnvelope")
    is_whole_host: bool | None = Field(default=None, alias="isWholeHost")
    isolation_driver: str | None = Field(default=None, alias="isolationDriver")
    wallet_hold_id: Any = None


class ServiceAccountCredentialSummary(GeneratedModel):
    created_at: str | None = None
    credential_id: str | None = None
    expires_at: str | None = None
    kind: str | None = None
    label: str | None = None
    prefix: str | None = None
    revoked_at: str | None = None


class ServiceAccountDeleteResponse(GeneratedModel):
    deleted: bool | None = None
    service_account_id: str | None = None


class ServiceAccountListResponse(GeneratedModel):
    service_accounts: list[Any] | None = None


class ServiceAccountRecord(GeneratedModel):
    created_at: Any = None
    description: Any = None
    disabled: Any = None
    name: Any = None
    organization_id: Any = None
    scopes: list[str] | None = None
    service_account_id: Any = None
    status: Any = None
    updated_at: Any = None


class ServiceAccountResourceResponse(GeneratedModel):
    credential_id: Any = None
    deleted: Any = None
    federation_rules: Any = None
    organization_id: Any = None
    rule_id: Any = None
    service_account_id: Any = None
    service_accounts: Any = None
    status: Any = None


class ServiceAccountScopeListResponse(GeneratedModel):
    scopes: list[dict[str, Any]] | None = None


class SessionListResponse(GeneratedModel):
    sessions: list[Any] | None = None


class ShadowCalibrationUpdateBody(GeneratedModel):
    accepted_outcomes: int | None = None
    disagreement_clusters: list[Any] | None = None
    human_agreement_rate: Any = None
    min_human_agreement_rate: Any = None
    p95_latency_regression_pct: Any = None
    replayed_cases: int | None = None
    shadow_days_observed: int | None = None
    total_cost_usd: Any = None
    ungrounded_schema_refs: int | None = None


class SharedClusterSummaryRecord(GeneratedModel):
    access_level: Any = Field(default=None, alias="accessLevel")
    allow_service_accounts: Any = Field(default=None, alias="allowServiceAccounts")
    allowed_namespaces: Any = Field(default=None, alias="allowedNamespaces")
    approval_id: Any = Field(default=None, alias="approvalId")
    assigned_to_caller: Any = Field(default=None, alias="assignedToCaller")
    cluster_id: str | None = Field(default=None, alias="clusterId")
    cluster_name: str | None = Field(default=None, alias="clusterName")
    expires_at: Any = Field(default=None, alias="expiresAt")
    health: Any = None
    member_count: Any = Field(default=None, alias="memberCount")
    owner_org_id: Any = Field(default=None, alias="ownerOrgId")
    owner_org_name: Any = Field(default=None, alias="ownerOrgName")
    region: Any = None
    scope_kind: Any = Field(default=None, alias="scopeKind")
    status: str | None = None


class SharedVClusterChatCompletionRequest(GeneratedModel):
    max_tokens: int | None = Field(default=None, alias="maxTokens")
    messages: list[dict[str, Any]] | None = None
    model: str | None = None
    stream: bool | None = None
    temperature: float | None = None


class SnapshotSandboxRequest(GeneratedModel):
    name: Any = None


class SocLoraRlDispatchRequest(GeneratedModel):
    base_model_id: str | None = None
    baseline_cost_per_accepted_outcome_usd: Any = None
    baseline_heldout_fp_rate_pct: Any = None
    candidate_analyst_agreement_pct: Any = None
    candidate_cost_per_accepted_outcome_usd: Any = None
    candidate_heldout_fp_rate_pct: Any = None
    deployment_id: Any = None
    heldout_benchmark_texts: list[str] | None = None
    injection_or_ioc_bypasses: int | None = None
    max_staleness_lag: int | None = None
    policy_revision_id: Any = None
    policy_version: Any = None
    raw_traces: list[dict[str, Any]] | None = None
    training_run_id: Any = None
    verifier_env_slug: str | None = None


class SocLoraRlQualifyRequest(GeneratedModel):
    base_model_id: str | None = None
    baseline_cost_per_accepted_outcome_usd: Any = None
    baseline_heldout_fp_rate_pct: Any = None
    candidate_analyst_agreement_pct: Any = None
    candidate_cost_per_accepted_outcome_usd: Any = None
    candidate_heldout_fp_rate_pct: Any = None
    heldout_benchmark_texts: list[str] | None = None
    injection_or_ioc_bypasses: int | None = None
    raw_traces: list[dict[str, Any]] | None = None
    verifier_env_slug: str | None = None


class SourceDocument(GeneratedModel):
    source_id: str | None = None
    split: str | None = None
    text: str | None = None
    training_rights: bool | None = None
    version: str | None = None


class SplitPolicy(GeneratedModel):
    dev_after: Any = None
    dev_fraction: float | None = None
    max_candidates: int | None = None
    max_shingles: int | None = None
    near_duplicate_jaccard: float | None = None
    seed: int | None = None
    strategy: str | None = None
    test_after: Any = None
    test_fraction: float | None = None
    version: int | None = None


class SpotPriceQuoteEnvelope(GeneratedModel):
    billing_mode: str | None = Field(default=None, alias="billingMode")
    currency: str | None = None
    disruption_triggered: bool | None = Field(default=None, alias="disruptionTriggered")
    estimated_obtainability: Any = Field(default=None, alias="estimatedObtainability")
    expires_at: str | None = Field(default=None, alias="expiresAt")
    hourly_rate_usd: float | None = Field(default=None, alias="hourlyRateUsd")
    issued_at: str | None = Field(default=None, alias="issuedAt")
    max_hourly_price_usd: Any = Field(default=None, alias="maxHourlyPriceUsd")
    price_hold_until: Any = Field(default=None, alias="priceHoldUntil")
    price_quote_token: Any = Field(default=None, alias="priceQuoteToken")
    quote_id: str | None = Field(default=None, alias="quoteId")
    sku_id: str | None = Field(default=None, alias="skuId")
    supply_tier: Any = Field(default=None, alias="supplyTier")


class StartFastImageBuildRequest(GeneratedModel):
    content_encoding: Any = Field(default=None, alias="contentEncoding")
    context_archive_sha256: Any = Field(default=None, alias="contextArchiveSha256")
    context_size_bytes: Any = Field(default=None, alias="contextSizeBytes")


class StepAttribution(GeneratedModel):
    acu: float | None = None
    agent: str | None = None
    cache_hit: bool | None = None
    cache_reason: str | None = None
    credits: int | None = None
    kind: str | None = None
    model_tier: Any = None
    orchestration_min: float | None = None
    retrieval_rounds: int | None = None
    retrieval_selected: int | None = None
    router_decision: str | None = None
    sandbox_min: float | None = None
    step_id: str | None = None
    tokens_cached: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    tool_calls: list[Any] | None = None
    usd: float | None = None


class StreamBundleProxyRequest(GeneratedModel):
    goal: str | None = None
    run_id: Any = None
    thread_id: Any = None
    user_id: Any = None


class StreamWorkflowProxyRequest(GeneratedModel):
    initiator_id: Any = None
    input: dict[str, Any] | None = None
    run_id: Any = None
    thread_id: Any = None


class StudioConnectorDisconnectResponse(GeneratedModel):
    connection_id: str | None = Field(default=None, alias="connectionId")
    disconnected: bool | None = None


class StudioConnectorResponse(GeneratedModel):
    auth_status: Any = Field(default=None, alias="authStatus")
    auth_url: Any = Field(default=None, alias="authUrl")
    backing_id: Any = Field(default=None, alias="backingId")
    backing_type: Any = Field(default=None, alias="backingType")
    broker_tier: Any = Field(default=None, alias="brokerTier")
    connection_id: Any = Field(default=None, alias="connectionId")
    provider_id: Any = Field(default=None, alias="providerId")


class StudioFlowPublishResponse(GeneratedModel):
    digest: Any = None
    flow_id: Any = Field(default=None, alias="flowId")
    golden_eval_pass_rate_pct: Any = Field(default=None, alias="goldenEvalPassRatePct")
    immutable: bool | None = None
    published_at: Any = Field(default=None, alias="publishedAt")
    simulation_run_id: Any = Field(default=None, alias="simulationRunId")
    version: Any = None


class StudioFlowResponse(GeneratedModel):
    deployment_topology: Any = Field(default=None, alias="deploymentTopology")
    edges: list[dict[str, Any]] | None = None
    id: Any = None
    name: Any = None
    nodes: list[dict[str, Any]] | None = None
    origin: Any = None
    tool_manifest: Any = Field(default=None, alias="toolManifest")
    updated_at: Any = Field(default=None, alias="updatedAt")
    validation: Any = None


class StudioFlowValidationResponse(GeneratedModel):
    edge_count: int | None = Field(default=None, alias="edgeCount")
    has_guardrails: Any = Field(default=None, alias="hasGuardrails")
    has_human_approval: Any = Field(default=None, alias="hasHumanApproval")
    issues: list[dict[str, Any]] | None = None
    node_count: int | None = Field(default=None, alias="nodeCount")
    valid: bool | None = None
    warnings: list[dict[str, Any]] | None = None


class StudioGuardrailPolicyResponse(GeneratedModel):
    apply_on: Any = Field(default=None, alias="applyOn")
    updated_at: Any = Field(default=None, alias="updatedAt")


class StudioGuardrailTestResponse(GeneratedModel):
    apply_on: Any = Field(default=None, alias="applyOn")
    blocked: bool | None = None
    checks: list[dict[str, Any]] | None = None
    evaluated_at: Any = Field(default=None, alias="evaluatedAt")
    policy_name: Any = Field(default=None, alias="policyName")
    redacted: bool | None = None
    redacted_text: Any = Field(default=None, alias="redactedText")
    verdict: str | None = None


class StudioSimulationHardenResponse(GeneratedModel):
    hardening_applied: bool | None = Field(default=None, alias="hardeningApplied")
    rl_flywheel_handoff_ready: Any = Field(default=None, alias="rlFlywheelHandoffReady")
    updated_flow: Any = Field(default=None, alias="updatedFlow")


class StudioSimulationRunResponse(GeneratedModel):
    artifact_digest: Any = Field(default=None, alias="artifactDigest")
    bound_inventory_digest: Any = Field(default=None, alias="boundInventoryDigest")
    completed_at: Any = Field(default=None, alias="completedAt")
    dry_run_receipts: list[dict[str, Any]] | None = Field(default=None, alias="dryRunReceipts")
    golden_eval_summary: Any = Field(default=None, alias="goldenEvalSummary")
    ready_for_production_migration: Any = Field(default=None, alias="readyForProductionMigration")
    simulation_run_id: Any = Field(default=None, alias="simulationRunId")


class StudioWorkspaceResponse(GeneratedModel):
    connectors: list[dict[str, Any]] | None = None
    deployment_topologies: list[dict[str, Any]] | None = Field(default=None, alias="deploymentTopologies")
    flows: list[dict[str, Any]] | None = None
    guardrail_policy: Any = Field(default=None, alias="guardrailPolicy")
    guardrails: list[dict[str, Any]] | None = None
    nodes: list[dict[str, Any]] | None = None
    simulation_runs: list[dict[str, Any]] | None = Field(default=None, alias="simulationRuns")


class SubmitPrepaymentRemittanceAdviceRequest(GeneratedModel):
    bank_wire_reference: str | None = None
    invoice_id: Any = None
    remitted_amount_usd: Any = None
    remitter_bank_name: Any = None
    submitted_by: Any = None


class SupportRequestListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    requests: list[Any] | None = None
    total: Any = None


class SupportRequestRecord(GeneratedModel):
    created_at: Any = Field(default=None, alias="createdAt")
    id: str | None = None
    priority: Any = None
    status: str | None = None
    subject: Any = None


class SuspendResellerChildRequest(GeneratedModel):
    grant_envelope: Any = Field(default=None, alias="grantEnvelope")
    reason: str | None = None


class SwapClusterGenerationRequest(GeneratedModel):
    elapsed_hours: Any = None
    target_accelerator: str | None = None
    target_xpu_count: Any = None


class TemplateDiagnosticDto(GeneratedModel):
    code: str | None = None
    message: str | None = None
    remediation: Any = None
    severity: str | None = None
    stage: int | None = None


class TemplateDiffEntryDto(GeneratedModel):
    after: Any = None
    before: Any = None
    breaking: bool | None = None
    change_type: str | None = Field(default=None, alias="changeType")
    field: str | None = None


class TemplateEvalGateReportDto(GeneratedModel):
    adversarial_bypasses: int | None = Field(default=None, alias="adversarialBypasses")
    failures: list[str] | None = None
    min_pass_rate: float | None = Field(default=None, alias="minPassRate")
    pass_rate: float | None = Field(default=None, alias="passRate")
    passed: bool | None = None
    passed_cases: int | None = Field(default=None, alias="passedCases")
    total_cases: int | None = Field(default=None, alias="totalCases")


class TemplateInstallationRecord(GeneratedModel):
    agent_deployment_id: Any = Field(default=None, alias="agentDeploymentId")
    dedicated_pool_id: Any = Field(default=None, alias="dedicatedPoolId")
    delivery_mode: str | None = Field(default=None, alias="deliveryMode")
    diagnostics: list[Any] | None = None
    hive_program_id: Any = Field(default=None, alias="hiveProgramId")
    hosted_app_slug: Any = Field(default=None, alias="hostedAppSlug")
    hosted_app_sync_attempts: Any = Field(default=None, alias="hostedAppSyncAttempts")
    hosted_app_sync_error: Any = Field(default=None, alias="hostedAppSyncError")
    hosted_app_sync_status: Any = Field(default=None, alias="hostedAppSyncStatus")
    hosted_app_sync_updated_at: Any = Field(default=None, alias="hostedAppSyncUpdatedAt")
    installation_id: str | None = Field(default=None, alias="installationId")
    installed_at: str | None = Field(default=None, alias="installedAt")
    installed_by: str | None = Field(default=None, alias="installedBy")
    materialized_ir_digest: str | None = Field(default=None, alias="materializedIrDigest")
    provisioned_vault_id: Any = Field(default=None, alias="provisionedVaultId")
    reimaginer_engagement_id: Any = Field(default=None, alias="reimaginerEngagementId")
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    status: str | None = None
    studio_flow_id: Any = Field(default=None, alias="studioFlowId")
    template_id: str | None = Field(default=None, alias="templateId")
    template_version: str | None = Field(default=None, alias="templateVersion")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    upgrade_available_version: Any = Field(default=None, alias="upgradeAvailableVersion")


class TemplateInstallationsListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    installations: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TemplateSummaryRecord(GeneratedModel):
    backoffice_overlay: Any = Field(default=None, alias="backofficeOverlay")
    certification_tier: str | None = Field(default=None, alias="certificationTier")
    credit_eligible_first_party: bool | None = Field(default=None, alias="creditEligibleFirstParty")
    cx_overlay: Any = Field(default=None, alias="cxOverlay")
    deprecated_at: Any = Field(default=None, alias="deprecatedAt")
    fde_overlay: Any = Field(default=None, alias="fdeOverlay")
    finops_overlay: Any = Field(default=None, alias="finopsOverlay")
    finserv_overlay: Any = Field(default=None, alias="finservOverlay")
    healthcare_overlay: Any = Field(default=None, alias="healthcareOverlay")
    industry_tags: list[str] | None = Field(default=None, alias="industryTags")
    ir_kind: str | None = Field(default=None, alias="irKind")
    itsm_sre_overlay: Any = Field(default=None, alias="itsmSreOverlay")
    latest_version: str | None = Field(default=None, alias="latestVersion")
    min_policy_tier: str | None = Field(default=None, alias="minPolicyTier")
    name: str | None = None
    owner_tenant_id: Any = Field(default=None, alias="ownerTenantId")
    recommended_compute_profile: str | None = Field(default=None, alias="recommendedComputeProfile")
    regulatory_mappings: list[str] | None = Field(default=None, alias="regulatoryMappings")
    required_packs: list[str] | None = Field(default=None, alias="requiredPacks")
    requires_signed_roe: bool | None = Field(default=None, alias="requiresSignedRoe")
    secops_overlay: Any = Field(default=None, alias="secopsOverlay")
    summary: str | None = None
    supported_modes: list[str] | None = Field(default=None, alias="supportedModes")
    target_segments: list[str] | None = Field(default=None, alias="targetSegments")
    template_id: str | None = Field(default=None, alias="templateId")
    updated_at: str | None = Field(default=None, alias="updatedAt")
    vertical: str | None = None
    visibility: str | None = None


class TemplateUpgradeResponse(GeneratedModel):
    diff: Any = None
    eval_gate: Any = Field(default=None, alias="evalGate")
    installation: Any = None
    rollback_available: bool | None = Field(default=None, alias="rollbackAvailable")


class TemplateVersionDiffDto(GeneratedModel):
    breaking: bool | None = None
    entries: list[Any] | None = None
    from_version: str | None = Field(default=None, alias="fromVersion")
    template_id: str | None = Field(default=None, alias="templateId")
    to_version: str | None = Field(default=None, alias="toVersion")


class TemplateVersionRecord(GeneratedModel):
    canonical_digest: str | None = Field(default=None, alias="canonicalDigest")
    ir_kind: str | None = Field(default=None, alias="irKind")
    published_at: str | None = Field(default=None, alias="publishedAt")
    published_by: str | None = Field(default=None, alias="publishedBy")
    qualification_report: dict[str, Any] | None = Field(default=None, alias="qualificationReport")
    revoked_at: Any = Field(default=None, alias="revokedAt")
    signature: str | None = None
    spec: dict[str, Any] | None = None
    template_id: str | None = Field(default=None, alias="templateId")
    verifier_env_ref: Any = Field(default=None, alias="verifierEnvRef")
    version: str | None = None


class TemplatesListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    templates: list[Any] | None = None


class TextTokensChunk(GeneratedModel):
    kind: str | None = None
    tokens: list[int] | None = None


class TierAndCreditsSnapshot(GeneratedModel):
    cash_balance_cents: int | None = None
    cumulative_paid_deposit_cents: int | None = None
    currency: str | None = None
    daily_spend_cap_cents: int | None = None
    effective_top_up_max_cents: int | None = None
    effective_top_up_min_cents: int | None = None
    first_top_up_min_cents: int | None = None
    gtc_enrollment: Any = None
    max_concurrent_sandboxes: int | None = None
    max_xpus: int | None = None
    next_tier: Any = None
    next_tier_remaining_cents: int | None = None
    next_tier_threshold_cents: Any = None
    organization_id: str | None = None
    override_tier: Any = None
    promo_balance_cents: int | None = None
    promo_expires_at: Any = None
    promo_wallet_lago_id: Any = None
    promo_zero_burn_only: bool | None = None
    rpm_limit: int | None = None
    spend_tier: str | None = None
    subsequent_top_up_min_cents: int | None = None
    tier_label: str | None = None
    tpm_limit: int | None = None


class TinkerSamplingParams(GeneratedModel):
    max_tokens: int | None = None
    seed: Any = None
    stop: list[str] | None = None
    temperature: float | None = None
    top_k: Any = None
    top_p: float | None = None


class TokenizerIdentity(GeneratedModel):
    context: int | None = None
    model: str | None = None
    revision: str | None = None


class ToolCallAttribution(GeneratedModel):
    acu: float | None = None
    credits: int | None = None
    pack: str | None = None
    scoped: bool | None = None
    tool: str | None = None
    usd: float | None = None


class TraceCorrectionProposalResponse(GeneratedModel):
    app_slug: Any = Field(default=None, alias="appSlug")
    base_version: Any = Field(default=None, alias="baseVersion")
    correction_id: Any = Field(default=None, alias="correctionId")
    created_at: Any = Field(default=None, alias="createdAt")
    diffs: list[dict[str, Any]] | None = None
    feedback: Any = None
    flow_id: Any = Field(default=None, alias="flowId")
    golden_eval: Any = Field(default=None, alias="goldenEval")
    proposed_version: Any = Field(default=None, alias="proposedVersion")
    status: str | None = None
    summary: Any = None
    trace_id: Any = Field(default=None, alias="traceId")


class TraceDeleteResponse(GeneratedModel):
    deleted: Any = None
    deleted_count: Any = Field(default=None, alias="deletedCount")
    status: str | None = None
    trace_id: Any = Field(default=None, alias="traceId")


class TraceListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    traces: list[Any] | None = None


class TraceRecord(GeneratedModel):
    axiom_dataset_policy_hash: str | None = Field(default=None, alias="axiomDatasetPolicyHash")
    created_at: str | None = Field(default=None, alias="createdAt")
    episode_id: str | None = Field(default=None, alias="episodeId")
    expected_signals: dict[str, Any] | None = Field(default=None, alias="expectedSignals")
    family_id: str | None = Field(default=None, alias="familyId")
    id: str | None = None
    ingest_bytes: int | None = Field(default=None, alias="ingestBytes")
    model_id: str | None = Field(default=None, alias="modelId")
    partition: str | None = None
    pii_redactions_count: int | None = Field(default=None, alias="piiRedactionsCount")
    promoted_targets: list[str] | None = Field(default=None, alias="promotedTargets")
    query_egress_cost_usd: float | None = Field(default=None, alias="queryEgressCostUsd")
    redacted_completion: str | None = Field(default=None, alias="redactedCompletion")
    redacted_prompt: str | None = Field(default=None, alias="redactedPrompt")
    retention_days: int | None = Field(default=None, alias="retentionDays")
    reward: Any = None
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    run_id: str | None = Field(default=None, alias="runId")
    source: str | None = None
    template_id: Any = Field(default=None, alias="templateId")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    training_opt_in: bool | None = Field(default=None, alias="trainingOptIn")
    verifier_env_ref: Any = Field(default=None, alias="verifierEnvRef")


class TrainingActivationRequestResponse(GeneratedModel):
    model_id: Any = Field(default=None, alias="modelId")
    request_id: Any = Field(default=None, alias="requestId")
    status: str | None = None


class TrainingArtifactPromoteResponse(GeneratedModel):
    artifact_id: Any = Field(default=None, alias="artifactId")
    deployment_id: Any = Field(default=None, alias="deploymentId")
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    status: str | None = None


class TrainingArtifactsListResponse(GeneratedModel):
    artifacts: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TrainingAsyncRlStepResponse(GeneratedModel):
    environment_slug: Any = Field(default=None, alias="environmentSlug")
    kl_divergence: Any = Field(default=None, alias="klDivergence")
    mfu_pct: Any = Field(default=None, alias="mfuPct")
    plane1_actor_rollout_accelerator: Any = Field(default=None, alias="plane1ActorRolloutAccelerator")
    plane1_group_size: Any = Field(default=None, alias="plane1GroupSize")
    plane2_gpu_occupancy_tool_wait: Any = Field(default=None, alias="plane2GpuOccupancyToolWait")


class TrainingCheckpointItem(GeneratedModel):
    artifact_id: Any = Field(default=None, alias="artifactId")
    checkpoint_id: str | None = Field(default=None, alias="checkpointId")
    created_at: Any = Field(default=None, alias="createdAt")
    eval_score: Any = Field(default=None, alias="evalScore")
    is_final: Any = Field(default=None, alias="isFinal")
    promoted: bool | None = None
    step: Any = None
    uri: Any = None


class TrainingCheckpointsResponse(GeneratedModel):
    checkpoints: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    job_id: str | None = Field(default=None, alias="jobId")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TrainingDatasetRenderSamplesResponse(GeneratedModel):
    base_model: Any = Field(default=None, alias="baseModel")
    dataset_id: str | None = Field(default=None, alias="datasetId")
    samples: list[Any] | None = None


class TrainingDatasetUploadEndpointResponse(GeneratedModel):
    dataset_id: Any = Field(default=None, alias="datasetId")
    expires_at: Any = Field(default=None, alias="expiresAt")
    headers: dict[str, Any] | None = None
    method: str | None = None
    upload_url: str | None = Field(default=None, alias="uploadUrl")
    uri: Any = None


class TrainingDatasetsListResponse(GeneratedModel):
    datasets: list[Any] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TrainingEventsResponse(GeneratedModel):
    events: list[dict[str, Any]] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    job_id: str | None = Field(default=None, alias="jobId")
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TrainingGpuTypeItem(GeneratedModel):
    gpu_type: str | None = Field(default=None, alias="gpuType")
    max_gpu_count: Any = Field(default=None, alias="maxGpuCount")


class TrainingIntent(GeneratedModel):
    capability_requirements: Any = None
    context: int | None = None
    dataset_kind: str | None = None
    evaluation_gpu_seconds: float | None = None
    generation_gpu_seconds: float | None = None
    generation_tokens: int | None = None
    goal: Any = None
    gpu_count: int | None = None
    grpo: Any = None
    hardware: str | None = None
    max_gpu_seconds: float | None = None
    max_trials: int | None = None
    metric: str | None = None
    min_gain: float | None = None
    min_score: float | None = None
    model: str | None = None
    require_serving: bool | None = None
    review_accepted: bool | None = None
    revision: str | None = None
    runtime: str | None = None
    tokenizer_implementation: Any = None
    train_tokens: int | None = None
    training_rights: bool | None = None


class TrainingJobRecord(GeneratedModel):
    base_model: str | None = Field(default=None, alias="baseModel")
    created_at: str | None = Field(default=None, alias="createdAt")
    error_code: Any = Field(default=None, alias="errorCode")
    error_message: Any = Field(default=None, alias="errorMessage")
    id: str | None = None
    kind: Any = None
    metrics: Any = None
    output_uri: Any = Field(default=None, alias="outputUri")
    promotion_profile: Any = Field(default=None, alias="promotionProfile")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")
    waiting_for_gpu_since: Any = Field(default=None, alias="waitingForGpuSince")


class TrainingJobsListResponse(GeneratedModel):
    gpu_types: list[Any] | None = Field(default=None, alias="gpuTypes")
    has_more: bool | None = Field(default=None, alias="hasMore")
    jobs: list[Any] | None = None
    next_cursor: Any = Field(default=None, alias="nextCursor")


class TrainingPlanRecord(GeneratedModel):
    base_model: str | None = Field(default=None, alias="baseModel")
    cost_estimate: dict[str, Any] | None = Field(default=None, alias="costEstimate")
    dataset_id: Any = Field(default=None, alias="datasetId")
    job_id: Any = Field(default=None, alias="jobId")
    kind: Any = None
    plan_hash: Any = Field(default=None, alias="planHash")
    plan_id: str | None = Field(default=None, alias="planId")
    status: str | None = None
    tenant_id: str | None = Field(default=None, alias="tenantId")


class TrainingPlanSweepResponse(GeneratedModel):
    jobs: list[Any] | None = None
    plan_id: Any = Field(default=None, alias="planId")
    status: str | None = None


class TrainingPlansListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    plans: list[Any] | None = None


class TrainingReportResponse(GeneratedModel):
    job_id: Any = Field(default=None, alias="jobId")
    metrics: dict[str, Any] | None = None
    status: Any = None
    summary: Any = None


class TrainingRewardCurveResponse(GeneratedModel):
    job_id: str | None = Field(default=None, alias="jobId")
    loss_points: list[dict[str, Any]] | None = Field(default=None, alias="lossPoints")
    points: list[dict[str, Any]] | None = None


class TrainingScoreboardEntry(GeneratedModel):
    baseline: Any = None
    candidate: Any = None
    delta: Any = None
    metric: str | None = None
    passed: Any = None


class TrainingScoreboardResponse(GeneratedModel):
    entries: list[Any] | None = None
    job_id: Any = Field(default=None, alias="jobId")


class TrainingVolumeRecord(GeneratedModel):
    created_at: str | None = Field(default=None, alias="createdAt")
    fixed_floor_usd: float | None = Field(default=None, alias="fixedFloorUsd")
    id: str | None = None
    kms_dsse_signed: bool | None = Field(default=None, alias="kmsDsseSigned")
    monthly_rate_usd_per_gib: float | None = Field(default=None, alias="monthlyRateUsdPerGib")
    name: str | None = None
    region: str | None = None
    size_gib: int | None = Field(default=None, alias="sizeGib")
    status: str | None = None
    storage_tier: str | None = Field(default=None, alias="storageTier")
    storage_tier_group: Any = Field(default=None, alias="storageTierGroup")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    used_gib: float | None = Field(default=None, alias="usedGib")


class TranscribeAgentVoiceBody(GeneratedModel):
    audio_base64: str | None = Field(default=None, alias="audioBase64")
    language: str | None = None
    mime_type: str | None = Field(default=None, alias="mimeType")
    prompt_hint: Any = Field(default=None, alias="promptHint")


class TrialControl(GeneratedModel):
    action: str | None = None
    expected_version: str | None = None


class TriggerComputePodSnapshotRequest(GeneratedModel):
    snapshot_id: Any = Field(default=None, alias="snapshotId")
    timeout_seconds: float | None = Field(default=None, alias="timeoutSeconds")
    wait_ready: bool | None = Field(default=None, alias="waitReady")


class TriggerSelfHealRequest(GeneratedModel):
    fault_trigger: str | None = None
    faulted_unit_id: Any = None


class UnifiedTrainingSubmitRequest(GeneratedModel):
    kind: Any = None
    spec: dict[str, Any] | None = None


class UpdateAgentDeploymentBody(GeneratedModel):
    agent_learning_enabled: Any = Field(default=None, alias="agentLearningEnabled")
    agent_plan_tier: Any = Field(default=None, alias="agentPlanTier")
    ai_node_pool: Any = Field(default=None, alias="aiNodePool")
    auto_promote_on_flywheel_win: Any = Field(default=None, alias="autoPromoteOnFlywheelWin")
    availability_strategy: Any = Field(default=None, alias="availabilityStrategy")
    cluster_id: Any = Field(default=None, alias="clusterId")
    compute_node_pool: Any = Field(default=None, alias="computeNodePool")
    compute_runtime: Any = Field(default=None, alias="computeRuntime")
    dedicated_compute_enabled: Any = Field(default=None, alias="dedicatedComputeEnabled")
    dedicated_compute_instance_count: Any = Field(default=None, alias="dedicatedComputeInstanceCount")
    dedicated_compute_instance_type: Any = Field(default=None, alias="dedicatedComputeInstanceType")
    dedicated_monthly_commitment_usd: Any = Field(default=None, alias="dedicatedMonthlyCommitmentUsd")
    execution_target: Any = Field(default=None, alias="executionTarget")
    inference_tier: Any = Field(default=None, alias="inferenceTier")
    lane: Any = None
    mcp_server_ids: Any = Field(default=None, alias="mcpServerIds")
    name: Any = None
    packs: Any = None
    sandbox_runtime: Any = Field(default=None, alias="sandboxRuntime")
    system_prompt: Any = Field(default=None, alias="systemPrompt")
    vault_ids: Any = Field(default=None, alias="vaultIds")


class UpdateAgentMcpServerBody(GeneratedModel):
    api_key: Any = Field(default=None, alias="apiKey")
    api_key_header: Any = Field(default=None, alias="apiKeyHeader")
    auth_type: Any = Field(default=None, alias="authType")
    bearer_token: Any = Field(default=None, alias="bearerToken")
    composio_entity_id: Any = Field(default=None, alias="composioEntityId")
    custom_headers: Any = Field(default=None, alias="customHeaders")
    description: Any = None
    enabled: Any = None
    name: Any = None
    oauth_access_token: Any = Field(default=None, alias="oauthAccessToken")
    oauth_authorize_url: Any = Field(default=None, alias="oauthAuthorizeUrl")
    oauth_client_id: Any = Field(default=None, alias="oauthClientId")
    oauth_client_secret: Any = Field(default=None, alias="oauthClientSecret")
    oauth_scopes: Any = Field(default=None, alias="oauthScopes")
    oauth_token_url: Any = Field(default=None, alias="oauthTokenUrl")
    server_url: Any = Field(default=None, alias="serverUrl")
    tools: Any = None
    transport: Any = None


class UpdateAgentVaultBody(GeneratedModel):
    access_key_id: Any = Field(default=None, alias="accessKeyId")
    allowed_group_ids: Any = Field(default=None, alias="allowedGroupIds")
    allowed_user_ids: Any = Field(default=None, alias="allowedUserIds")
    auth_mode: Any = Field(default=None, alias="authMode")
    auth_type: Any = Field(default=None, alias="authType")
    description: Any = None
    enabled: Any = None
    endpoint_url: Any = Field(default=None, alias="endpointUrl")
    external_vault_bearer_token: Any = Field(default=None, alias="externalVaultBearerToken")
    external_vault_url: Any = Field(default=None, alias="externalVaultUrl")
    kms_key_arn: Any = Field(default=None, alias="kmsKeyArn")
    name: Any = None
    prefix: Any = None
    read_only: Any = Field(default=None, alias="readOnly")
    role_arn: Any = Field(default=None, alias="roleArn")
    secret_access_key: Any = Field(default=None, alias="secretAccessKey")


class UpdateAuditLogConfigPayload(GeneratedModel):
    enabled: Any = None
    flush_interval_seconds: Any = Field(default=None, alias="flushIntervalSeconds")
    max_batch_bytes: Any = Field(default=None, alias="maxBatchBytes")
    policy_profile: Any = Field(default=None, alias="policyProfile")
    query_ingest_enabled: Any = Field(default=None, alias="queryIngestEnabled")


class UpdateClusterMaintenancePolicyRequest(GeneratedModel):
    auto_converge_gpu_nodes_when_idle: Any = None
    exclusion_reason: Any = None
    exclusion_scope: Any = None
    freeze_days: Any = None
    recurrence: Any = None
    recurring_window_end_time: Any = None
    recurring_window_start_time: Any = None


class UpdateClusterStorageRequest(GeneratedModel):
    local_nvme_mode: Any = None
    lustre_capacity_gib: Any = None
    lustre_enabled: Any = None
    lustre_tier_mbps_per_tib: Any = None
    object_storage_capacity_gib: Any = None
    prefer_hyperdisk_ml_weights: Any = None
    rapid_cache_enabled: Any = None
    shared_storage_group_id: Any = None
    storage_bucket_scope: Any = None
    storage_tier: Any = None
    storage_tier_group: Any = None
    workload_mode: Any = None


class UpdateDeploymentRequest(GeneratedModel):
    gpu_count: Any = Field(default=None, alias="gpuCount")
    labels: Any = None
    max_model_len: Any = Field(default=None, alias="maxModelLen")
    max_replicas: Any = Field(default=None, alias="maxReplicas")
    min_replicas: Any = Field(default=None, alias="minReplicas")
    storage: Any = None
    tensor_parallel_size: Any = Field(default=None, alias="tensorParallelSize")


class UpdateElasticYieldPolicyRequest(GeneratedModel):
    aws_account_id: Any = Field(default=None, alias="awsAccountId")
    cluster_tier: str | None = Field(default=None, alias="clusterTier")
    elastic_yield_enabled: bool | None = Field(default=None, alias="elasticYieldEnabled")
    explicit_contractual_opt_in: bool | None = Field(default=None, alias="explicitContractualOptIn")
    floor_rate_usd_per_gpu_hour: float | None = Field(default=None, alias="floorRateUsdPerGpuHour")
    lending_limit: int | None = Field(default=None, alias="lendingLimit")
    min_owner_cooldown_seconds: int | None = Field(default=None, alias="minOwnerCooldownSeconds")


class UpdateKubectlFirewallRequest(GeneratedModel):
    authorized_cidrs: Any = None
    public_access_enabled: bool | None = None
    security_risk_acknowledged: bool | None = None


class UpdateMarketplaceHostPricingRequest(GeneratedModel):
    allow_clusters: Any = None
    allow_containers: Any = None
    clear_cluster_whole_host_rate: bool | None = None
    clear_gpu_spot_min: bool | None = None
    cluster_whole_host_usd_hr: Any = None
    direct_port_usd_hr: Any = None
    gpu_on_demand_usd_hr: Any = None
    gpu_spot_min_usd_hr: Any = None
    grant_envelope: Any = None
    max_rental_seconds: Any = None
    min_rental_seconds: Any = None
    net_egress_usd_gb: Any = None
    net_ingress_usd_gb: Any = None
    storage_active_usd_gb_month: Any = None
    storage_stopped_usd_gb_month: Any = None


class UpdateNodeRemoteAccessRequest(GeneratedModel):
    node_admin_enabled: bool | None = Field(default=None, alias="nodeAdminEnabled")
    node_admin_risk_acknowledged: bool | None = Field(default=None, alias="nodeAdminRiskAcknowledged")
    node_remote_access_authorized_cidrs: Any = Field(default=None, alias="nodeRemoteAccessAuthorizedCidrs")
    node_remote_access_enabled: bool | None = Field(default=None, alias="nodeRemoteAccessEnabled")
    reimage_workflow_requested: bool | None = Field(default=None, alias="reimageWorkflowRequested")


class UpdateOrgAuditConfigPayload(GeneratedModel):
    flush_interval_seconds: Any = Field(default=None, alias="flushIntervalSeconds")
    include_categories: Any = Field(default=None, alias="includeCategories")
    retention_days: Any = Field(default=None, alias="retentionDays")
    streaming_enabled: Any = Field(default=None, alias="streamingEnabled")


class UpdateOrganizationResidencyPolicyRequest(GeneratedModel):
    account_residency_mode: str | None = Field(default=None, alias="accountResidencyMode")


class UpdateServiceAccountRequest(GeneratedModel):
    description: str | None = None
    name: str | None = None
    scopes: list[str] | None = None


class UpdateTraceConsentRequest(GeneratedModel):
    training_opt_in: bool | None = Field(default=None, alias="trainingOptIn")


class UpgradeClusterControlPlaneRequest(GeneratedModel):
    allow_multi_hop: bool | None = None
    create_backing_store_snapshot: bool | None = None
    defer_gpu_node_pool_upgrade: Any = None
    disruption_mode: Any = None
    simulate_postflight_failure: bool | None = None
    soak_duration_seconds: int | None = None
    target_kubernetes_track: Any = None
    target_kubernetes_version: Any = None
    target_v_cluster_version: Any = None


class UpgradeInstallationRequest(GeneratedModel):
    backoffice_overlay_overrides: Any = Field(default=None, alias="backofficeOverlayOverrides")
    cx_overlay_overrides: Any = Field(default=None, alias="cxOverlayOverrides")
    fde_overlay_overrides: Any = Field(default=None, alias="fdeOverlayOverrides")
    finops_overlay_overrides: Any = Field(default=None, alias="finopsOverlayOverrides")
    finserv_overlay_overrides: Any = Field(default=None, alias="finservOverlayOverrides")
    guardrail_overrides: Any = Field(default=None, alias="guardrailOverrides")
    healthcare_overlay_overrides: Any = Field(default=None, alias="healthcareOverlayOverrides")
    itsm_sre_overlay_overrides: Any = Field(default=None, alias="itsmSreOverlayOverrides")
    parameter_overrides: dict[str, Any] | None = Field(default=None, alias="parameterOverrides")
    roe_attestation_id: Any = Field(default=None, alias="roeAttestationId")
    run_eval_gate: bool | None = Field(default=None, alias="runEvalGate")
    secops_overrides: Any = Field(default=None, alias="secopsOverrides")
    target_version: str | None = Field(default=None, alias="targetVersion")


class UpgradeOpenShellRequest(GeneratedModel):
    target_tier: str | None = Field(default=None, alias="targetTier")


class UploadRequest(GeneratedModel):
    content_type: str | None = Field(default=None, alias="contentType")
    filename: str | None = None
    kind: str | None = None


class UsageAlertsResponse(GeneratedModel):
    alerts: list[dict[str, Any]] | None = None


class UsageAuthorizationCheckResponse(GeneratedModel):
    allowed: bool | None = None
    billing_unit: Any = Field(default=None, alias="billingUnit")
    credits_per_acu: Any = Field(default=None, alias="creditsPerAcu")
    estimated_acu: Any = Field(default=None, alias="estimatedAcu")
    estimated_credits: Any = Field(default=None, alias="estimatedCredits")
    included_acu: Any = Field(default=None, alias="includedAcu")
    plan_name: Any = Field(default=None, alias="planName")
    reason: Any = None
    remaining_acu: Any = Field(default=None, alias="remainingAcu")
    source: Any = None


class UsageQuotaResponse(GeneratedModel):
    freshness_sla_seconds: Any = Field(default=None, alias="freshnessSlaSeconds")
    source_message: Any = Field(default=None, alias="sourceMessage")
    source_status: Any = Field(default=None, alias="sourceStatus")
    tenant_id: Any = Field(default=None, alias="tenantId")
    usage_source_connected: Any = Field(default=None, alias="usageSourceConnected")


class UsageRunReceiptResponse(GeneratedModel):
    by_model: dict[str, Any] | None = Field(default=None, alias="byModel")
    organization_id: Any = Field(default=None, alias="organizationId")
    run_id: Any = Field(default=None, alias="runId")
    source: Any = None
    step_count: int | None = Field(default=None, alias="stepCount")
    steps: list[dict[str, Any]] | None = None
    total_acu: float | None = Field(default=None, alias="totalAcu")


class UsageSummaryResponse(GeneratedModel):
    freshness_sla_seconds: Any = Field(default=None, alias="freshnessSlaSeconds")
    source_message: Any = Field(default=None, alias="sourceMessage")
    source_status: Any = Field(default=None, alias="sourceStatus")
    tenant_id: Any = Field(default=None, alias="tenantId")
    total_requests: Any = Field(default=None, alias="totalRequests")
    total_tokens: Any = Field(default=None, alias="totalTokens")
    usage_source_connected: Any = Field(default=None, alias="usageSourceConnected")


class ValidateEvaluatorResponse(GeneratedModel):
    details: Any = None
    evaluator_id: str | None = Field(default=None, alias="evaluatorId")
    reward: Any = None
    valid: bool | None = None


class ValidationCheck(GeneratedModel):
    artifact_batch_id: Any = None
    artifact_ids: list[str] | None = None
    check_id: str | None = None
    exit_code: Any = None
    finished_at: str | None = None
    message: str | None = None
    observed: Any = None
    scope: str | None = None
    started_at: str | None = None
    status: str | None = None
    suite: str | None = None
    target_id: str | None = None
    transport: Any = None
    unit: str | None = None


class ValidationError(GeneratedModel):
    ctx: dict[str, Any] | None = None
    input: Any = None
    loc: list[Any] | None = None
    msg: str | None = None
    type: str | None = None


class ValidationRunListResponse(GeneratedModel):
    allowed_actions: list[str] | None = None
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    runs: list[Any] | None = None


class ValidationRunRecord(GeneratedModel):
    allocation_fingerprint: Any = None
    artifacts: list[dict[str, Any]] | None = None
    attempt: Any = None
    checks: list[dict[str, Any]] | None = None
    contract_reference: Any = None
    expected_node_ids: list[str] | None = None
    finished_at: Any = None
    handoff_reasons: list[str] | None = None
    handoffs: list[dict[str, Any]] | None = None
    policy: Any = None
    run_id: str | None = None
    status: Any = None
    supersedes_run_id: Any = None
    vcluster_id: Any = None


class VectorMapArtifactManifest(GeneratedModel):
    clusters: list[Any] | None = None
    coords_sha256: Any = None
    created_at: str | None = None
    dropped_zero_norm_count: int | None = None
    embedding_dimensions: int | None = None
    embedding_space_id: Any = None
    expires_at: str | None = None
    explained_variance_ratio: Any = None
    map_id: Any = None
    meta_sha256: Any = None
    method: Any = None
    organization_id: Any = None
    point_count: int | None = None
    private_point_count: int | None = None
    projection_mode: Any = None
    projector_sha256: Any = None
    public_point_count: int | None = None
    reference_manifold_id: Any = None
    sampled: bool | None = None
    schema_version: int | None = None
    scopes: list[Any] | None = None


class VectorMapClusterSummary(GeneratedModel):
    centroid: list[Any] | None = None
    cluster_id: int | None = None
    keywords: list[str] | None = None
    label: str | None = None
    point_count: int | None = None


class VectorMapJobStatus(GeneratedModel):
    created_at: str | None = None
    error_code: Any = None
    job_id: Any = None
    manifest: Any = None
    map_id: Any = None
    organization_id: Any = None
    progress_pct: int | None = None
    status: Any = None
    updated_at: str | None = None
    workflow_id: str | None = None


class VectorMapPointsResponse(GeneratedModel):
    clusters: list[dict[str, Any]] | None = None
    coords: list[list[float]] | None = None
    embedding_space_id: Any = None
    filtered_out_count: int | None = None
    map_id: str | None = None
    method: Any = None
    point_count: int | None = None
    points: list[dict[str, Any]] | None = None
    projection_mode: Any = None


class VectorMapRequest(GeneratedModel):
    allow_unlabelled_legacy: bool | None = None
    court_codes: list[Any] | None = None
    document_categories: list[Any] | None = None
    embedding_space_id: Any = None
    max_points: int | None = None
    method: Any = None
    n_clusters: Any = None
    projection_mode: Any = None
    reference_manifold_id: Any = None
    scopes: list[Any] | None = None
    seed: int | None = None
    source_backend: Any = None
    vault_ids: list[Any] | None = None


class VerificationReceipt(GeneratedModel):
    claims: list[Any] | None = None
    gate: Any = None
    refused: bool | None = None
    tier: Any = None


class VerifyAttestationRequest(GeneratedModel):
    payload: str | None = None
    payload_sha256: Any = Field(default=None, alias="payloadSha256")
    payload_type: str | None = Field(default=None, alias="payloadType")
    signatures: list[dict[str, Any]] | None = None


class VerifyAttestationResponse(GeneratedModel):
    payload_sha256: Any = Field(default=None, alias="payloadSha256")
    reasons: list[str] | None = None
    statement: Any = None
    verified: bool | None = None


class VerifyBenchmarkAttestationRequest(GeneratedModel):
    payload: str | None = None
    payload_sha256: Any = Field(default=None, alias="payloadSha256")
    payload_type: str | None = Field(default=None, alias="payloadType")
    signatures: list[dict[str, Any]] | None = None


class VerifySpotTestEnvironmentRequest(GeneratedModel):
    cloud_provider: str | None = None
    execution_mode: str | None = None


class VerifyVClusterWorkloadRequest(GeneratedModel):
    simulated_gpus_per_pod: int | None = None
    vcluster_names: list[str] | None = None
    worker_pods_per_v_cluster: int | None = None


class Viewers(GeneratedModel):
    viewer_ids: list[str] | None = Field(default=None, alias="viewerIds")


class VolumeDeleteResponse(GeneratedModel):
    status: str | None = None
    volume_id: Any = None


class VolumeListResponse(GeneratedModel):
    has_more: bool | None = Field(default=None, alias="hasMore")
    next_cursor: Any = Field(default=None, alias="nextCursor")
    volumes: list[Any] | None = None


class WebhookRegisterResponse(GeneratedModel):
    status: str | None = None
    url: str | None = None


class WebhookTestResponse(GeneratedModel):
    http_status: int | None = Field(default=None, alias="httpStatus")
    status: str | None = None


class WeightsSpec(GeneratedModel):
    repo: str | None = None
    revision: Any = None
    source: str | None = None
