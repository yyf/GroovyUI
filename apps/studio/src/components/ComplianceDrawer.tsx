import { useEffect, useMemo, useState } from "react";
import {
  downloadComplianceReport,
  fetchAuthenticity,
  fetchLicenseScan,
  fetchProvenance,
  findMissingWorkflowModels,
} from "../api";
import type { FastPathRunResult } from "../fastPath";
import { computeContributionMix } from "../contributionMix";
import type {
  JobOutput,
  LicenseScanSummary,
  NodeSchema,
  ProvenanceSummary,
  Workflow,
} from "../types";
import { clearanceFromLicenseRow } from "../clearanceChecklist";
import { authenticityReportId } from "../workflow";
import ProvenanceVisualizer from "./ProvenanceVisualizer";

type Tab = "license" | "provenance" | "authenticity" | "disclosure";

const TAB_DESCRIPTIONS: Record<Tab, string> = {
  license:
    "Which model licenses are on this graph, and whether they fit commercial or evaluation use. Not legal advice.",
  provenance:
    "Render lineage for the selected output — nodes, models, and transforms that produced the cached audio.",
  authenticity:
    "Signals that content may be synthetic or unverified (sidecar checks, deepfake scores). Indicators only.",
  disclosure:
    "Contribution Mix from node types on this patch, plus copy-ready wording for credits and AI disclosure.",
};

export type ComplianceIntent = "commercial" | "evaluation";

export function fastPathBlockReason(
  license: LicenseScanSummary | null,
  intent: ComplianceIntent,
): string | null {
  if (!license) return "Compliance scan is still loading.";
  if (license.flags.some((flag) => flag.code === "UNKNOWN_MODEL")) {
    return "Resolve unknown model references before continuing.";
  }
  if (intent === "commercial" && !license.scan_ok) {
    return "Choose a commercial-safe alternative for each flagged model, or switch to evaluation use.";
  }
  const diskShort = license.preflight?.checks?.find(
    (check) => check.code === "DISK_SHORT" && check.severity === "error",
  );
  if (diskShort) {
    return diskShort.message;
  }
  return null;
}

type Props = {
  open: boolean;
  workflow: Workflow;
  nodeSchemas?: Record<string, NodeSchema>;
  outputs?: Record<string, JobOutput>;
  targetNodeId?: string | null;
  onClose: () => void;
  onBrowseModels?: (opts: {
    nodeType?: string;
    commercialOnly?: boolean;
    query?: string;
    mode?: "search" | "recommend"; // recommend → Search (merged)
  }) => void;
  onApplyModelSwap?: (nodeId: string, modelId: string, widget?: string) => void;
  onApplyModelSwaps?: (swaps: Array<{ nodeId: string; modelId: string; widget?: string }>) => void;
  fastPath?: boolean;
  /** Studio dev mode — reveals Authenticity tab. */
  studioDevMode?: boolean;
  onInstallRenderAudition?: () => Promise<FastPathRunResult>;
  onCancelInstall?: () => void;
};

