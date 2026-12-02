import { useEffect } from "react";
import { useReactFlow, useUpdateNodeInternals } from "@xyflow/react";
import { FIT_ALL_OPTIONS } from "../canvasViewport";

type Props = {
  canvasSelector: string;
  onCenterReady: (getter: () => { x: number; y: number }) => void;
  /** Bumps when derived flow nodes change — forces handle remeasure for new edges. */
  nodeSyncKey?: string;
  /** Bumps after template load — fits all nodes in view. */
  fitViewKey?: number;
  /** Bumps during Tab Creative growth — animated zoom-out to keep ghosts in view. */
  softFitKey?: number;
};

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

export default function FlowViewportBridge({
  canvasSelector,
  onCenterReady,
  nodeSyncKey,
  fitViewKey,
  softFitKey,
}: Props) {
  const { screenToFlowPosition, getNodes, fitView } = useReactFlow();
  const updateNodeInternals = useUpdateNodeInternals();

  useEffect(() => {
    onCenterReady(() => {
      const element = document.querySelector(canvasSelector);
      if (!element) return { x: 320, y: 200 };
      const rect = element.getBoundingClientRect();
      return screenToFlowPosition({
        x: rect.left + rect.width / 2,
        y: rect.top + rect.height / 2,
      });
    });
  }, [canvasSelector, onCenterReady, screenToFlowPosition]);

  useEffect(() => {
    if (!nodeSyncKey) return;
    const frame = requestAnimationFrame(() => {
      for (const node of getNodes()) {
        updateNodeInternals(node.id);
      }
    });
    return () => cancelAnimationFrame(frame);
  }, [nodeSyncKey, updateNodeInternals, getNodes]);

  // Fit only when fitViewKey bumps (template load / Fit all / import). Do NOT
  // depend on nodeSyncKey — PreviewVideo clip scroll updates node.data and would
  // otherwise re-fit / zoom the canvas out from under the user.
  useEffect(() => {
    if (!fitViewKey) return;
    let cancelled = false;
    let frames = 0;
    const tryFit = () => {
      if (cancelled) return;
      if (getNodes().length === 0 && frames < 8) {
        frames += 1;
        requestAnimationFrame(tryFit);
        return;
      }
      if (getNodes().length === 0) return;
      void fitView({ ...FIT_ALL_OPTIONS, duration: 0 });
    };
    const frame = requestAnimationFrame(tryFit);
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
    };
  }, [fitViewKey, fitView, getNodes]);

  useEffect(() => {
    if (!softFitKey) return;
    const frame = requestAnimationFrame(() => {
      if (getNodes().length === 0) return;
      void fitView({
        padding: 0.28,
        duration: 560,
        minZoom: FIT_ALL_OPTIONS.minZoom,
        maxZoom: 1.1,
      });
    });
    return () => cancelAnimationFrame(frame);
  }, [softFitKey, fitView, getNodes]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (isEditableTarget(event.target)) return;
      if (!(event.metaKey || event.ctrlKey) || event.key !== "0") return;
      if (getNodes().length === 0) return;
      event.preventDefault();
      void fitView({ ...FIT_ALL_OPTIONS });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fitView, getNodes]);

  return null;
}
