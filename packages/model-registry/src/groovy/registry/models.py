from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class LicenseInfo(BaseModel):
    """Model licensing.

    ``spdx`` is the governing weights (or single) license — it drives ``commercial_ok``.
    When the installable package/repo differs, set ``code_spdx`` and optional ``notes``.
    """

    spdx: str
    commercial_ok: bool = False
    attribution_required: bool = False
    confidence: float = 1.0
    # Package / GitHub license when different from pretrained weights (``spdx``).
    code_spdx: str | None = None
    notes: str | None = None


class InstallSpec(BaseModel):
    weights: list[dict] = Field(default_factory=list)
    python_deps: list[dict] = Field(default_factory=list)
    verify_imports: list[str] = Field(default_factory=list)
    install_script: str | None = None
    dev_stub: bool = False
    # Family worker id (R-…); distinct from compute.runtimes device tags.
    runtime_id: str | None = None

    @field_validator("runtime_id")
    @classmethod
    def _allowlisted_runtime_id(cls, value: str | None) -> str | None:
        if value:
            from groovy.registry.runtimes import assert_allowlisted

            return assert_allowlisted(value)
        return value


class InferenceParam(BaseModel):
    name: str
    type: str = "FLOAT"
    default: str | int | float | bool | None = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    description: str = ""


class ComputeInfo(BaseModel):
    """Hardware affinity for Model Browser presets (Apple Silicon / CUDA / CPU).

    ``runtimes`` uses short codes: ``cuda``, ``mlx``, ``mps``, ``cpu``.
    Leave empty to let ``resolve_compute`` infer from tags / description / id.
    """

    runtimes: list[str] = Field(default_factory=list)
    requires_cuda: bool = False
    # Short card override, e.g. "Apple Silicon (MLX) · ~4 GB".
    label: str | None = None
    # Optional memory phrase when VRAM estimate is misleading (unified memory / MLX).
    memory_note: str | None = None


class ModelManifest(BaseModel):
    id: str
    status: str = "published"
    trust: str = "verified"
    name: str
    description: str
    task_types: list[str]
    tags: list[str] = Field(default_factory=list)
    author: str = ""
    license: LicenseInfo
    vram_gb_estimate: float = 0
    # Curated, approximate transfer size for model-specific assets/dependencies.
    # None means the catalog cannot estimate without network access.
    download_size_mb_estimate: float | None = None
    compatible_nodes: list[str] = Field(default_factory=list)
    # When set, this card is a LoRA/adapter for the listed base model ids (e.g. ace-step-1.5-sft).
    adapter_for: list[str] = Field(default_factory=list)
    # Hub repo for adapters / weight packs resolved at inference (e.g. ACE-Step/...-LoRA).
    hf_repo: str | None = None
    install: InstallSpec = Field(default_factory=InstallSpec)
    similar_models: list[str] = Field(default_factory=list)
    inference_params: list[InferenceParam] = Field(default_factory=list)
    # Optional model-internals for Inspector Subgraph tab (curated or copied from HF cards).
    architecture_notes: str | None = None
    # Free-form edges shown as-is, typically {"from": "...", "to": "...", "label": "..."}.
    internal_connections: list[dict[str, str]] = Field(default_factory=list)
    compute: ComputeInfo = Field(default_factory=ComputeInfo)


class InstallState(BaseModel):
    model_id: str
    status: str = "not_installed"
    version: str | None = None
    error: str | None = None
    progress: float = 0.0
    installed_at: str | None = None
    # Honest cold-install UX: phase / bytes / ETA (optional; older clients ignore).
    phase: str | None = None
    bytes_done: int | None = None
    bytes_total: int | None = None
    eta_seconds: float | None = None
    message: str | None = None
