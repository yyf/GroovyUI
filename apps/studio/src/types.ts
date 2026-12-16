export type WorkflowNode = {
  id: string;
  type: string;
  pos?: { x: number; y: number };
  widgets: Record<string, unknown>;
};

export type WorkflowLink = {
  id: string;
  from: [string, number];
  to: [string, number];
  type: string;
  /** Optional stroke from EDGE_COLOR_PALETTE; omit = socket-type default. */
  color?: string;
};

export type WorkflowGroup = {
  id: string;
  title: string;
  node_ids: string[];
  color?: string;
  collapsed?: boolean;
  proxy_pos?: { x: number; y: number };
};

export type ModulePort = {
  id: string;
  name: string;
  type: string;
  node_id: string;
  slot: number;
  direction: "in" | "out";
};

export type WorkflowModule = {
  schema_version: string;
  metadata: { title: string; description?: string };
  nodes: WorkflowNode[];
  links: WorkflowLink[];
  inlets?: ModulePort[];
  outlets?: ModulePort[];
};

export type Workflow = {
  schema_version: string;
  groovy_version: string;
  id: string;
  metadata: { title: string; description?: string };
  nodes: WorkflowNode[];
  links: WorkflowLink[];
  groups: WorkflowGroup[];
  view?: { zoom: number; pan: { x: number; y: number } };
};

export type NodeWidgetSpec = {
  name: string;
  type: string;
  default?: unknown;
  optional?: boolean;
  description?: string;
  min?: number;
  max?: number;
  step?: number;
  /** When true (from node INPUT_TYPES meta), Inspector uses a multi-line textarea. */
  multiline?: boolean;
};

export type InferenceParamSpec = {
  name: string;
  type: string;
  default?: unknown;
  min?: number;
  max?: number;
  step?: number;
  description?: string;
};

export type ModelBrowserLaunch = {
  /** Legacy `"recommend"` is accepted and mapped to Search (recommender merged into Search). */
  mode?: "search" | "recommend" | "workflow" | "discover" | "plan";
  query?: string;
  taskType?: string;
  commercialOnly?: boolean;
  filterNodeType?: string | null;
  /** When opened from render/template gate — highlight and batch-install workflow models. */
  requiredModelIds?: string[];
};

export type DiscoverModelResult = {
  external_id: string;
  name: string;
  author: string;
  description: string;
  task_types: string[];
  tags: string[];
  license: { spdx: string; commercial_ok: boolean | null; confidence: number };
  updated_at?: string;
  downloads?: number;
  likes?: number;
  source_url: string;
  suggested_compatible_nodes: string[];
  trust: "external";
  /** Weight-only estimate from published safetensors, when Hub lists them. */
  vram_gb_estimate?: number | null;
  /** Repo size on Hugging Face, in megabytes, when the Hub lists it. */
  download_mb_estimate?: number | null;
  compute_resolved?: {
    runtimes: string[];
    requires_cuda: boolean;
    presets: string[];
    label: string;
    vram_gb_estimate?: number;
    memory_note?: string | null;
  };
};

export type StudioSettings = {
  hf_token_set: boolean;
  hf_token_source: "environment" | "settings" | null;
  anthropic_api_key_set: boolean;
  anthropic_api_key_source: "environment" | "settings" | null;
  inference_mode: "real" | "stub";
  inference_effective: "real" | "stub";
  inference_effective_source: "environment" | "settings";
  inference_stub_active: boolean;
  content_credentials_mode: "off" | "sign_if_configured" | "required";
  content_credentials_effective: "off" | "sign_if_configured" | "required";
  content_credentials_effective_source: "environment" | "settings";
  project_dir: string;
  cache_dir: string;
  nodes_schema_url: string;
  c2pa_status_url: string;
};

export type C2paStatus = {
  mode: "off" | "sign_if_configured" | "required";
  effective_mode: "off" | "sign_if_configured" | "required";
  effective_source: "environment" | "settings";
  provider: string;
  configured: boolean;
  sdk_available: boolean;
  supported_formats: string[];
};

