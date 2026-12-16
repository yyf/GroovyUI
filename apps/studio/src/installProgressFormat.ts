import type { ModelInstallState } from "./types";

export function formatBytesShort(bytes: number | null | undefined): string | null {
  if (bytes == null || !Number.isFinite(bytes) || bytes < 0) return null;
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  const mb = bytes / (1024 * 1024);
  if (mb < 1024) return `${mb >= 10 ? Math.round(mb) : mb.toFixed(1)} MB`;
  return `${(mb / 1024).toFixed(1)} GB`;
}

export function formatEtaShort(seconds: number | null | undefined): string | null {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return null;
  if (seconds < 1) return "<1s";
  if (seconds < 60) return `~${Math.round(seconds)}s`;
  const minutes = Math.floor(seconds / 60);
  const rem = Math.round(seconds % 60);
  if (minutes < 60) return rem > 0 ? `~${minutes}m ${rem}s` : `~${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return mins > 0 ? `~${hours}h ${mins}m` : `~${hours}h`;
}

export function installPhaseLabel(state: Pick<ModelInstallState, "status" | "phase">): string {
  const phase = state.phase || state.status;
  if (phase === "deps") return "Installing deps";
  if (phase === "downloading" || state.status === "downloading") return "Downloading";
  if (phase === "verifying" || state.status === "verifying") return "Verifying";
  if (phase === "cancelling" || state.status === "cancelling") return "Cancelling";
  if (state.status === "ready") return "Ready";
  if (state.status === "failed") return "Failed";
  return (phase || state.status || "working").replace(/_/g, " ");
}

/** Prefer server message; fall back to phase + percent / bytes / ETA. */
export function installStatusDetail(
  state: ModelInstallState,
  options?: { stillWorking?: boolean },
): string {
  const parts: string[] = [];
  if (state.message?.trim()) {
    parts.push(state.message.trim());
  } else {
    parts.push(installPhaseLabel(state));
  }
  const done = formatBytesShort(state.bytes_done);
  const total = formatBytesShort(state.bytes_total);
  if (done && total) {
    parts.push(`${done} / ${total}`);
  } else if (state.progress != null && state.status !== "ready") {
    parts.push(`${Math.round(state.progress * 100)}%`);
  }
  const eta = formatEtaShort(state.eta_seconds);
  if (eta) {
    parts.push(`ETA ${eta}`);
  } else if (options?.stillWorking) {
    parts.push("still working…");
  }
  return parts.join(" · ");
}
