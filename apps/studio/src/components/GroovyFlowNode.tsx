import { memo, useCallback, useRef, type PointerEvent as ReactPointerEvent } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import { useAudition } from "../context/AuditionContext";
import { usePreviewVideoSize } from "../context/PreviewVideoSizeContext";
import { useTrajectoryEdit } from "../context/TrajectoryEditContext";
import type { CanvasNodeKind } from "../nodeKinds";
import { shortCanvasIssueLabel } from "../planModelSanitize";
import { socketTypeColor } from "../socketTypes";
import type { NodeRenderStatus } from "../types";
import { projectMediaUrl } from "../api";
import { lockPreviewImageSize, lockPreviewVideoSize } from "../workflow";
import { PreviewVideoTransport } from "./PreviewVideoTransport";
import { TrajectoryAuthorPad } from "./TrajectoryPanel";

export type NodeSocketSpec = {
  name: string;
  type: string;
  optional?: boolean;
  /** Workflow link slot index — must match handle id when present. */
  slot?: number;
};

export type GroovyNodeData = {
  label: string;
  /** AI vs DSP/core — drives canvas chrome. */
  kind?: CanvasNodeKind;
  status: NodeRenderStatus;
  nodeId: string;
  /** Show headphone cue — node type can audition (AUDIO/MIDI/…). */
  canAudition?: boolean;
  /** True when cached PCM/MIDI is ready to play. */
  auditionReady?: boolean;
  issue?: string;
  /** Live render hint (e.g. model download on a slow AI hop). */
  activityLabel?: string;
  /** Minimal top-right chip: live phase (`rendering`) or pipeline-time share (`42%`). */
  cornerLabel?: string;
  /** Truncated TEXT output shown on-node (Preview / Whisper / Prompt). */
  previewText?: string;
  /** BatchPrompt LED: ready | processing | done | warning. */
  batchLed?: "ready" | "processing" | "done" | "warning";
  /** BatchPrompt progress chip, e.g. 2/5. */
  batchProgress?: string;
  /** BatchPrompt per-prompt panes (edge lit when processed). */
  batchPanes?: { index: number; text: string; state: "pending" | "active" | "done" | "warning" }[];
  /** Project-relative muxed VIDEO path for on-node player (PreviewVideo only). */
  previewVideoPath?: string;
  /** Playlist for multi-take PreviewVideo review (batch exports, folders, …). */
  previewVideoClips?: { path: string; label?: string }[];
  /** Active index into previewVideoClips. */
  previewClipIndex?: number;
  /** Aspect-locked on-canvas video panel size (PreviewVideo). */
  previewVideoWidth?: number;
  previewVideoHeight?: number;
  previewVideoAspect?: number;
  /** Project-relative IMAGE path for on-node still (PreviewImage only). */
  previewImagePath?: string;
  /** Aspect-locked on-canvas image panel size (PreviewImage). */
  previewImageWidth?: number;
  previewImageHeight?: number;
  previewImageAspect?: number;
  /** Freeform Note comment shown on-node. */
  noteText?: string;
  /** Channel layout / count chip (LoadAudio, Preview, SaveAudio). */
  channelLabel?: string;
  /** Model id when multiple nodes share this type (e.g. two WhisperSTT). */
  modelHint?: string;
  /** TRAJECTORY cache id for on-node XYZ mini plot. */
  trajectoryId?: string;
  /** Monitor role when this is a TrajectoryMonitor (input | output). */
  trajectoryRole?: "input" | "output";
  /** Upstream / self TrajectoryAuthor id for canvas XYZ drag edits. */
  trajectoryAuthorId?: string;
  /** Live author widgets mirrored onto canvas pads (includes optional drawn `points` JSON). */
  trajectoryWidgets?: Record<string, number | string>;
  /** Brief ⌘F locate pulse. */
  found?: boolean;
  /** Tab Creative Agent ghost preview (non-committed). */
  ghost?: boolean;
  ghostStep?: number;
  ghostTitle?: string;
  /** Next hop awaiting Tab approve. */
  ghostNext?: boolean;
  inputs?: NodeSocketSpec[];
  outputs?: NodeSocketSpec[];
};

function statusLabel(status: NodeRenderStatus): string {
  switch (status) {
    case "running":
      return "●";
    case "cached":
      return "✓";
    case "stale":
      return "…";
    default:
      return "";
  }
}