export type ActivationDiagnosticEvent =
  | "task_started"
  | "workflow_applied"
  | "compliance_confirmed"
  | "install_started"
  | "install_completed"
  | "render_started"
  | "render_completed"
  | "playback_requested"
  | "playback_started"
  | "playback_failed"
  | "cancelled"
  | "failed";

export type ActivationDiagnosticMilestone = {
  event: ActivationDiagnosticEvent;
  elapsed_ms: number;
  context: Record<string, string | number | boolean>;
};

export type ActivationDiagnosticsSummary = {
  path: string;
  stored_locally: true;
  session_count: number;
  event_count: number;
  latest_session: {
    session_id: string;
    started_at: string;
    outcome: "audible" | "failed" | "cancelled" | "playback_blocked" | "in_progress";
    elapsed_ms: number;
    time_to_first_audible_ms: number | null;
    context: Record<string, string | number | boolean>;
    milestones: ActivationDiagnosticMilestone[];
  } | null;
};

export type MissingWorkflowModel = {
  model_id: string;
  name: string;
  status: string;
  reason: string;
  dev_stub?: boolean;
  node_ids?: string[];
  compatible_nodes?: string[];
};

export type ModelInternalConnection = {
  from: string;
  to: string;
  label?: string;
};

export type ModelComputeInfo = {
  runtimes?: string[];
  requires_cuda?: boolean;
  label?: string | null;
  memory_note?: string | null;
};

export type ModelComputeResolved = {
  runtimes: string[];
  requires_cuda: boolean;
  presets: string[];
  label: string;
  vram_gb_estimate?: number;
  memory_note?: string | null;
};

export type ModelCard = {
  id: string;
  name: string;
  description: string;
  task_types: string[];
  tags: string[];
  author?: string;
  license: {
    spdx: string;
    commercial_ok: boolean;
    attribution_required: boolean;
    /** Package/repo license when different from weights (``spdx``). */
    code_spdx?: string | null;
    notes?: string | null;
  };
  vram_gb_estimate: number;
  download_size_mb_estimate?: number | null;
  compatible_nodes: string[];
  /** When set, this card is a LoRA/adapter for the listed base model ids. */
  adapter_for?: string[];
  /** Hugging Face org/name for adapter weights resolved at inference. */
  hf_repo?: string | null;
  install_status: string;
  install_progress?: number;
  install_error?: string | null;
  dev_stub?: boolean;
  /** Family worker id (R-…); distinct from compute.runtimes device tags. */
  runtime_id?: string | null;
  inference_ready?: boolean;
  install_complete?: boolean;
  inference_params?: InferenceParamSpec[];
  status?: string;
  trust?: string;
  source_url?: string;
  /** Curated / HF-card architecture notes for Inspector Subgraph (optional). */
  architecture_notes?: string | null;
  /** Published internal edges; shown as-is when present. */
  internal_connections?: ModelInternalConnection[];
  /** Optional curated compute affinity from the registry seed. */
  compute?: ModelComputeInfo;
  /** Server-resolved label + preset membership for hardware filters. */
  compute_resolved?: ModelComputeResolved;
};

export type ModelInstallState = {
  model_id: string;
  status: string;
  version?: string | null;
  error?: string | null;
  progress?: number;
  installed_at?: string | null;
  /** Finer phase: deps | downloading | verifying | ready | … */
  phase?: string | null;
  bytes_done?: number | null;
  bytes_total?: number | null;
  eta_seconds?: number | null;
  message?: string | null;
};

export type NodeSchema = {
  type: string;
  category: string;
  description?: string;
  enriched?: boolean;
  provenance_class?: string;
  /** True when the node inherits parent contribution (utility / I/O sinks). */
  provenance_passthrough?: boolean;
  /** Offline frame-indexed audio bus (metadata; not an executor gate). */
  sample_accurate?: boolean;
  /** False for AI / stochastic hops — PCM may vary by seed/hardware. */
  deterministic?: boolean;
  /** False when model chooses output length (TTS / MusicGen / etc.). Metadata only. */
  duration_locked?: boolean;
  inputs: Array<{ name: string; type: string; optional?: boolean; description?: string }>;
  outputs: Array<{ name: string; type: string; description?: string }>;
  widgets: NodeWidgetSpec[];
};

