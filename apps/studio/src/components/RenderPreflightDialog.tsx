import type { WorkflowPreflight } from "../types";
import type { WorkflowPreflightCheck } from "../renderPreflight";

type Props = {
  open: boolean;
  mode: "block" | "warn";
  preflight: WorkflowPreflight;
  issues: WorkflowPreflightCheck[];
  onCancel: () => void;
  onContinue?: () => void;
  onOpenSettings?: () => void;
  onOpenModelBrowser?: () => void;
};

export default function RenderPreflightDialog({
  open,
  mode,
  preflight,
  issues,
  onCancel,
  onContinue,
  onOpenSettings,
  onOpenModelBrowser,
}: Props) {
  if (!open) return null;

  const downloadLabel =
    preflight.download.known_mb >= 1000
      ? `~${(preflight.download.known_mb / 1000).toFixed(1)} GB`
      : `~${Math.round(preflight.download.known_mb)} MB`;

  return (
    <div className="render-preflight-backdrop" role="presentation">
      <div
        className="render-preflight-dialog"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="render-preflight-title"
      >
        <h2 id="render-preflight-title">
          {mode === "block" ? "Cannot start render" : "Check machine before render"}
        </h2>
        <p className="render-preflight-dialog__lead">
          Peak VRAM ~{preflight.peak_vram_gb > 0 ? `${preflight.peak_vram_gb} GB` : "n/a"}
          {" · "}
          Download {downloadLabel}
          {" · "}
          Rough time ~{preflight.render_time.low_seconds}–{preflight.render_time.high_seconds}s / min
        </p>
        <ul className="render-preflight-dialog__issues">
          {issues.map((issue) => (
            <li key={issue.code} data-severity={issue.severity}>
              <strong>{issue.code}</strong>
              <span>{issue.message}</span>
            </li>
          ))}
        </ul>
        <div className="render-preflight-dialog__actions">
          {issues.some((issue) => issue.code === "HF_TOKEN_MISSING") && onOpenSettings ? (
            <button type="button" className="render-preflight-dialog__primary" onClick={onOpenSettings}>
              Open Settings
            </button>
          ) : null}
          {onOpenModelBrowser ? (
            <button type="button" onClick={onOpenModelBrowser}>
              Model Browser
            </button>
          ) : null}
          {mode === "warn" && onContinue ? (
            <button type="button" className="render-preflight-dialog__primary" onClick={onContinue}>
              Continue anyway
            </button>
          ) : null}
          <button type="button" onClick={onCancel}>
            {mode === "block" ? "Close" : "Cancel"}
          </button>
        </div>
      </div>
    </div>
  );
}