function handleTop(index: number, total: number): string {
  if (total <= 1) return "50%";
  return `${((index + 1) / (total + 1)) * 100}%`;
}

function handleId(socket: NodeSocketSpec, index: number): string {
  return String(socket.slot ?? index);
}

function isGenericSocketName(name: string): boolean {
  const normalized = name.trim().toLowerCase();
  return (
    normalized === "" ||
    normalized === "in" ||
    normalized === "out" ||
    normalized === "audio" ||
    normalized === "output_0" ||
    /^in_\d+$/.test(normalized) ||
    /^out_\d+$/.test(normalized)
  );
}

/** Canvas inlet labels — keep schema names stable, show intent on GenerateAudio / GenerateVideo. */
function inletDisplayName(nodeLabel: string, socketName: string): string {
  if (
    (nodeLabel === "GenerateAudio" || nodeLabel === "GenerateVideo") &&
    socketName === "text"
  ) {
    return "prompt";
  }
  return socketName;
}

function GroovyFlowNode({ data, selected }: NodeProps) {
  const nodeData = data as GroovyNodeData;
  const badge = statusLabel(nodeData.status);
  const audition = useAudition();
  const { patchAuthor } = useTrajectoryEdit();
  const { patchSize, setClipIndex } = usePreviewVideoSize();
  const resizeDrag = useRef<{
    startX: number;
    startW: number;
    aspect: number;
  } | null>(null);
  const inputs =
    nodeData.inputs !== undefined ? nodeData.inputs : [{ name: "in", type: "AUDIO", slot: 0 }];
  const outputs =
    nodeData.outputs !== undefined ? nodeData.outputs : [{ name: "out", type: "AUDIO", slot: 0 }];
  const showAuthorPad = Boolean(nodeData.trajectoryAuthorId && nodeData.trajectoryWidgets);
  const videoW = nodeData.previewVideoWidth ?? 240;
  const videoH = nodeData.previewVideoHeight ?? 135;
  const videoAspect = nodeData.previewVideoAspect ?? 16 / 9;
  const imageW = nodeData.previewImageWidth ?? 240;
  const imageH = nodeData.previewImageHeight ?? 240;
  const imageAspect = nodeData.previewImageAspect ?? 1;
  const noteLineCount =
    nodeData.noteText != null
      ? Math.max(3, nodeData.noteText.split("\n").length)
      : 0;
  const minHeight = Math.max(
    nodeData.noteText != null ? Math.min(420, 48 + noteLineCount * 16) : 52,
    // BatchPrompt footprint is fixed via RF style (Note-narrow + internal scroll).
    nodeData.label === "BatchPrompt" ? 280 : 0,
    showAuthorPad ? 200 : nodeData.trajectoryId ? 160 : 0,
    // Title chrome (~36) + transport (~28) + optional multi-clip strip (~22).
    nodeData.previewVideoPath || nodeData.label === "PreviewVideo"
      ? videoH +
        (nodeData.previewVideoPath
          ? 64 + ((nodeData.previewVideoClips?.length ?? 0) > 1 ? 22 : 0)
          : 36)
      : 0,
    // Title chrome only for stills (no transport). Keep in sync with PREVIEW_IMAGE_CHROME_H.
    nodeData.previewImagePath || nodeData.label === "PreviewImage" ? imageH + 36 : 0,
    Math.max(inputs.length, outputs.length) * 24 + 20,
  );

  const onVideoResizePointerDown = useCallback(
    (event: ReactPointerEvent<HTMLSpanElement>) => {
      event.preventDefault();
      event.stopPropagation();
      const target = event.currentTarget;
      target.setPointerCapture(event.pointerId);
      resizeDrag.current = {
        startX: event.clientX,
        startW: videoW,
        aspect: videoAspect,
      };
      const onMove = (ev: PointerEvent) => {
        const drag = resizeDrag.current;
        if (!drag) return;
        const nextW = drag.startW + (ev.clientX - drag.startX);
        const locked = lockPreviewVideoSize("preview_width", nextW, drag.aspect);
        patchSize(nodeData.nodeId, locked.preview_width, locked.preview_height);
      };
      const onUp = (ev: PointerEvent) => {
        resizeDrag.current = null;
        try {
          target.releasePointerCapture(ev.pointerId);
        } catch {
          /* already released */
        }
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    },
    [nodeData.nodeId, patchSize, videoAspect, videoW],
  );

  const onImageResizePointerDown = useCallback(
    (event: ReactPointerEvent<HTMLSpanElement>) => {
      event.preventDefault();
      event.stopPropagation();
      const target = event.currentTarget;
      target.setPointerCapture(event.pointerId);
      resizeDrag.current = {
        startX: event.clientX,
        startW: imageW,
        aspect: imageAspect,
      };
      const onMove = (ev: PointerEvent) => {
        const drag = resizeDrag.current;
        if (!drag) return;
        const nextW = drag.startW + (ev.clientX - drag.startX);
        const locked = lockPreviewImageSize("preview_width", nextW, drag.aspect);
        patchSize(nodeData.nodeId, locked.preview_width, locked.preview_height);
      };
      const onUp = (ev: PointerEvent) => {
        resizeDrag.current = null;
        try {
          target.releasePointerCapture(ev.pointerId);
        } catch {
          /* already released */
        }
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    },
    [imageAspect, imageW, nodeData.nodeId, patchSize],
  );
  const isNote = nodeData.label === "Note";
  const isBatchPrompt = nodeData.label === "BatchPrompt";
  const kind = nodeData.kind ?? "core";
  const kindClass = isNote ? "" : ` groovy-node--${kind}`;
  const namedInlets = inputs.some((socket) => !isGenericSocketName(socket.name));
  const namedOutlets = outputs.some((socket) => !isGenericSocketName(socket.name));
  // BatchPrompt: keep chrome thin — handles stay; labels steal scroll viewport.
  const showInputLabels = !isBatchPrompt && (inputs.length > 1 || namedInlets);
  const showOutputLabels =
    !isBatchPrompt &&
    (outputs.length > 1 ||
      (nodeData.channelLabel && outputs.length === 1 && nodeData.label === "LoadAudio") ||
      namedOutlets);

  const ghost = Boolean(nodeData.ghost);
  return (
    <div
      className={`groovy-node groovy-node--${nodeData.status}${kindClass}${nodeData.issue ? " groovy-node--issue" : ""}${selected ? " groovy-node--selected" : ""}${nodeData.found ? " groovy-node--found" : ""}${isNote ? " groovy-node--note" : ""}${isBatchPrompt ? " groovy-node--batch-prompt" : ""}${ghost ? " groovy-node--ghost" : ""}${nodeData.ghostNext ? " groovy-node--ghost-next" : ""}`}
      style={{ minHeight: isBatchPrompt ? undefined : minHeight, height: isBatchPrompt ? "100%" : undefined }}
      data-kind={isNote ? "note" : kind}
      aria-busy={nodeData.status === "running"}
    >
      <span className="groovy-node__ticks" aria-hidden />
      {ghost && nodeData.ghostStep != null ? (
        <span className="groovy-node__ghost-step" aria-hidden>
          {nodeData.ghostStep}
        </span>
      ) : null}
      {ghost && nodeData.ghostNext ? (
        <span className="groovy-node__ghost-tab" title="Press Tab to approve">
          Tab
        </span>
      ) : null}
      {inputs.map((socket, index) => (
        <Handle
          key={`in-${socket.slot ?? index}-${socket.name}`}
          id={handleId(socket, index)}
          type="target"
          position={Position.Left}
          className="groovy-handle"
          style={{
            top: handleTop(index, inputs.length),
            background: socketTypeColor(socket.type),
          }}
          title={`${inletDisplayName(nodeData.label, socket.name)} (${socket.type})`}
        />
      ))}
      <div className="groovy-node__body">
        <div className="groovy-node__title">
          <span className="groovy-node__label-row">
            {!isNote && kind === "ai" ? (
              <span className="groovy-node__kind-tag" title="AI inference node">
                AI
              </span>
            ) : null}
            <span>{isNote ? "Note" : nodeData.label}</span>
          </span>
          <span className="groovy-node__actions">
            {nodeData.canAudition ? (
              <button
                type="button"
                className={`groovy-node__headphone${nodeData.auditionReady ? "" : " groovy-node__headphone--idle"}`}
                title={
                  nodeData.auditionReady
                    ? nodeData.channelLabel
                      ? `Audition (${nodeData.channelLabel})`
                      : "Audition node"
                    : "Render to audition"
                }
                disabled={!nodeData.auditionReady}
                onClick={(event) => {
                  event.stopPropagation();
                  if (!nodeData.auditionReady) return;
                  audition(nodeData.nodeId);
                }}
              >
                🎧
                {nodeData.channelLabel ? (
                  <span className="groovy-node__headphone-ch">{nodeData.channelLabel}</span>
                ) : null}
              </button>
            ) : null}
            {nodeData.cornerLabel ? (
              <span
                className={`groovy-node__corner${nodeData.status === "running" ? " groovy-node__corner--live" : ""}`}
                title={nodeData.cornerLabel}
              >
                {nodeData.cornerLabel}
              </span>
            ) : null}
            {nodeData.batchLed ? (
              <span
                className={`groovy-node__batch-led groovy-node__batch-led--${nodeData.batchLed}`}
                title={`Batch: ${nodeData.batchLed}${nodeData.batchProgress ? ` ${nodeData.batchProgress}` : ""}`}
                aria-label={`Batch ${nodeData.batchLed}`}
              >
                <span className="groovy-node__batch-led-dot" aria-hidden />
                <span className="groovy-node__batch-led-label">
                  {nodeData.batchLed}
                  {nodeData.batchProgress ? ` ${nodeData.batchProgress}` : ""}
                </span>
              </span>
            ) : null}
            {badge ? <span className={`groovy-node__badge groovy-node__badge--${nodeData.status}`}>{badge}</span> : null}
          </span>
        </div>
        {nodeData.modelHint ? (
          <p className="groovy-node__model-hint" title={nodeData.modelHint}>
            {nodeData.modelHint}
          </p>
        ) : null}
        {showInputLabels ? (
          <ul className="groovy-node__socket-list" aria-hidden>
            {inputs.map((socket) => (
              <li key={socket.name}>
                <span className="groovy-node__socket-dot" style={{ background: socketTypeColor(socket.type) }} />
                {inletDisplayName(nodeData.label, socket.name)}
              </li>
            ))}
          </ul>
        ) : null}
        {showOutputLabels ? (
          <ul className="groovy-node__socket-list groovy-node__socket-list--outputs" aria-hidden>
            {outputs.map((socket) => (
              <li key={`out-label-${socket.slot ?? socket.name}`}>
                <span className="groovy-node__socket-dot" style={{ background: socketTypeColor(socket.type) }} />
                {socket.name}
              </li>
            ))}
          </ul>
        ) : null}
        {nodeData.channelLabel && !nodeData.canAudition ? (
          <p className="groovy-node__channel" title={`Channel layout: ${nodeData.channelLabel}`}>
            {nodeData.channelLabel}
          </p>
        ) : null}
        {nodeData.noteText != null ? (
          <p
            className={`groovy-node__note-text${nodeData.noteText.trim() ? "" : " groovy-node__note-text--empty"}`}
            title={nodeData.noteText.trim() ? nodeData.noteText : undefined}
          >
            {nodeData.noteText.trim() ? nodeData.noteText : "Add a comment…"}
          </p>
        ) : null}
        {nodeData.issue ? (
          <p className="groovy-node__issue" title={nodeData.issue}>
            {shortCanvasIssueLabel(nodeData.issue)}
          </p>
        ) : null}
        {nodeData.activityLabel ? (
          <p className="groovy-node__activity" role="status">
            {nodeData.activityLabel}
          </p>
        ) : null}
        {nodeData.batchPanes && nodeData.batchPanes.length > 0 ? (
          <ul
            className="groovy-node__batch-panes nodrag nowheel nopan"
            aria-label="Prompt batch"
            onPointerDown={(event) => event.stopPropagation()}
            onWheel={(event) => {
              // Keep wheel on the pane list — don't zoom/pan the canvas.
              event.stopPropagation();
            }}
          >
            {nodeData.batchPanes.map((pane) => (
              <li
                key={`batch-pane-${pane.index}`}
                className={`groovy-node__batch-pane groovy-node__batch-pane--${pane.state}`}
                title={pane.text}
              >
                <span className="groovy-node__batch-pane-index">{pane.index + 1}</span>
                <span className="groovy-node__batch-pane-text">{pane.text}</span>
              </li>
            ))}
          </ul>
        ) : null}
        {nodeData.previewText && !(nodeData.batchPanes && nodeData.batchPanes.length > 0) ? (
          <p className="groovy-node__preview-text" title={nodeData.previewText}>
            {nodeData.previewText}
          </p>
        ) : null}
        {nodeData.label === "PreviewVideo" ? (
          nodeData.previewVideoPath || (nodeData.previewVideoClips?.length ?? 0) > 0 ? (
            <PreviewVideoTransport
              clips={
                nodeData.previewVideoClips?.length
                  ? nodeData.previewVideoClips
                  : nodeData.previewVideoPath
                    ? [{ path: nodeData.previewVideoPath }]
                    : []
              }
              clipIndex={nodeData.previewClipIndex ?? 0}
              onClipIndexChange={(index) => setClipIndex(nodeData.nodeId, index)}
              width={videoW}
              height={videoH}
              selected={selected}
              onResizePointerDown={onVideoResizePointerDown}
            />
          ) : (
            <div
              className={`groovy-node__video nodrag nopan${selected ? " groovy-node__video--selected" : ""}`}
              style={{ width: videoW, height: videoH }}
              onPointerDown={(event) => event.stopPropagation()}
            >
              <div className="groovy-node__video-placeholder">Render to preview</div>
              <span
                className="groovy-node__video-resize"
                title="Drag to scale (aspect locked)"
                onPointerDown={onVideoResizePointerDown}
              />
            </div>
          )
        ) : null}
        {nodeData.label === "PreviewImage" ||
        ((nodeData.label === "GenerateImage" || nodeData.label === "LoadImage") &&
          nodeData.previewImagePath) ? (
          <div
            className={`groovy-node__image nodrag nopan${selected ? " groovy-node__image--selected" : ""}`}
            style={{ width: imageW, height: imageH }}
            onPointerDown={(event) => event.stopPropagation()}
          >
            {nodeData.previewImagePath ? (
              <img
                key={nodeData.previewImagePath}
                className="groovy-node__image-frame"
                src={projectMediaUrl(nodeData.previewImagePath)}
                alt=""
                draggable={false}
              />
            ) : (
              <div className="groovy-node__image-placeholder">Render to preview</div>
            )}
            {nodeData.label === "PreviewImage" ? (
              <span
                className="groovy-node__image-resize"
                title="Drag to scale (aspect locked)"
                onPointerDown={onImageResizePointerDown}
              />
            ) : null}
          </div>
        ) : null}
        {showAuthorPad && nodeData.trajectoryAuthorId && nodeData.trajectoryWidgets ? (
          <div
            className="groovy-node__trajectory groovy-node__trajectory--editable nodrag nopan"
            onPointerDown={(event) => event.stopPropagation()}
          >
            <TrajectoryAuthorPad
              widgets={nodeData.trajectoryWidgets}
              size={128}
              compact
              role={nodeData.trajectoryRole ?? "input"}
              trajectoryId={nodeData.trajectoryId}
              onChange={(patch) => patchAuthor(nodeData.trajectoryAuthorId!, patch)}
            />
          </div>
        ) : nodeData.trajectoryId ? (
          <div className="groovy-node__trajectory" onPointerDown={(event) => event.stopPropagation()}>
            <TrajectoryAuthorPad
              widgets={{}}
              size={128}
              compact
              role={nodeData.trajectoryRole ?? "output"}
              trajectoryId={nodeData.trajectoryId}
            />
          </div>
        ) : nodeData.label === "TrajectoryMonitor" || nodeData.label === "TrajectoryAuthor" ? (
          <p className="groovy-node__trajectory-hint">Wire TRAJECTORY · Render · Play</p>
        ) : null}
      </div>
      {outputs.map((socket, index) => (
        <Handle
          key={`out-${socket.slot ?? index}-${socket.name}`}
          id={handleId(socket, index)}
          type="source"
          position={Position.Right}
          className="groovy-handle"
          style={{
            top: handleTop(index, outputs.length),
            background: socketTypeColor(socket.type),
          }}
          title={`${socket.name} (${socket.type})`}
        />
      ))}
    </div>
  );
}

export default memo(GroovyFlowNode);