export type JobOutput = {
  cache_id?: string;
  type: string;
  name?: string;
  text?: string;
  path?: string;
  provenance_path?: string;
  stems_id?: string;
  stems?: Record<string, string>;
  midi_id?: string;
  authenticity_id?: string;
  sample_check_id?: string;
  generate_log_id?: string;
  automation_id?: string;
  ambisonics_id?: string;
  oba_id?: string;
  trajectory_id?: string;
  video_id?: string;
  image_id?: string;
  /** Source / muxed frame size when type === "VIDEO" or "IMAGE". */
  width?: number;
  height?: number;
  source_video_path?: string;
  outputs?: JobOutput[];
};

export type ComplianceSummary = {
  workflow_id: string;
  workflow_title: string;
  license_rows: Array<{
    component: string;
    component_id?: string;
    kind: string;
    /** base model vs LoRA adapter when kind=model */
    role?: string;
    license_spdx: string;
    commercial_ok: boolean;
    attribution_required?: boolean;
    /** Clearance checklist fields (Model / OSS / Commercial / Why). Templates are catalog-MD only. */
    templates?: string;
    oss?: string;
    oss_ok?: boolean;
    commercial?: string;
    why?: string;
  }>;
  warnings: string[];
  commercial_ok: boolean;
};

export type LicenseSwapSuggestion = {
  node_id: string;
  node_type: string;
  widget: string;
  current_model_id: string;
  current_license: string;
  rationale: string;
  explain?: string;
  browse_hint?: {
    node_type: string;
    commercial_only: boolean;
    query: string;
    mode?: string;
  };
  alternatives: Array<{
    model_id: string;
    name: string;
    license_spdx: string;
    attribution_required?: boolean;
    license_confidence?: number;
    vram_gb_estimate?: number;
    download_size_mb_estimate?: number | null;
    task_types: string[];
    rationale: string;
  }>;
};

export type LicenseScanSummary = ComplianceSummary & {
  flags: Array<{
    node_id: string;
    node_type: string;
    severity: string;
    code: string;
    message: string;
    explain?: string;
    model_id?: string;
  }>;
  swap_suggestions: LicenseSwapSuggestion[];
  optimization_plan?: {
    intent: "commercial";
    swaps: Array<{
      node_id: string;
      node_type: string;
      widget?: string;
      from_model_id: string;
      to_model_id: string;
      to_model_name: string;
      license_spdx: string;
      rationale: string;
    }>;
    unresolved: Array<{
      node_id: string;
      node_type: string;
      model_id?: string;
      message: string;
      explain?: string;
      next_step?: string;
    }>;
    can_optimize: boolean;
  };
  preflight?: {
    download: {
      known_mb: number;
      unknown_models: string[];
      already_installed: string[];
    };
    peak_vram_gb: number;
    render_time: {
      basis_audio_seconds: number;
      low_seconds: number;
      high_seconds: number;
      confidence: "rough";
      note: string;
    };
    models: Array<{
      model_id: string;
      installed: boolean;
      download_size_mb_estimate?: number | null;
      vram_gb_estimate: number;
    }>;
    nodes: Array<{
      node_id: string;
      node_type: string;
      seconds_per_audio_minute: { low: number; high: number };
    }>;
    machine?: {
      disk_free_mb: number;
      disk_path: string;
      models_dir?: string;
      models_used_mb?: number;
      ram_available_gb: number | null;
      vram_available_gb: number | null;
      vram_source: string;
      torch_cuda_available: boolean;
      python_executable: string;
      uv_available: boolean;
    };
    checks?: Array<{
      code: string;
      severity: "ok" | "warning" | "error";
      message: string;
    }>;
    gated_model_ids?: string[];
    hf_token_set?: boolean;
  };
  scan_ok: boolean;
  agent: string;
};

/** Standalone workflow preflight (same payload as license-scan.preflight). */
export type WorkflowPreflight = NonNullable<LicenseScanSummary["preflight"]>;

export type BatchRenderResult = {
  input_dir: string;
  file_glob: string;
  load_node_id: string;
  total: number;
  completed: number;
  failed: number;
  runs: Array<{
    input_path: string;
    status: string;
    job_id: string;
    error?: string | null;
  }>;
};