export default function ComplianceDrawer({
  open,
  workflow,
  nodeSchemas = {},
  outputs,
  targetNodeId,
  onClose,
  onBrowseModels,
  onApplyModelSwap,
  onApplyModelSwaps,
  fastPath = false,
  studioDevMode = false,
  onInstallRenderAudition,
  onCancelInstall,
}: Props) {
  const [tab, setTab] = useState<Tab>("license");
  const [license, setLicense] = useState<LicenseScanSummary | null>(null);
  const [provenance, setProvenance] = useState<ProvenanceSummary | null>(null);
  const [authenticity, setAuthenticity] = useState<Record<string, unknown> | null>(null);
  const [reportBusy, setReportBusy] = useState(false);
  const [reportError, setReportError] = useState<string | null>(null);
  const [intent, setIntent] = useState<ComplianceIntent>("commercial");
  const [missingModelCount, setMissingModelCount] = useState(0);
  const [fastPathBusy, setFastPathBusy] = useState(false);
  const [fastPathStopping, setFastPathStopping] = useState(false);
  const [fastPathResult, setFastPathResult] = useState<string | null>(null);
  const [fastPathError, setFastPathError] = useState<string | null>(null);

  const authenticityId = useMemo(() => {
    if (!outputs) return null;
    return authenticityReportId(workflow, outputs, targetNodeId);
  }, [outputs, targetNodeId, workflow]);

  const contributionMix = useMemo(
    () => computeContributionMix(workflow, nodeSchemas),
    [workflow, nodeSchemas],
  );

  useEffect(() => {
    if (!open) return;
    fetchLicenseScan(workflow)
      .then(setLicense)
      .catch(() => setLicense(null));
  }, [open, workflow]);

  useEffect(() => {
    if (!open || !fastPath) {
      setMissingModelCount(0);
      return;
    }
    setTab("license");
    setFastPathError(null);
    setFastPathResult(null);
    findMissingWorkflowModels(workflow)
      .then((models) => setMissingModelCount(models.length))
      .catch(() => setMissingModelCount(0));
  }, [fastPath, open, workflow]);

  useEffect(() => {
    if (!open || !outputs || Object.keys(outputs).length === 0) {
      setProvenance(null);
      return;
    }
    fetchProvenance(workflow, outputs, targetNodeId)
      .then(setProvenance)
      .catch(() => setProvenance(null));
  }, [open, workflow, outputs, targetNodeId]);

  useEffect(() => {
    if (!open || !studioDevMode || !authenticityId) {
      setAuthenticity(null);
      return;
    }
    const ac = new AbortController();
    setAuthenticity(null);
    fetchAuthenticity(authenticityId, ac.signal)
      .then((record) => {
        if (!ac.signal.aborted) setAuthenticity(record);
      })
      .catch((err: unknown) => {
        if (ac.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
        setAuthenticity(null);
      });
    return () => ac.abort();
  }, [open, studioDevMode, authenticityId]);

  useEffect(() => {
    if (!studioDevMode && tab === "authenticity") setTab("license");
  }, [studioDevMode, tab]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const copyDisclosure = () => {
    const text = provenance?.focus_disclosure ?? "Render the workflow to generate disclosure text.";
    void navigator.clipboard.writeText(text);
  };

  const copyAuthenticity = () => {
    if (authenticity) void navigator.clipboard.writeText(JSON.stringify(authenticity, null, 2));
  };

  const downloadReport = async () => {
    setReportBusy(true);
    setReportError(null);
    try {
      const blob = await downloadComplianceReport(workflow, {
        outputs,
        targetNodeId: targetNodeId,
        includeAuthenticity: studioDevMode,
      });
      const slug = (workflow.metadata?.title || workflow.id)
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-|-$/g, "")
        .slice(0, 60);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `groovy-compliance-${slug || "workflow"}.pdf`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setReportError(err instanceof Error ? err.message : "Failed to export PDF");
    } finally {
      setReportBusy(false);
    }
  };

  const overall = authenticity?.overall as { label?: string; confidence?: number; summary?: string } | undefined;
  const provCheck = authenticity?.provenance_check as Record<string, unknown> | undefined;
  const mlDet = authenticity?.ml_detection as Record<string, unknown> | undefined;
  const blockReason = fastPathBlockReason(license, intent);
  const intentBlocked = blockReason != null;
  const optimizationPlan = license?.optimization_plan;
  const preflight = license?.preflight;
  const runFastPath = async () => {
    if (!onInstallRenderAudition || intentBlocked) return;
    setFastPathBusy(true);
    setFastPathStopping(false);
    setFastPathResult(null);
    setFastPathError(null);
    try {
      const result = await onInstallRenderAudition();
      if (result === "cancelled") {
        setFastPathResult("Stopped safely after the current model. Render did not start.");
      }
    } catch (err) {
      setFastPathError(err instanceof Error ? err.message : "Install or render failed");
    } finally {
      setFastPathBusy(false);
    }
  };

  return (
    <div className="compliance-backdrop" onClick={onClose}>
      <aside className="compliance-drawer" onClick={(e) => e.stopPropagation()}>
        <header>
          <h2>Compliance</h2>
          {contributionMix.label ? (
            <span className="pill pill--contribution-mix" title="Contribution Mix from node types on this patch">
              {contributionMix.label}
            </span>
          ) : null}
          {provenance?.contains_ai ? <span className="pill pill--warning">AI</span> : null}
          {overall?.label ? <span className={`pill pill--${overall.label}`}>{overall.label}</span> : null}
          <button
            type="button"
            className="compliance-export"
            onClick={() => void downloadReport()}
            disabled={reportBusy || !license}
          >
            {reportBusy ? "Exporting…" : "Download PDF"}
          </button>
          <button type="button" onClick={onClose}>
            ✕
          </button>
        </header>
        {reportError ? <p className="compliance-hint compliance-hint--error">{reportError}</p> : null}
        <nav>
          <button type="button" className={tab === "license" ? "active" : ""} onClick={() => setTab("license")}>
            License
          </button>
          <button type="button" className={tab === "provenance" ? "active" : ""} onClick={() => setTab("provenance")}>
            Provenance
          </button>
          {studioDevMode ? (
            <button
              type="button"
              className={tab === "authenticity" ? "active" : ""}
              onClick={() => setTab("authenticity")}
            >
              Authenticity
            </button>
          ) : null}
          <button type="button" className={tab === "disclosure" ? "active" : ""} onClick={() => setTab("disclosure")}>
            Disclosure
          </button>
        </nav>
        <p className="compliance-tab-blurb">{TAB_DESCRIPTIONS[tab]}</p>
        {contributionMix.label ? (
          <div className="contribution-mix contribution-mix--strip" aria-label="Contribution Mix">
            <span className="contribution-mix__strip-label">Contribution Mix</span>
            <strong className="contribution-mix__strip-value">{contributionMix.label}</strong>
            <div
              className="contribution-mix__bar contribution-mix__bar--strip"
              role="img"
              aria-label={contributionMix.label}
            >
              <span
                className="contribution-mix__segment contribution-mix__segment--human"
                style={{ width: `${contributionMix.humanPercent}%` }}
              />
              <span
                className="contribution-mix__segment contribution-mix__segment--ai"
                style={{ width: `${contributionMix.aiPercent}%` }}
              />
            </div>
          </div>
        ) : null}
        {tab === "license" && license ? (
          <div className="compliance-body">
            <section
              className="compliance-section compliance-section--summary"
              aria-label="License clearance summary"
            >
              <header className="compliance-section__header">
                <div>
                  <h3 className="compliance-section__title">License clearance</h3>
                  <p className="compliance-section__text">
                    Models on this graph — OSS, commercial, and what to do. Scroll for strategy,
                    swaps, and install.
                  </p>
                </div>
                <span className={`pill ${license.commercial_ok ? "pill--ready" : "pill--warning"}`}>
                  {license.commercial_ok ? "Commercial OK" : "Commercial caution"}
                </span>
              </header>
              <table className="compliance-clearance-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>OSS</th>
                    <th>Commercial</th>
                    <th>Why / what to do</th>
                  </tr>
                </thead>
                <tbody>
                  {license.license_rows
                    .filter((row) => row.kind === "model" || row.kind === "asset")
                    .map((row, i) => {
                      const clearance = clearanceFromLicenseRow(row);
                      const modelLabel =
                        row.kind === "model"
                          ? `${row.component}${row.role === "adapter" ? " · LoRA" : ""}`
                          : row.component;
                      return (
                        <tr key={`${row.component}-${i}`}>
                          <td>
                            <div>{modelLabel}</div>
                            {row.kind === "model" && row.license_spdx ? (
                              <div className="compliance-clearance-table__spdx">{row.license_spdx}</div>
                            ) : null}
                          </td>
                          <td>
                            <span
                              className={`pill ${
                                clearance.oss === "okay" ? "pill--ready" : "pill--warning"
                              }`}
                            >
                              {clearance.oss}
                            </span>
                          </td>
                          <td>
                            <span
                              className={`pill ${
                                clearance.commercial === "okay" ? "pill--ready" : "pill--warning"
                              }`}
                            >
                              {clearance.commercial}
                            </span>
                          </td>
                          <td className="compliance-clearance-table__why">{clearance.why}</td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </section>
            {fastPath ? (
              <section className="compliance-preflight" aria-label="Pre-install compliance review">
                <div className="compliance-preflight__heading">
                  <div>
                    <span className="compliance-preflight__eyebrow">Pre-install review</span>
                    <h3 className="compliance-section__title">Choose a licensing strategy</h3>
                  </div>
                  <span className="pill">Registry metadata only</span>
                </div>
                <p className="compliance-section__text">
                  No model weights have been downloaded and no inference has run.
                  Review the full chain, swap models if needed, then commit once.
                </p>
                <div className="compliance-intent" role="radiogroup" aria-label="Licensing intent">
                  <label>
                    <input
                      type="radio"
                      name="compliance-intent"
                      checked={intent === "commercial"}
                      onChange={() => setIntent("commercial")}
                    />
                    <span>
                      <strong>Commercial-safe</strong>
                      <small>Require every model to allow commercial use.</small>
                    </span>
                  </label>
                  <label>
                    <input
                      type="radio"
                      name="compliance-intent"
                      checked={intent === "evaluation"}
                      onChange={() => setIntent("evaluation")}
                    />
                    <span>
                      <strong>Evaluation / non-commercial</strong>
                      <small>Allow restricted models; warnings remain in the review.</small>
                    </span>
                  </label>
                </div>
                {intent === "commercial" && optimizationPlan?.swaps.length ? (
                  <section className="compliance-optimizer">
                    <div className="compliance-optimizer__heading">
                      <div>
                        <span className="compliance-preflight__eyebrow">License optimizer</span>
                        <h4 className="compliance-section__title compliance-section__title--sub">
                          Most permissive compatible chain
                        </h4>
                      </div>
                      <span className="pill pill--ready">
                        {optimizationPlan.swaps.length} replacement
                        {optimizationPlan.swaps.length === 1 ? "" : "s"}
                      </span>
                    </div>
                    <ul className="compliance-optimizer__plan">
                      {optimizationPlan.swaps.map((swap) => (
                        <li key={swap.node_id}>
                          <strong>{swap.node_type}</strong>
                          <code>{swap.from_model_id}</code>
                          <span>→</span>
                          <code>{swap.to_model_id}</code>
                          <span className="pill pill--ready">{swap.license_spdx}</span>
                        </li>
                      ))}
                    </ul>
                    {optimizationPlan.unresolved.length > 0 ? (
                      <p className="compliance-hint compliance-hint--error">
                        The full chain cannot be optimized automatically:{" "}
                        {optimizationPlan.unresolved.map((item) => item.node_id).join(", ")} has no cleared compatible alternative.
                      </p>
                    ) : null}
                    <button
                      type="button"
                      className="compliance-optimizer__apply"
                      disabled={
                        fastPathBusy ||
                        !optimizationPlan.can_optimize ||
                        !onApplyModelSwaps
                      }
                      onClick={() =>
                        onApplyModelSwaps?.(
                          optimizationPlan.swaps.map((swap) => ({
                            nodeId: swap.node_id,
                            modelId: swap.to_model_id,
                            widget: swap.widget ?? "model",
                          })),
                        )
                      }
                    >
                      Confirm &amp; apply optimized chain
                    </button>
                  </section>
                ) : null}
                {preflight ? (
                  <section className="compliance-estimates" aria-label="Preflight estimates">
                    <div className="compliance-optimizer__heading">
                      <div>
                        <span className="compliance-preflight__eyebrow">Before you commit</span>
                        <h4 className="compliance-section__title compliance-section__title--sub">
                          Preflight estimates
                        </h4>
                      </div>
                      <span className="pill">Rough · offline</span>
                    </div>
                    <div className="compliance-estimates__grid">
                      <div>
                        <span>Missing download</span>
                        <strong>
                          {preflight.download.known_mb >= 1000
                            ? `~${(preflight.download.known_mb / 1000).toFixed(1)} GB`
                            : `~${Math.round(preflight.download.known_mb)} MB`}
                        </strong>
                        {preflight.download.unknown_models.length > 0 ? (
                          <small>
                            + {preflight.download.unknown_models.length} unestimated model
                            {preflight.download.unknown_models.length === 1 ? "" : "s"}
                          </small>
                        ) : null}
                      </div>
                      <div>
                        <span>Peak VRAM</span>
                        <strong>
                          {preflight.peak_vram_gb > 0
                            ? `~${preflight.peak_vram_gb} GB`
                            : "CPU / negligible"}
                        </strong>
                        <small>Peak, not sum (sequential executor)</small>
                      </div>
                      <div>
                        <span>Render · 1 min audio</span>
                        <strong>
                          ~{preflight.render_time.low_seconds}–{preflight.render_time.high_seconds}s
                        </strong>
                        <small>Hardware-agnostic range</small>
                      </div>
                    </div>
                    <p className="compliance-hint">{preflight.render_time.note}</p>
                    {preflight.checks && preflight.checks.length > 0 ? (
                      <ul className="compliance-machine-checks" aria-label="Machine checks">
                        {preflight.checks.map((check) => (
                          <li
                            key={check.code}
                            className={`compliance-machine-checks__item compliance-machine-checks__item--${check.severity}`}
                          >
                            <span className="pill">
                              {check.severity === "ok"
                                ? "OK"
                                : check.severity === "warning"
                                  ? "Warn"
                                  : "Block"}
                            </span>
                            <span>{check.message}</span>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </section>
                ) : null}
                <div className="compliance-chain">
                  <h4 className="compliance-section__title compliance-section__title--sub">
                    Chain preflight
                  </h4>
                  {workflow.nodes.map((node) => {
                    const modelId =
                      typeof node.widgets.model === "string" ? node.widgets.model.trim() || null : null;
                    const loraId =
                      typeof node.widgets.lora === "string" ? node.widgets.lora.trim() || null : null;
                    const modelRow = modelId
                      ? license.license_rows.find(
                          (row) => row.kind === "model" && row.component_id === modelId,
                        )
                      : null;
                    const loraRow = loraId
                      ? license.license_rows.find(
                          (row) => row.kind === "model" && row.component_id === loraId,
                        )
                      : null;
                    const nodeRow = license.license_rows.find(
                      (row) => row.kind === "node" && row.component_id === node.id,
                    );
                    const flagged =
                      (modelId != null && modelRow?.commercial_ok === false) ||
                      (loraId != null && loraRow?.commercial_ok === false);
                    const swaps = license.swap_suggestions.filter((entry) => entry.node_id === node.id);
                    return (
                      <div
                        key={node.id}
                        className={`compliance-chain__node${flagged ? " compliance-chain__node--flagged" : ""}`}
                      >
                        <div>
                          <strong>{node.type}</strong>
                          <span className="node-helper__mono"> {node.id}</span>
                        </div>
                        <div className="compliance-chain__badges">
                          <span
                            className={`pill ${modelRow?.commercial_ok === false ? "pill--warning" : "pill--ready"}`}
                          >
                            {modelRow?.license_spdx ?? nodeRow?.license_spdx ?? "Unknown license"}
                          </span>
                          {loraRow ? (
                            <span
                              className={`pill ${loraRow.commercial_ok === false ? "pill--warning" : "pill--ready"}`}
                              title="LoRA adapter license"
                            >
                              LoRA · {loraRow.license_spdx}
                            </span>
                          ) : null}
                        </div>
                        <small>
                          {modelId ? `Model: ${modelId}` : "Built-in node; no model install required"}
                          {loraId ? ` · LoRA: ${loraId}` : null}
                        </small>
                        {flagged
                          ? swaps.map((swap) => {
                              const alternatives = swap.alternatives ?? [];
                              return (
                                <div key={`${swap.node_id}-${swap.widget}`} className="compliance-chain__swap">
                                  <span className="compliance-chain__swap-label">
                                    {swap.widget === "lora"
                                      ? "LoRA adapter not cleared for commercial use — clear or replace:"
                                      : "Not cleared for commercial use — choose a cleared alternative:"}
                                  </span>
                                  {alternatives.length > 0 ? (
                                    <div className="compliance-chain__alts">
                                      {alternatives.map((alt) => (
                                        <button
                                          key={`${swap.widget}-${alt.model_id || "clear"}`}
                                          type="button"
                                          className="compliance-chain__alt"
                                          title={
                                            swap.widget === "lora" && !alt.model_id
                                              ? "Clear LoRA adapter"
                                              : `Replace ${swap.current_model_id} with ${alt.model_id} (${alt.license_spdx})`
                                          }
                                          disabled={fastPathBusy || !onApplyModelSwap}
                                          onClick={() =>
                                            onApplyModelSwap?.(node.id, alt.model_id, swap.widget)
                                          }
                                        >
                                          <span className="compliance-chain__alt-name">{alt.name}</span>
                                          <span className="compliance-chain__alt-license">
                                            {alt.license_spdx}
                                          </span>
                                        </button>
                                      ))}
                                    </div>
                                  ) : (
                                    <span className="compliance-chain__no-alt">
                                      No cleared offline model for this node yet.
                                      {swap.explain ? ` ${swap.explain}` : ""}
                                    </span>
                                  )}
                                  {onBrowseModels && swap.widget !== "lora" ? (
                                    <button
                                      type="button"
                                      className="compliance-chain__online"
                                      disabled={fastPathBusy}
                                      onClick={() =>
                                        onBrowseModels({
                                          nodeType: swap.browse_hint?.node_type ?? node.type,
                                          commercialOnly: swap.browse_hint?.commercial_only ?? true,
                                          query:
                                            swap.browse_hint?.query ??
                                            swap.alternatives?.[0]?.task_types?.[0] ??
                                            node.type,
                                          mode: "search",
                                        })
                                      }
                                    >
                                      Find online (cleared license) →
                                    </button>
                                  ) : null}
                                </div>
                              );
                            })
                          : null}
                      </div>
                    );
                  })}
                </div>
              </section>
            ) : null}
            {license.warnings.length > 0 ? (
              <ul className="compliance-warnings">
                {license.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            ) : null}
            {license.flags.length > 0 ? (
              <ul className="compliance-warnings">
                {license.flags.map((flag) => (
                  <li key={`${flag.node_id}-${flag.code}`}>
                    <strong>{flag.node_id}</strong> — {flag.message}
                    {flag.explain ? <p className="compliance-hint">{flag.explain}</p> : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {!fastPath && license.swap_suggestions.length > 0 ? (
              <section className="compliance-swaps compliance-section">
                <h3 className="compliance-section__title">Commercial-safe alternatives</h3>
                {license.swap_suggestions.map((swap) => (
                  <div key={`${swap.node_id}-${swap.widget}`} className="compliance-swap">
                    <p>
                      <strong>{swap.node_type}</strong> ({swap.node_id}){" "}
                      {swap.widget === "lora" ? "LoRA" : "model"}{" "}
                      <code>{swap.current_model_id}</code> ({swap.current_license})
                    </p>
                    {swap.explain ? <p className="compliance-hint">{swap.explain}</p> : null}
                    {swap.alternatives.length > 0 ? (
                      <ul className="node-helper__list">
                        {swap.alternatives.map((alt) => (
                          <li key={`${swap.widget}-${alt.model_id || "clear"}`}>
                            {alt.name} — {alt.rationale || alt.license_spdx}
                            {alt.model_id ? (
                              <span className="node-helper__hint"> ({alt.model_id})</span>
                            ) : null}
                            {onApplyModelSwap ? (
                              <button
                                type="button"
                                className="compliance-swap__apply"
                                onClick={() =>
                                  onApplyModelSwap(swap.node_id, alt.model_id, swap.widget)
                                }
                              >
                                {swap.widget === "lora" && !alt.model_id ? "Clear LoRA" : "Use"}
                              </button>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="compliance-hint">No socket-safe commercial peer in the catalog yet.</p>
                    )}
                    {onBrowseModels && swap.widget !== "lora" ? (
                      <button
                        type="button"
                        className="compliance-swap__browse"
                        onClick={() =>
                          onBrowseModels({
                            nodeType: swap.browse_hint?.node_type ?? swap.node_type,
                            commercialOnly: swap.browse_hint?.commercial_only ?? true,
                            query: swap.browse_hint?.query ?? swap.alternatives[0]?.task_types?.[0] ?? swap.node_type,
                            mode: "search",
                          })
                        }
                      >
                        {swap.alternatives.length > 0
                          ? "Browse in Model Browser"
                          : "Search (Commercial only)"}
                      </button>
                    ) : null}
                  </div>
                ))}
              </section>
            ) : null}
            {fastPath ? (
              <section className="compliance-preflight__commit">
                <h3 className="compliance-section__title">Commit</h3>
                {intentBlocked ? (
                  <p className="compliance-section__text compliance-hint--error">
                    {blockReason}
                  </p>
                ) : (
                  <p className="compliance-section__text">
                    {missingModelCount > 0
                      ? `${missingModelCount} model${missingModelCount === 1 ? "" : "s"} will be installed, then the PreviewAudio branch will render. Click Play to audition.`
                      : "Models are ready. The workflow will render only its PreviewAudio branch — click Play to audition."}
                  </p>
                )}
                {fastPathError ? (
                  <p className="compliance-section__text compliance-hint--error">{fastPathError}</p>
                ) : null}
                {fastPathResult ? (
                  <p className="compliance-section__text">{fastPathResult}</p>
                ) : null}
                {fastPathBusy ? (
                  <button
                    type="button"
                    className="compliance-preflight__cancel"
                    disabled={fastPathStopping || !onCancelInstall}
                    onClick={() => {
                      setFastPathStopping(true);
                      onCancelInstall?.();
                    }}
                  >
                    {fastPathStopping
                      ? "Interrupting active download…"
                      : "Stop install (interrupt download)"}
                  </button>
                ) : (
                  <button
                    type="button"
                    className="compliance-preflight__run"
                    disabled={intentBlocked || !onInstallRenderAudition}
                    onClick={() => void runFastPath()}
                  >
                    {missingModelCount > 0
                      ? "Install chain & render PreviewAudio"
                      : "Render PreviewAudio"}
                  </button>
                )}
              </section>
            ) : null}
          </div>
        ) : null}
        {tab === "provenance" ? (
          <div className="compliance-body">
            {!provenance || provenance.entries.length === 0 ? (
              <p className="compliance-hint">
                Render the workflow to populate provenance.json lineage per cache entry.
              </p>
            ) : (
              provenance.entries.map((entry) => (
                <section key={entry.node_id} className="provenance-entry">
                  <h3>
                    {entry.node_id}{" "}
                    <span className="node-helper__mono">{entry.cache_id.slice(0, 8)}…</span>
                  </h3>
                  <ProvenanceVisualizer entry={entry} />
                  <details className="provenance-entry__chain">
                    <summary>Chain detail</summary>
                    <ol className="provenance-chain">
                      {entry.chain.map((step, idx) => (
                        <li key={`${step.node?.node_id ?? idx}-${idx}`}>
                          <strong>{step.node?.node_type ?? "unknown"}</strong>
                          <span className={`pill pill--${step.contribution?.class ?? "unknown"}`}>
                            {step.contribution?.class ?? "unknown"}
                          </span>
                          {(step.models ?? []).length > 0 ? (
                            <ul className="node-helper__list provenance-models">
                              {(step.models ?? []).map((model, modelIdx) => {
                                const id = model.registry_id ?? "unknown";
                                const isLora = model.role === "adapter";
                                const scale =
                                  typeof model.lora_scale === "number"
                                    ? ` ×${model.lora_scale}`
                                    : "";
                                return (
                                  <li key={`${id}-${modelIdx}`}>
                                    {isLora ? `LoRA: ${id}${scale}` : `Model: ${id}`}
                                  </li>
                                );
                              })}
                            </ul>
                          ) : null}
                        </li>
                      ))}
                    </ol>
                  </details>
                </section>
              ))
            )}
          </div>
        ) : null}
        {tab === "authenticity" && studioDevMode ? (
          <div className="compliance-body">
            {!authenticity ? (
              <p className="compliance-hint">
                {authenticityId
                  ? "Updating authenticity report…"
                  : "Render an authenticity workflow to populate this report."}
              </p>
            ) : (
              <>
                <p className="disclosure-text">{overall?.summary}</p>
                <p>
                  <strong>Label:</strong> {overall?.label} ({Math.round((overall?.confidence ?? 0) * 100)}%)
                </p>
                {provCheck ? (
                  <section>
                    <h3>Provenance check</h3>
                    <ul className="node-helper__list">
                      <li>Status: {String(provCheck.status)}</li>
                      <li>Sidecar: {provCheck.sidecar_found ? "found" : "missing"}</li>
                      <li>Contribution: {String(provCheck.contribution_class)}</li>
                    </ul>
                  </section>
                ) : null}
                {mlDet ? (
                  <section>
                    <h3>ML detection</h3>
                    <ul className="node-helper__list">
                      <li>Model: {String(mlDet.model_id)}</li>
                      <li>Spoof: {Math.round(Number(mlDet.spoof_score) * 100)}%</li>
                      <li>Bonafide: {Math.round(Number(mlDet.bonafide_score) * 100)}%</li>
                    </ul>
                  </section>
                ) : null}
                <p className="compliance-hint">Indicators only — not legal proof.</p>
                <button type="button" onClick={copyAuthenticity}>
                  Copy report JSON
                </button>
              </>
            )}
          </div>
        ) : null}
        {tab === "disclosure" ? (
          <div className="compliance-body">
            <p className="compliance-hint">
              Contribution Mix above is from provenance classes on this patch
              {contributionMix.passthrough
                ? ` (${contributionMix.passthrough} passthrough/utility node${
                    contributionMix.passthrough === 1 ? "" : "s"
                  } excluded)`
                : ""}
              . It is not an audio detection score.
            </p>
            <p className="disclosure-text">{provenance?.focus_disclosure ?? "Render first to generate disclosure copy."}</p>
            <button type="button" onClick={copyDisclosure}>
              Copy disclosure
            </button>
          </div>
        ) : null}
      </aside>
    </div>
  );
}
