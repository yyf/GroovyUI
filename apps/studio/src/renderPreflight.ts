import type { Workflow, WorkflowPreflight } from "./types";

const HEAVY_VRAM_GB = 4;
const HEAVY_DOWNLOAD_MB = 500;

export type PreflightDecision =
  | { action: "proceed" }
  | { action: "block"; preflight: WorkflowPreflight; errors: WorkflowPreflightCheck[] }
  | { action: "warn"; preflight: WorkflowPreflight; warnings: WorkflowPreflightCheck[] };

export type WorkflowPreflightCheck = {
  code: string;
  severity: "ok" | "warning" | "error";
  message: string;
};

export function workflowPreflightFingerprint(workflow: Workflow, preflight: WorkflowPreflight): string {
  const modelIds = (preflight.models ?? [])
    .map((row) => `${row.model_id}:${row.installed ? "1" : "0"}`)
    .sort()
    .join("|");
  return `${workflow.id}::${modelIds}::${preflight.peak_vram_gb}::${preflight.download.known_mb}`;
}

export function decideRenderPreflight(
  preflight: WorkflowPreflight,
  options?: { warnedFingerprint?: string | null; fingerprint?: string },
): PreflightDecision {
  const checks = preflight.checks ?? [];
  const errors = checks.filter((check) => check.severity === "error");
  if (errors.length > 0) {
    return { action: "block", preflight, errors };
  }

  const warnings = checks.filter((check) => check.severity === "warning");
  const heavy =
    preflight.peak_vram_gb >= HEAVY_VRAM_GB ||
    preflight.download.known_mb >= HEAVY_DOWNLOAD_MB ||
    warnings.some((check) => check.code === "VRAM_TIGHT" || check.code === "RAM_TIGHT" || check.code === "VRAM_UNKNOWN");

  if (!heavy || warnings.length === 0) {
    return { action: "proceed" };
  }

  if (options?.fingerprint && options.warnedFingerprint === options.fingerprint) {
    return { action: "proceed" };
  }

  return { action: "warn", preflight, warnings };
}

export function preflightContinueSessionKey(fingerprint: string): string {
  return `groovy_preflight_continue:${fingerprint}`;
}