export type ProvenanceLineageNode = {
  cache_id: string;
  content_hash?: string;
  node?: { node_id?: string; node_type?: string };
  contribution?: { class?: string; disclosure_label?: string };
  models?: Array<{
    registry_id?: string;
    role?: string;
    lora_scale?: number;
    runtime_id?: string;
  }>;
  record_hash?: string;
};

export type ProvenanceLineage = {
  root_cache_id: string;
  nodes: ProvenanceLineageNode[];
  edges: Array<{ from_cache_id: string; to_cache_id: string }>;
};

export type ProvenanceEntry = {
  node_id: string;
  cache_id: string;
  chain: Array<{
    cache_id?: string;
    contribution?: { class?: string; disclosure_label?: string };
    node?: { node_id?: string; node_type?: string };
    models?: Array<{
      registry_id?: string;
      role?: string;
      lora_scale?: number;
      runtime_id?: string;
    }>;
  }>;
  /** Full branching DAG when available (from cache provenance records). */
  lineage?: ProvenanceLineage;
  disclosure: string;
};

export type ProvenanceSummary = {
  entries: ProvenanceEntry[];
  focus_node_id: string | null;
  focus_disclosure: string;
  contains_ai: boolean;
};

export type ModelRecommendation = {
  model: ModelCard;
  rationale: string;
  score: number;
};

export type AgentPlanAction = {
  type:
    | "install_model"
    | "install_runtime"
    | "drop_node"
    | "apply_template"
    | "propose_workflow"
    | "open_compliance"
    | "suggest_public_model";
  id: string;
  title: string;
  /** High-level outcome blurb (LLM plans). */
  summary?: string;
  rationale: string;
  model_id?: string;
  node_type?: string;
  template_id?: string;
  description?: string;
  model?: ModelCard;
  workflow?: Workflow;
  /** Public model / family name from Claude (Model Plan). */
  public_name?: string;
  task_type?: string;
  /** Node types in the draft that are not registered in this build. */
  unknown_node_types?: string[];
  /** Public/Claude model strings remapped to local registry ids. */
  model_remaps?: Array<{
    node_id: string;
    node_type: string;
    from: string;
    to: string;
    reason: string;
  }>;
  priority?: number;
  scan_ok?: boolean;
};

export type AgentPlan = {
  prompt: string;
  inferred_task?: string | null;
  tools_used: string[];
  actions: AgentPlanAction[];
  notes: string;
  agent: string;
  mode: string;
  planner?: "deterministic" | "llm";
  deterministic?: boolean;
  experimental?: boolean;
  recommend_count?: number;
  public_pick_count?: number;
  public_picks?: Array<{
    public_name: string;
    task?: string | null;
    node_type?: string | null;
    role?: string;
    rationale?: string;
    local_model_id?: string | null;
    remap_reason?: string | null;
  }>;
  unresolved_public_models?: string[];
  workflow_count?: number;
  license_preview?: {
    scan_ok?: boolean;
    flag_count?: number;
    template_id?: string | null;
  } | null;
};

export type InstallRecovery = {
  model_id: string;
  error: string | null;
  summary: string;
  explain?: string;
  similar_models: Array<ModelCard & { similar_rationale?: string }>;
  suggested_fixes: string[];
  /** HITL vocabulary: install_runtime (sidecar) vs install_model (studio env). */
  action?: "install_runtime" | "install_model" | string;
};

export type JobState = {
  status: "running" | "completed" | "failed" | "cancelled";
  progress?: number;
  current_node?: string;
  message?: string;
  outputs?: Record<string, JobOutput>;
  error?: string | null;
  manifest_path?: string;
  /** Per-node wall time from the executor (ms). */
  node_timings_ms?: Record<string, number>;
  /** Job wall time from the executor (ms). */
  total_ms?: number;
};

export type NodeRenderStatus = "idle" | "running" | "cached" | "stale";

export type WorkflowValidationIssue = {
  code: string;
  message: string;
  node_id?: string | null;
  link_id?: string | null;
};

export type WorkflowValidationResult = {
  valid: boolean;
  errors: WorkflowValidationIssue[];
  warnings: WorkflowValidationIssue[];
};
