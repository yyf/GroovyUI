import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { installStatusDetail } from "../installProgressFormat";
import type { ModelInstallState } from "../types";

type ActiveInstall = {
  modelId: string;
  name?: string;
  state: ModelInstallState;
  updatedAt: number;
};

type Props = {
  installs: ActiveInstall[];
  onOpenBrowser?: () => void;
};

function isActiveStatus(status: string): boolean {
  return status === "downloading" || status === "verifying" || status === "cancelling";
}

export default function InstallActivityBar({ installs, onOpenBrowser }: Props) {
  const [now, setNow] = useState(() => Date.now());
  const active = useMemo(
    () => installs.filter((entry) => isActiveStatus(entry.state.status)),
    [installs],
  );

  useEffect(() => {
    if (!active.length) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active.length]);

  if (!active.length) return null;

  const primary = active[0];
  const staleMs = now - primary.updatedAt;
  const stillWorking = staleMs > 8000;
  const detail = installStatusDetail(primary.state, { stillWorking });
  const progress = primary.state.progress;
  const pct = progress != null ? Math.round(progress * 100) : null;
  const extra = active.length > 1 ? ` (+${active.length - 1} more)` : "";

  return (
    <div className="install-activity" role="status" aria-live="polite">
      <div className="install-activity__main">
        <span className="install-activity__spinner" aria-hidden />
        <div className="install-activity__text">
          <span className="install-activity__label">
            {primary.name || primary.modelId}
            {extra}
          </span>
          <span className="install-activity__meta">{detail}</span>
        </div>
        {onOpenBrowser ? (
          <button type="button" className="install-activity__open" onClick={onOpenBrowser}>
            Model Browser
          </button>
        ) : null}
      </div>
      <div
        className="install-activity__bar"
        data-indeterminate={pct == null ? "true" : "false"}
        style={pct != null ? ({ ["--install-pct" as string]: `${pct}%` } as CSSProperties) : undefined}
      />
      {stillWorking ? (
        <p className="install-activity__hint">Large first downloads can take minutes — still working.</p>
      ) : null}
    </div>
  );
}

export type { ActiveInstall };
