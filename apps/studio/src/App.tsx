import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Controls,
  ReactFlow,
  ReactFlowProvider,
  type Connection,
  type EdgeChange,
  type Node,
  type NodeChange,
  type NodeTypes,
  useNodesState,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  finishActivationSession,
  hasActiveActivationSession,
  recordActivationMilestone,
  startActivationSession,
} from "./activationDiagnostics";
import {
  API,
  executeWorkflow,
  fetchCompliance,
  fetchAllNodeSchemas,
  fetchAudioFileMeta,
  fetchCacheMetrics,
  fetchStudioSettings,
  fetchWorkflowPreflight,
  fetchWorkflowValidation,
  fetchTemplate,
  fetchModelCard,
  findMissingWorkflowModels,
  installModelWithProgress,
  fetchProjectWaveform,
  fetchWaveform,
  fetchMidiRoll,
  listTemplates,
  saveUserTemplate,
  shareWorkflow,
  deleteUserTemplate,
  planCreativeAgent,
  previewUrl,
  projectAudioPreviewUrl,
  uploadProjectAudio,
  type TemplateListItem,
} from "./api";
import {
  applyCreativeAgentAction,
  type CreativeAgentAction,
} from "./creativeAgentApply";
import {
  canvasSnapshotForCreative,
  creativeSessionStatus,
  creativeTabPrompt,
  projectCreativeGhosts,
  recordCreativePlanDuration,
  type CreativeTabSession,
} from "./creativeTabSession";
import CreativeTabHud from "./components/CreativeTabHud";
import { CANVAS_MAX_ZOOM, CANVAS_MIN_ZOOM, FIT_ALL_OPTIONS } from "./canvasViewport";
import ComplianceDrawer from "./components/ComplianceDrawer";
import FlowViewportBridge from "./components/FlowViewportBridge";
import FitAllControl from "./components/FitAllControl";
import GridControl from "./components/GridControl";
import CanvasZoomGrid, { CANVAS_GRID_GAP, snapFlowPosition } from "./components/CanvasZoomGrid";
import CanvasNodeFinder from "./components/CanvasNodeFinder";
import CanvasNodePicker from "./components/CanvasNodePicker";
import { CLAUDE_UX_ENABLED, TAB_GROW_UX_ENABLED } from "./claudeFeatures";
import { sanitizePlanWorkflowModels } from "./planModelSanitize";
import FpsMeter from "./components/FpsMeter";
import GroovyFlowNode from "./components/GroovyFlowNode";
import type { GroovyNodeData } from "./components/GroovyFlowNode";
import ModuleGroupNode from "./components/ModuleGroupNode";
import ModelBrowser from "./components/ModelBrowser";
import NodeHelper from "./components/NodeHelper";
import NodePalette, { defaultWidgetsForNode } from "./components/NodePalette";
import OnboardingOverlay, { isOnboardingComplete } from "./components/OnboardingOverlay";
import SidePanel from "./components/SidePanel";
import StudioTopBar from "./components/StudioTopBar";
import TransportBar from "./components/TransportBar";
import CanvasErrorBoundary from "./components/CanvasErrorBoundary";
import {
  apiLedTone,
  canvasLedTone,
  renderLedTone,
  type StatusLedSpec,
} from "./components/StatusLeds";
import HeroLoopCoach, { isAuditionableCoachNode } from "./components/HeroLoopCoach";
import InstallActivityBar, { type ActiveInstall } from "./components/InstallActivityBar";
import RenderPreflightDialog from "./components/RenderPreflightDialog";
import RenderActivityBar from "./components/RenderActivityBar";
import {
  decideRenderPreflight,
  preflightContinueSessionKey,
  workflowPreflightFingerprint,
  type WorkflowPreflightCheck,
} from "./renderPreflight";
import { AuditionContext } from "./context/AuditionContext";
import { PreviewVideoSizeContext } from "./context/PreviewVideoSizeContext";
import { TrajectoryEditContext } from "./context/TrajectoryEditContext";
import {
  applyMinimalPatchToCanvas,
  augmentNodeWithExample,
  getMinimalPatch,
  type MinimalPatch,
} from "./nodeMinimalPatches";
import { useLiveIo } from "./hooks/useLiveIo";
import { useWorkflowHistory } from "./hooks/useWorkflowHistory";
import {
  applyModelSwaps,
  resolveFastPathPreviewTarget,
  runFastPathSequence,
  type FastPathRunResult,
} from "./fastPath";
import {
  resolveInferenceParams,
  widgetsAfterModelSwap,
  widgetsForDroppedModel,
} from "./modelNodeWidgets";
import { isAiNodeType } from "./nodeKinds";
import {
  aiNodePhaseLabel,
  nodeStatusOnProgress,
  nodeTimingPercents,
  slowAiDownloadLabel,
} from "./renderActivity";
import type {
  JobState,
  ModelBrowserLaunch,
  NodeRenderStatus,
  NodeSchema,
  Workflow,
  WorkflowPreflight,
} from "./types";
import GatedModelAccessGuide from "./components/GatedModelAccessGuide";
import {
  firstGatedModelId,
  gatedAccessAckKey,
  gatedAccessFor,
  looksLikeGatedAccessError,
  nodeIdForGatedModel,
} from "./gatedModelAccess";
import type { WorkflowClipboard } from "./workflow";
import { nextActiveEdgeIds, resolveEdgePlaybackTarget } from "./edgePlayback";
import { attachTransportVideoSync } from "./transportVideoSync";
import {
  cachedStatusFromOutputs,
  connectNodes,
  addNodeToWorkflow,
  applyDroppedAudio,
  applyDroppedImage,
  groupForSelection,
  formatJobError,
  layoutWorkflowNodes,
  ensureNoOverlappingNodes,
  flowNodesSyncKey,
  listDistinctChainHops,
  mergeFlowNodes,
  nodeIssuesFromValidation,
  previewCacheId,
  previewMidiId,
  savedFilePath,
  savedProvenancePath,
  duplicateSelection,
  extractSelection,
  pasteSelection,
  preferredAuditionNodeId,
  preferredVideoPreviewNodeId,
  disconnectPort,
  estimateNodeSize,
  removeLinks,
  removeNodesFromWorkflow,
  resolveComparePair,
  resolveNodeListenId,
  resolveNodeListenOutput,
  resolveNodeInspectorOutput,
  resolveRenderAllTargets,
  resolveTargetNode,
  withAuthenticityRenderTargets,
  findUpstreamLoadAudio,
  appendPreviewVideoClip,
  findPromptBatchDriver,
  parseBatchPrompts,
  patchBatchPromptPass,
  pingLinkIdsForBatch,
  previewClipLabelForPrompt,
  previewVideoIdsForSaveVideo,
  previewVideoPath,
  resolvePreviewVideoAuditionCacheId,
  resolvePreviewVideoAuditionPath,
  setPreviewVideoClipIndex,
  setPreviewVideoClips,
  lockPreviewImageSize,
  lockPreviewVideoSize,
  previewImageAspect,
  previewVideoAspect,
  rescalePointsWidgetJson,
  setLinkColor,
  syncPositions,
  toggleGroupCollapsed,
  workflowToFlowEdges,
  workflowToFlowNodes,
  normalizeLoadedWorkflow,
} from "./workflow";

const nodeTypes: NodeTypes = { groovy: GroovyFlowNode, groovyGroup: ModuleGroupNode };

function emptyWorkflow(): Workflow {
  return {
    schema_version: "1.0.0",
    groovy_version: "0.1.0",
    id: crypto.randomUUID(),
    metadata: { title: "Untitled", description: "Pick a template or add nodes to start." },
    nodes: [],
    links: [],
    groups: [],
    view: { zoom: 1, pan: { x: 0, y: 0 } },
  };
}

function formatActivationDuration(elapsedMs: number): string {
  const totalSeconds = Math.max(0, Math.round(elapsedMs / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return minutes > 0 ? `${minutes}m ${seconds}s` : `${seconds}s`;
}

export default function App() {
  const { workflow, setWorkflow, resetHistory, undo, redo } = useWorkflowHistory(emptyWorkflow());
  const [templates, setTemplates] = useState<TemplateListItem[]>([]);
  const [activeTemplateId, setActiveTemplateId] = useState("");
  const [viewportFitKey, setViewportFitKey] = useState(0);
  const [nodeSchemas, setNodeSchemas] = useState<Record<string, NodeSchema>>({});
  /** LoadAudio node id → probed channel count (drives per-channel canvas outlets). */
  const [loadAudioChannels, setLoadAudioChannels] = useState<Record<string, number>>({});
  /** LoadAudio node id → probed duration / sample rate for TrajectoryAuthor lock. */
  const [loadAudioTiming, setLoadAudioTiming] = useState<
    Record<string, { durationSec: number; sampleRate: number }>
  >({});
  /** Preview / SaveAudio node id → layout label from cache metrics (post-render). */
  const [channelLayouts, setChannelLayouts] = useState<Record<string, string>>({});
  const [loadError, setLoadError] = useState<string | null>(null);
  const clipboardRef = useRef<WorkflowClipboard | null>(null);
  const flowCenterRef = useRef(() => ({ x: 320, y: 200 }));
  const pendingSelectionRef = useRef<Set<string> | null>(null);
  const workflowRef = useRef(workflow);
  workflowRef.current = workflow;
  const pasteCountRef = useRef(0);
  const [nodeStatus, setNodeStatus] = useState<Record<string, NodeRenderStatus>>({});
  const [nodeIssues, setNodeIssues] = useState<Record<string, string>>({});
  const [failedNodeId, setFailedNodeId] = useState<string | null>(null);
  const [lastJob, setLastJob] = useState<JobState | null>(null);
  const [status, setStatus] = useState("Ready");
  const [running, setRunning] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [progress, setProgress] = useState<number | undefined>();
  const [currentNode, setCurrentNode] = useState<string | undefined>();
  const [renderMessage, setRenderMessage] = useState<string | undefined>();
  const [renderStartedAt, setRenderStartedAt] = useState<number | undefined>();
  const [lastProgressAt, setLastProgressAt] = useState<number | undefined>();
  const [renderTick, setRenderTick] = useState(() => Date.now());
  const activeExecutionRef = useRef<{ cancel: () => Promise<void> } | null>(null);
  const fastPathStopRef = useRef(false);
  const [modelBrowserOpen, setModelBrowserOpen] = useState(false);
  const [gatedAccessReason, setGatedAccessReason] = useState<string | null>(null);
  const [gatedAccessOpenKey, setGatedAccessOpenKey] = useState(0);
  const [gatedAccessModelId, setGatedAccessModelId] = useState<string | null>(null);
  const [gatedAccessBannerId, setGatedAccessBannerId] = useState<string | null>(null);
  const [modelBrowserLaunch, setModelBrowserLaunch] = useState<ModelBrowserLaunch | null>(null);
  const [modelPickTarget, setModelPickTarget] = useState<{ nodeId: string; widget: string } | null>(null);
  const [complianceOpen, setComplianceOpen] = useState(false);
  const [complianceWarnings, setComplianceWarnings] = useState(0);
  const [complianceFastPath, setComplianceFastPath] = useState(false);
  const [inferenceStubActive, setInferenceStubActive] = useState(false);
  const [activeInstalls, setActiveInstalls] = useState<Record<string, ActiveInstall>>({});
  const [settingsFocusInferenceNonce, setSettingsFocusInferenceNonce] = useState(0);
  const [forceRenderCoachNonce, setForceRenderCoachNonce] = useState(0);
  const [highlightRender, setHighlightRender] = useState(false);
  const [renderPreflight, setRenderPreflight] = useState<{
    mode: "block" | "warn";
    preflight: WorkflowPreflight;
    issues: WorkflowPreflightCheck[];
    fingerprint: string;
    resume: { targetNodeId?: string; renderAll: boolean; autoAudition: boolean };
  } | null>(null);
  const [forceRebuildNext, setForceRebuildNext] = useState(false);
  const [focusMode, setFocusMode] = useState(false);
  /** Lightweight React Flow dots grid — off by default; toggle with `g` (or `'`). */
  const [canvasGrid, setCanvasGrid] = useState(() => {
    try {
      return localStorage.getItem("groovy-canvas-grid") === "1";
    } catch {
      return false;
    }
  });
  /** Template picker: false = ISMIR demo set; true = studio dev mode (full featured list + nodes). */
  const [studioDevMode, setStudioDevMode] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [helperOpen, setHelperOpen] = useState(false);
  const [inspectorAbout, setInspectorAbout] = useState(false);
  const [inspectorApiStatus, setInspectorApiStatus] = useState(false);
  const [inspectorStudioSettings, setInspectorStudioSettings] = useState(false);
  const [inspectorTemplateLicenses, setInspectorTemplateLicenses] = useState(false);
  const [inspectorWide, setInspectorWide] = useState(false);
  /** Rubber-band select in progress — defer Inspector open/width so the canvas doesn't jump. */
  const [selectionBusy, setSelectionBusy] = useState(false);
  const wideAtSelectionStartRef = useRef(false);
  const openInspectorAfterSelectionRef = useRef(false);
  const [workflowBarOpen, setWorkflowBarOpen] = useState(true);
  const [generateOpenNonce, setGenerateOpenNonce] = useState(0);
  const [creativeSession, setCreativeSession] = useState<CreativeTabSession | null>(null);
  const [creativeSoftFitKey, setCreativeSoftFitKey] = useState(0);
  const [claudeAvailable, setClaudeAvailable] = useState(false);
  const creativeSessionRef = useRef<CreativeTabSession | null>(null);
  const creativePlanningRef = useRef(false);
  const [onboardingOpen, setOnboardingOpen] = useState(() => !isOnboardingComplete());
  const [dropHint, setDropHint] = useState(false);
  const [nodePicker, setNodePicker] = useState<{ x: number; y: number } | null>(null);
  const [nodeFinderOpen, setNodeFinderOpen] = useState(false);
  const [foundNodeId, setFoundNodeId] = useState<string | null>(null);
  const [transportWaveform, setTransportWaveform] = useState<number[]>([]);
  const [transportWaveformDuration, setTransportWaveformDuration] = useState(0);
  const [transportMidiRoll, setTransportMidiRoll] = useState<{
    duration: number;
    notes: { start: number; end: number; pitch: number; velocity: number; drum?: boolean }[];
    minPitch: number;
    maxPitch: number;
  } | null>(null);
  const [activeEdgeIds, setActiveEdgeIds] = useState<Set<string>>(new Set());
  /** Brief flash on SaveVideo→BatchPrompt PING when a batch pass completes. */
  const [pingFlashEdgeIds, setPingFlashEdgeIds] = useState<Set<string>>(new Set());
  const pingFlashTimerRef = useRef<number | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  /** Set synchronously before auditionNonce so play events highlight the right path. */
  const auditionTargetRef = useRef<string | null>(null);
  const [auditionNonce, setAuditionNonce] = useState(0);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [canvasCrashed, setCanvasCrashed] = useState(false);
  const [canvasCrashMessage, setCanvasCrashMessage] = useState<string | null>(null);

  const handleStudioSettingsChange = useCallback(
    (settings: import("./types").StudioSettings) => {
      setInferenceStubActive(settings.inference_stub_active);
    },
    [],
  );

  const beginGenerateTask = useCallback(() => {
    startActivationSession({ source: "generate" });
  }, []);

  const handlePlaybackStarted = useCallback(() => {
    const elapsedMs = finishActivationSession("playback_started", {
      preview_kind: "audio",
    });
    if (elapsedMs != null) {
      setStatus(`First audition ready in ${formatActivationDuration(elapsedMs)}`);
    }
  }, []);

  const handlePlaybackFailed = useCallback((reason: string) => {
    auditionTargetRef.current = null;
    setActiveEdgeIds(
      nextActiveEdgeIds({
        event: "playback_failed",
        workflow: workflowRef.current,
        targetNodeId: null,
      }),
    );
    if (!hasActiveActivationSession()) return;
    recordActivationMilestone("playback_failed", { reason });
    setStatus("Render complete — click Play now to audition");
  }, []);

  const reportInstallActivity = useCallback(
    (modelId: string, state: import("./types").ModelInstallState, modelName?: string) => {
      setActiveInstalls((prev) => {
        const existing = prev[modelId];
        const next: ActiveInstall = {
          modelId,
          name: modelName || existing?.name || modelId,
          state,
          updatedAt: Date.now(),
        };
        if (state.status === "ready" || state.status === "failed" || state.status === "cancelled") {
          const cleared = { ...prev };
          delete cleared[modelId];
          return cleared;
        }
        return { ...prev, [modelId]: next };
      });
    },
    [],
  );

  const openModelBrowser = useCallback((launch?: ModelBrowserLaunch | null) => {
    setModelBrowserLaunch(launch ?? null);
    setModelBrowserOpen(true);
  }, []);

  const onOscWidget = useCallback(
    (target: { node_id: string; param: string }, value: number) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        if (!prev.nodes.some((node) => node.id === target.node_id)) return prev;
        return {
          ...prev,
          nodes: prev.nodes.map((node) =>
            node.id === target.node_id
              ? { ...node, widgets: { ...node.widgets, [target.param]: value } }
              : node,
          ),
        };
      });
    },
    [setWorkflow],
  );

  useLiveIo({ enabled: true, onOscWidget });

  const downloadHint = useMemo(() => {
    const node = workflow?.nodes.find((item) => item.id === currentNode);
    const schema = node ? nodeSchemas[node.type] : undefined;
    return slowAiDownloadLabel({
      running,
      nodeType: node?.type,
      category: schema?.category,
      staleMs: lastProgressAt ? renderTick - lastProgressAt : 0,
    });
  }, [workflow, currentNode, nodeSchemas, running, lastProgressAt, renderTick]);

  const nodeCornerLabels = useMemo(() => {
    if (!workflow) return {} as Record<string, string>;
    const allIds = workflow.nodes.map((node) => node.id);
    if (running) {
      const labels: Record<string, string> = {};
      for (const node of workflow.nodes) {
        const isAi = isAiNodeType(node.type, nodeSchemas[node.type]?.category);
        const phase = aiNodePhaseLabel({
          isCurrent: node.id === currentNode,
          running,
          isAi,
          message: renderMessage,
          staleMs: lastProgressAt ? renderTick - lastProgressAt : 0,
        });
        if (phase) labels[node.id] = phase;
      }
      return labels;
    }
    if (lastJob?.status === "completed" && lastJob.node_timings_ms) {
      return nodeTimingPercents(lastJob.node_timings_ms, lastJob.total_ms, allIds);
    }
    return {};
  }, [
    workflow,
    nodeSchemas,
    running,
    currentNode,
    renderMessage,
    lastProgressAt,
    renderTick,
    lastJob,
  ]);

  const flowNodes = useMemo(() => {
    if (!workflow) return [];
    const nodes = workflowToFlowNodes(
      workflow,
      nodeStatus,
      lastJob?.outputs,
      nodeSchemas,
      nodeIssues,
      loadAudioChannels,
      channelLayouts,
    );
    return nodes.map((node) => {
      if (node.type !== "groovy") return node;
      const cornerLabel = nodeCornerLabels[node.id];
      const activityLabel =
        node.id === currentNode && downloadHint ? downloadHint : undefined;
      if (!cornerLabel && !activityLabel) return node;
      return {
        ...node,
        data: {
          ...node.data,
          ...(cornerLabel ? { cornerLabel } : {}),
          ...(activityLabel ? { activityLabel } : {}),
        },
      };
    });
  }, [
    workflow,
    nodeStatus,
    lastJob?.outputs,
    nodeSchemas,
    nodeIssues,
    loadAudioChannels,
    channelLayouts,
    currentNode,
    downloadHint,
    nodeCornerLabels,
  ]);

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setRenderTick(Date.now()), 500);
    return () => window.clearInterval(timer);
  }, [running]);
  const flowEdges = useMemo(
    () => (workflow ? workflowToFlowEdges(workflow, activeEdgeIds, pingFlashEdgeIds) : []),
    [workflow, activeEdgeIds, pingFlashEdgeIds],
  );
  const flowNodeSyncKey = useMemo(() => flowNodesSyncKey(flowNodes), [flowNodes]);
  const [nodes, setNodes, applyNodeChanges] = useNodesState<Node>([]);

  const creativeGhosts = useMemo(() => {
    if (!workflow || !creativeSession || creativeSession.planning) {
      return { nodes: [] as Node<GroovyNodeData>[], edges: [] as import("@xyflow/react").Edge[] };
    }
    if (creativeSession.cursor >= creativeSession.steps.length) {
      return { nodes: [] as Node<GroovyNodeData>[], edges: [] as import("@xyflow/react").Edge[] };
    }
    // Placement always grows from the first signal node (not selection).
    return projectCreativeGhosts(creativeSession, workflow, nodeSchemas);
  }, [workflow, creativeSession, nodeSchemas]);

  useEffect(() => {
    if (!creativeSession || creativeSession.planning) return;
    // Debounced soft zoom when the plan appears or a hop is approved.
    const timer = window.setTimeout(() => {
      setCreativeSoftFitKey((key) => key + 1);
    }, 80);
    return () => window.clearTimeout(timer);
  }, [creativeSession?.planning, creativeSession?.cursor, creativeSession?.steps.length]);

  const displayEdges = useMemo(
    () => [
      ...flowEdges.map((edge) => ({ ...edge, selected: edge.id === selectedEdgeId })),
      ...creativeGhosts.edges,
    ],
    [flowEdges, selectedEdgeId, creativeGhosts.edges],
  );

  const displayNodes = useMemo(() => {
    let merged = mergeFlowNodes(nodes, flowNodes);
    const pending = pendingSelectionRef.current;
    if (pending) {
      merged = merged.map((node) => ({ ...node, selected: pending.has(node.id) }));
    }
    if (foundNodeId) {
      merged = merged.map((node) =>
        node.id === foundNodeId
          ? {
              ...node,
              selected: true,
              data: { ...(node.data as object), found: true },
            }
          : node,
      );
    }
    if (creativeGhosts.nodes.length) {
      merged = [...merged, ...creativeGhosts.nodes];
    }
    return merged;
  }, [nodes, flowNodes, flowNodeSyncKey, foundNodeId, creativeGhosts.nodes]);

  const loadTemplate = useCallback(
    async (templateId: string) => {
      setStatus("Loading template…");
      setLastJob(null);
      setNodeStatus({});
      setComplianceFastPath(false);
      clipboardRef.current = null;
      pasteCountRef.current = 0;
      // Always DAG-layout templates — authored positions often look fine with
      // underestimated footprints but TrajectoryMonitor / Note chrome overlaps.
      // Trust authored template positions. Wide Note footprints often false-trigger
      // ensureNoOverlappingNodes → full DAG relayout and wipe curated layouts.
      // Users can still ⌘⇧A to auto-arrange if something truly stacks.
      const data = await fetchTemplate(templateId);
      resetHistory(normalizeLoadedWorkflow(data));
      setActiveTemplateId(templateId);
      setViewportFitKey((key) => key + 1);
      setLoadError(null);
      try {
        const missing = await findMissingWorkflowModels(data);
        const gatedId = firstGatedModelId(data);
        if (gatedId) {
          const settings = await fetchStudioSettings().catch(() => null);
          const gatedMissing = missing.some((entry) => entry.modelId === gatedId);
          const needsToken = !settings?.hf_token_set;
          if (gatedMissing || needsToken) {
            const nodeId = nodeIdForGatedModel(data, gatedId);
            if (nodeId) pendingSelectionRef.current = new Set([nodeId]);
            setSelectedEdgeId(null);
            setGatedAccessReason(null);
            setGatedAccessOpenKey((key) => key + 1);
            setGatedAccessModelId(gatedId);
            setGatedAccessBannerId(gatedId);
            openInspector();
            setStatus(`Set up Hugging Face access for ${gatedAccessFor(gatedId)?.name ?? gatedId}`);
            return;
          }
        }
        setGatedAccessReason(null);
        setGatedAccessModelId(null);
        setGatedAccessBannerId(null);
        if (missing.length > 0) {
          const label = missing.map((entry) => entry.name || entry.modelId).join(", ");
          setStatus(`Install required: ${label} — Cmd+K to open Model Browser`);
        } else {
          setStatus("Ready");
        }
      } catch {
        setStatus("Ready");
      }
    },
    [resetHistory],
  );

  useEffect(() => {
    if (!workflow) {
      setNodeIssues({});
      return;
    }
    fetchWorkflowValidation(workflow)
      .then((result) => setNodeIssues(nodeIssuesFromValidation(workflow, result)))
      .catch(() => setNodeIssues({}));
  }, [workflow]);

  const loadAudioPathKey = useMemo(() => {
    if (!workflow) return "";
    return workflow.nodes
      .filter((node) => node.type === "LoadAudio")
      .map((node) => {
        const path = typeof node.widgets.path === "string" ? node.widgets.path.trim() : "";
        return `${node.id}=${path}`;
      })
      .sort()
      .join("|");
  }, [workflow]);

  const trajectoryAudioLockKey = useMemo(() => {
    if (!workflow) return "";
    return workflow.nodes
      .filter((node) => node.type === "TrajectoryAuthor")
      .map((node) => {
        const load = findUpstreamLoadAudio(workflow, node.id);
        const timing = load ? loadAudioTiming[load.id] : undefined;
        return `${node.id}:${load?.id ?? ""}:${timing?.durationSec ?? 0}:${timing?.sampleRate ?? 0}`;
      })
      .sort()
      .join("|");
  }, [workflow, loadAudioTiming]);

  useEffect(() => {
    if (!workflow) {
      setLoadAudioChannels({});
      setLoadAudioTiming({});
      return;
    }
    const loadNodes = workflow.nodes.filter((node) => node.type === "LoadAudio");
    if (loadNodes.length === 0) {
      setLoadAudioChannels({});
      setLoadAudioTiming({});
      return;
    }

    let cancelled = false;
    const targets = loadNodes.map((node) => ({
      id: node.id,
      path: typeof node.widgets.path === "string" ? node.widgets.path.trim() : "",
    }));

    Promise.all(
      targets.map(async ({ id, path }) => {
        if (!path) {
          return [id, { channels: 1, durationSec: 0, sampleRate: 48000 }] as const;
        }
        const { meta } = await fetchAudioFileMeta(path);
        const channels = Number(meta?.channels);
        const durationSec = Number(meta?.duration_seconds);
        const sampleRate = Number(meta?.sample_rate);
        return [
          id,
          {
            channels: Number.isFinite(channels) && channels > 0 ? channels : 1,
            durationSec: Number.isFinite(durationSec) && durationSec > 0 ? durationSec : 0,
            sampleRate: Number.isFinite(sampleRate) && sampleRate > 0 ? sampleRate : 48000,
          },
        ] as const;
      }),
    )
      .then((entries) => {
        if (cancelled) return;
        const nextChannels: Record<string, number> = {};
        const nextTiming: Record<string, { durationSec: number; sampleRate: number }> = {};
        for (const [id, probe] of entries) {
          nextChannels[id] = probe.channels;
          if (probe.durationSec > 0) {
            nextTiming[id] = { durationSec: probe.durationSec, sampleRate: probe.sampleRate };
          }
        }
        setLoadAudioChannels(nextChannels);
        setLoadAudioTiming(nextTiming);
      })
      .catch(() => {
        if (!cancelled) {
          setLoadAudioChannels({});
          setLoadAudioTiming({});
        }
      });

    return () => {
      cancelled = true;
    };
  }, [workflow, loadAudioPathKey]);

  /** Lock TrajectoryAuthor duration_sec / sample_rate to wired LoadAudio length. */
  useEffect(() => {
    if (!workflow || Object.keys(loadAudioTiming).length === 0) return;
    setWorkflow((prev) => {
      if (!prev) return prev;
      let changed = false;
      const nodes = prev.nodes.map((node) => {
        if (node.type !== "TrajectoryAuthor") return node;
        const hasAudioWire = prev.links.some(
          (link) => link.to[0] === node.id && (link.type === "AUDIO" || link.type === "STEMS"),
        );
        if (!hasAudioWire) return node;
        const load = findUpstreamLoadAudio(prev, node.id);
        if (!load) return node;
        const timing = loadAudioTiming[load.id];
        if (!timing || timing.durationSec <= 0) return node;
        const curDur = Number(node.widgets.duration_sec ?? 0);
        const curSr = Number(node.widgets.sample_rate ?? 0);
        const durClose = Math.abs(curDur - timing.durationSec) < 1e-3;
        const srClose = Math.abs(curSr - timing.sampleRate) < 0.5;
        if (durClose && srClose) return node;
        changed = true;
        const nextWidgets: Record<string, unknown> = {
          ...node.widgets,
          duration_sec: timing.durationSec,
          sample_rate: timing.sampleRate,
        };
        const scaled = rescalePointsWidgetJson(node.widgets.points, timing.durationSec);
        if (scaled) nextWidgets.points = scaled;
        return { ...node, widgets: nextWidgets };
      });
      return changed ? { ...prev, nodes } : prev;
    });
  }, [loadAudioTiming, trajectoryAudioLockKey, setWorkflow]);

  useEffect(() => {
    if (!workflow || !lastJob?.outputs) {
      setChannelLayouts({});
      return;
    }
    const ioNodes = workflow.nodes.filter((node) => {
      const listen = resolveNodeListenOutput(workflow, node.id, lastJob.outputs);
      return Boolean(
        previewCacheId(listen) ?? previewCacheId(lastJob.outputs?.[node.id]),
      );
    });
    if (ioNodes.length === 0) {
      setChannelLayouts({});
      return;
    }

    let cancelled = false;
    Promise.all(
      ioNodes.map(async (node) => {
        const listen = resolveNodeListenOutput(workflow, node.id, lastJob.outputs);
        const cacheId = previewCacheId(listen) ?? previewCacheId(lastJob.outputs?.[node.id]);
        if (!cacheId) return null;
        try {
          const metrics = await fetchCacheMetrics(cacheId);
          const layout =
            typeof metrics.channel_layout === "string" && metrics.channel_layout.trim()
              ? metrics.channel_layout.trim()
              : metrics.channels > 0
                ? `${metrics.channels} ch`
                : null;
          return layout ? ([node.id, layout] as const) : null;
        } catch {
          return null;
        }
      }),
    ).then((entries) => {
      if (cancelled) return;
      const next: Record<string, string> = {};
      for (const entry of entries) {
        if (entry) next[entry[0]] = entry[1];
      }
      setChannelLayouts(next);
    });

    return () => {
      cancelled = true;
    };
  }, [workflow, lastJob?.outputs, lastJob?.status]);

  useEffect(() => {
    fetchAllNodeSchemas()
      .then((schemas) => {
        setNodeSchemas(schemas);
        setApiOnline(true);
      })
      .catch(() => {
        setNodeSchemas({});
        setApiOnline(false);
      });
    listTemplates()
      .then(setTemplates)
      .catch(() => setTemplates([]));
    fetchStudioSettings()
      .then((settings) => {
        setInferenceStubActive(settings.inference_stub_active);
        setClaudeAvailable(CLAUDE_UX_ENABLED && Boolean(settings.anthropic_api_key_set));
      })
      .catch(() => {
        setInferenceStubActive(false);
        setClaudeAvailable(false);
      });
  }, []);

  useEffect(() => {
    creativeSessionRef.current = creativeSession;
  }, [creativeSession]);

  useEffect(() => {
    let cancelled = false;
    const ping = () => {
      fetch(`${API}/api/health`)
        .then(async (res) => {
          if (cancelled) return;
          const online = res.ok;
          setApiOnline(online);
          if (online) {
            try {
              const schemas = await fetchAllNodeSchemas();
              if (!cancelled) setNodeSchemas(schemas);
            } catch {
              /* keep prior schemas */
            }
          }
        })
        .catch(() => {
          if (!cancelled) setApiOnline(false);
        });
    };
    ping();
    const timer = window.setInterval(ping, 15_000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    setNodes((current) => {
      let merged = mergeFlowNodes(current, flowNodes);
      const pending = pendingSelectionRef.current;
      if (pending) {
        pendingSelectionRef.current = null;
        merged = merged.map((node) => ({ ...node, selected: pending.has(node.id) }));
      }
      return merged;
    });
  }, [flowNodeSyncKey, flowNodes, setNodes]);

  const onNodesChange = useCallback(
    (changes: NodeChange[]) => {
      const removedIds = changes
        .filter((change): change is NodeChange & { type: "remove"; id: string } => change.type === "remove")
        .map((change) => change.id);
      if (removedIds.length > 0) {
        setWorkflow((prev) => {
          if (!prev) return prev;
          return removeNodesFromWorkflow(prev, new Set(removedIds));
        });
        setLastJob(null);
        setNodeStatus((prev) => {
          const next = { ...prev };
          for (const id of removedIds) delete next[id];
          return next;
        });
      }
      applyNodeChanges(changes);
    },
    [applyNodeChanges, setWorkflow],
  );

  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) => {
      const removedIds = changes
        .filter((change): change is EdgeChange & { type: "remove"; id: string } => change.type === "remove")
        .map((change) => change.id);
      const selectedIds = changes
        .filter(
          (change): change is EdgeChange & { type: "select"; id: string; selected: boolean } =>
            change.type === "select" && change.selected,
        )
        .map((change) => change.id);
      if (removedIds.length > 0) {
        setSelectedEdgeId((prev) => (prev && removedIds.includes(prev) ? null : prev));
        setWorkflow((prev) => {
          if (!prev) return prev;
          return removeLinks(prev, new Set(removedIds));
        });
        setLastJob(null);
        return;
      }
      if (selectedIds.length > 0) {
        // Ignore edge select events when nodes are already selected (marquee overlap).
        setNodes((current) => {
          if (current.some((node) => node.selected)) {
            return current;
          }
          setSelectedEdgeId(selectedIds[0] ?? null);
          return current.map((node) => ({ ...node, selected: false }));
        });
      }
    },
    [setWorkflow, setNodes],
  );

  const selectedNodeIds = useMemo(
    () => nodes.filter((node) => node.selected).map((node) => node.id),
    [nodes],
  );
  const selectedNodeId = selectedNodeIds[0] ?? null;

  useEffect(() => {
    if (!foundNodeId) return;
    const timer = window.setTimeout(() => setFoundNodeId(null), 2200);
    return () => window.clearTimeout(timer);
  }, [foundNodeId]);

  const openInspector = useCallback(() => {
    if (!focusMode) setHelperOpen(true);
  }, [focusMode]);

  const selectionKey = `${selectedEdgeId ?? ""}|${selectedNodeIds.join(",")}`;
  const aboutOpenedAtSelectionRef = useRef(selectionKey);

  const openAbout = useCallback(() => {
    if (focusMode) return;
    aboutOpenedAtSelectionRef.current = selectionKey;
    setInspectorApiStatus(false);
    setInspectorStudioSettings(false);
    setInspectorTemplateLicenses(false);
    setInspectorAbout(true);
    setHelperOpen(true);
  }, [focusMode, selectionKey]);

  const openApiStatus = useCallback(() => {
    if (focusMode) return;
    aboutOpenedAtSelectionRef.current = selectionKey;
    setInspectorAbout(false);
    setInspectorStudioSettings(false);
    setInspectorTemplateLicenses(false);
    setInspectorApiStatus(true);
    setHelperOpen(true);
  }, [focusMode, selectionKey]);

  const openStudioSettings = useCallback((opts?: { focusInference?: boolean }) => {
    if (focusMode) return;
    aboutOpenedAtSelectionRef.current = selectionKey;
    setInspectorAbout(false);
    setInspectorApiStatus(false);
    setInspectorTemplateLicenses(false);
    setInspectorStudioSettings(true);
    setHelperOpen(true);
    if (opts?.focusInference) {
      setSettingsFocusInferenceNonce((n) => n + 1);
    }
  }, [focusMode, selectionKey]);

  const openTemplateLicenses = useCallback(() => {
    if (focusMode) return;
    aboutOpenedAtSelectionRef.current = selectionKey;
    setInspectorAbout(false);
    setInspectorApiStatus(false);
    setInspectorStudioSettings(false);
    setInspectorTemplateLicenses(true);
    setHelperOpen(true);
  }, [focusMode, selectionKey]);

  // Leave About / API status / Studio settings / Template licenses only when canvas selection changes after opening.
  useEffect(() => {
    if (
      !inspectorAbout &&
      !inspectorApiStatus &&
      !inspectorStudioSettings &&
      !inspectorTemplateLicenses
    ) {
      return;
    }
    if (selectionKey === aboutOpenedAtSelectionRef.current) return;
    setInspectorAbout(false);
    setInspectorApiStatus(false);
    setInspectorStudioSettings(false);
    setInspectorTemplateLicenses(false);
  }, [
    selectionKey,
    inspectorAbout,
    inspectorApiStatus,
    inspectorStudioSettings,
    inspectorTemplateLicenses,
  ]);

  const registerFlowCenter = useCallback((getter: () => { x: number; y: number }) => {
    flowCenterRef.current = getter;
  }, []);

  useEffect(() => {
    // Rubber-band / node select clears wire selection. Skip this tick when the
    // user just clicked an edge (nodes are deselected in the same React cycle).
    // During marquee, defer open until selection ends so flex width doesn't
    // shift the canvas under the drag.
    if (selectedNodeIds.length > 0 && !selectedEdgeId) {
      if (selectionBusy) {
        openInspectorAfterSelectionRef.current = true;
        return;
      }
      openInspector();
    }
  }, [selectedNodeIds, selectedEdgeId, openInspector, selectionBusy]);

  useEffect(() => {
    if (selectedEdgeId) openInspector();
  }, [selectedEdgeId, openInspector]);

  const updateLinkColor = useCallback(
    (linkId: string, color: string | null) => {
      setWorkflow((prev) => (prev ? setLinkColor(prev, linkId, color) : prev));
    },
    [setWorkflow],
  );

  const updateWidget = useCallback(
    (nodeId: string, name: string, value: unknown) => {
      const displayOnly =
        name === "preview_width" || name === "preview_height";
      setWorkflow((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          nodes: prev.nodes.map((node) => {
            if (node.id !== nodeId) return node;
            if (
              (node.type === "PreviewVideo" || node.type === "PreviewImage") &&
              (name === "preview_width" || name === "preview_height")
            ) {
              const aspect =
                node.type === "PreviewImage"
                  ? (previewImageAspect(lastJob?.outputs?.[nodeId]) ?? 1)
                  : (previewVideoAspect(lastJob?.outputs?.[nodeId]) ?? 16 / 9);
              const locked =
                node.type === "PreviewImage"
                  ? lockPreviewImageSize(name, Number(value), aspect)
                  : lockPreviewVideoSize(name, Number(value), aspect);
              return { ...node, widgets: { ...node.widgets, ...locked } };
            }
            return { ...node, widgets: { ...node.widgets, [name]: value } };
          }),
        };
      });
      if (!displayOnly) {
        setNodeStatus((prev) => ({ ...prev, [nodeId]: "stale" }));
      }
    },
    [lastJob?.outputs, setWorkflow],
  );

  const patchPreviewVideoSize = useCallback(
    (nodeId: string, width: number, height: number) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          nodes: prev.nodes.map((node) =>
            node.id === nodeId
              ? {
                  ...node,
                  widgets: {
                    ...node.widgets,
                    preview_width: width,
                    preview_height: height,
                  },
                }
              : node,
          ),
        };
      });
    },
    [setWorkflow],
  );

  const patchPreviewVideoClipIndex = useCallback(
    (nodeId: string, index: number) => {
      setWorkflow((prev) => (prev ? setPreviewVideoClipIndex(prev, nodeId, index) : prev));
    },
    [setWorkflow],
  );

  const previewVideoSizeApi = useMemo(
    () => ({ patchSize: patchPreviewVideoSize, setClipIndex: patchPreviewVideoClipIndex }),
    [patchPreviewVideoClipIndex, patchPreviewVideoSize],
  );

  const patchTrajectoryAuthor = useCallback(
    (authorNodeId: string, patch: Record<string, number | string>) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          nodes: prev.nodes.map((node) =>
            node.id === authorNodeId
              ? { ...node, widgets: { ...node.widgets, ...patch } }
              : node,
          ),
        };
      });
      setNodeStatus((prev) => {
        const next = { ...prev, [authorNodeId]: "stale" as const };
        // Mark TRAJECTORY consumers stale so canvas shows dirty until re-render.
        return next;
      });
    },
    [setWorkflow],
  );

  const trajectoryEditApi = useMemo(
    () => ({ patchAuthor: patchTrajectoryAuthor }),
    [patchTrajectoryAuthor],
  );

  const disconnectPortCb = useCallback(
    (nodeId: string, direction: "in" | "out", slot: number) => {
      setWorkflow((prev) => (prev ? disconnectPort(prev, nodeId, direction, slot) : prev));
      setLastJob(null);
    },
    [setWorkflow],
  );

  const deleteSelectedLink = useCallback(
    (linkId: string) => {
      setWorkflow((prev) => (prev ? removeLinks(prev, new Set([linkId])) : prev));
      setSelectedEdgeId((prev) => (prev === linkId ? null : prev));
      setLastJob(null);
    },
    [setWorkflow],
  );

  const onNodeDragStop = useCallback(
    (_: unknown, node: Node) => {
      const position = canvasGrid ? snapFlowPosition(node.position) : node.position;
      const snapped = position.x === node.position.x && position.y === node.position.y
        ? node
        : { ...node, position };
      if (snapped !== node) {
        setNodes((current) =>
          current.map((entry) => (entry.id === snapped.id ? { ...entry, position } : entry)),
        );
      }
      setWorkflow((prev) => {
        if (!prev) return prev;
        return syncPositions(prev, [snapped]);
      });
    },
    [setWorkflow, setNodes, canvasGrid],
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      if (!connection.source || !connection.target) return;
      setWorkflow((prev) => {
        if (!prev) return prev;
        return connectNodes(prev, connection, nodeSchemas);
      });
      setLastJob(null);
    },
    [setWorkflow, nodeSchemas],
  );

  const runRender = useCallback(
    async (
      targetNodeId?: string,
      renderAll = false,
      autoAudition = false,
      options?: { skipPreflight?: boolean },
    ) => {
      if (!workflow) return false;
      const singleTarget = targetNodeId ?? resolveTargetNode(workflow, selectedNodeId);
      let targets = withAuthenticityRenderTargets(
        workflow,
        renderAll ? resolveRenderAllTargets(workflow) : singleTarget ? [singleTarget] : [],
      );
      if (!targets.length) {
        setStatus("No render target — add nodes to the canvas");
        return false;
      }
      setRunning(true);
      setCancelling(false);
      setStatus("Rendering…");
      setProgress(0);
      setCurrentNode(undefined);
      setRenderMessage(undefined);
      const startedAt = Date.now();
      setRenderStartedAt(startedAt);
      setLastProgressAt(startedAt);
      setFailedNodeId(null);
      setNodeStatus((prev) => {
        const next = { ...prev };
        for (const node of workflow.nodes) {
          next[node.id] = "stale";
        }
        return next;
      });

      try {
        const missing = await findMissingWorkflowModels(workflow);
        if (missing.length > 0) {
          const gatedMissing = missing.find((entry) => gatedAccessFor(entry.modelId));
          if (gatedMissing) {
            const nodeId = nodeIdForGatedModel(workflow, gatedMissing.modelId);
            if (nodeId) {
              setNodes((current) =>
                current.map((node) => ({ ...node, selected: node.id === nodeId })),
              );
            }
            setSelectedEdgeId(null);
            setGatedAccessReason("Accept the Hugging Face agreement, then install this model.");
            setGatedAccessOpenKey((key) => key + 1);
            setGatedAccessModelId(gatedMissing.modelId);
            setGatedAccessBannerId(gatedMissing.modelId);
            openInspector();
            setStatus(`Set up Hugging Face access for ${gatedMissing.name || gatedMissing.modelId}`);
            setRunning(false);
            return false;
          }
          const label = missing.map((entry) => entry.name || entry.modelId).join(", ");
          const needsFamilyRuntime = missing.some((entry) => entry.reason === "runtime_missing");
          const needsInferenceSetup = missing.some((entry) => entry.reason === "inference_not_ready");
          setStatus(
            needsFamilyRuntime
              ? `Install AI runtime for ${label} — Model Browser (Cmd+K)`
              : needsInferenceSetup
                ? `Inference setup required: ${label} — Model Browser (Cmd+K)`
                : `Install required: ${label} — use Model Browser (Cmd+K)`,
          );
          openModelBrowser({
            mode: "search",
            requiredModelIds: missing.map((entry) => entry.modelId),
          });
          setRunning(false);
          return false;
        }

        const gatedId = firstGatedModelId(workflow);
        if (gatedId && !inferenceStubActive) {
          const settings = await fetchStudioSettings().catch(() => null);
          let acknowledged = false;
          try {
            acknowledged = localStorage.getItem(gatedAccessAckKey(gatedId)) === "1";
          } catch {
            acknowledged = false;
          }
          if (!settings?.hf_token_set || !acknowledged) {
            const nodeId = nodeIdForGatedModel(workflow, gatedId);
            if (nodeId) {
              setNodes((current) =>
                current.map((node) => ({ ...node, selected: node.id === nodeId })),
              );
            }
            setSelectedEdgeId(null);
            setGatedAccessReason(
              settings?.hf_token_set
                ? "Accept the Hugging Face agreement before the first Render."
                : "Save a Hugging Face token from the account that accepted the agreement.",
            );
            setGatedAccessOpenKey((key) => key + 1);
            setGatedAccessModelId(gatedId);
            setGatedAccessBannerId(gatedId);
            openInspector();
            setStatus(`Set up Hugging Face access for ${gatedAccessFor(gatedId)?.name ?? gatedId}`);
            setRunning(false);
            return false;
          }
        }

        if (!options?.skipPreflight && !inferenceStubActive) {
          try {
            const preflight = await fetchWorkflowPreflight(workflow);
            const fingerprint = workflowPreflightFingerprint(workflow, preflight);
            let warnedFingerprint: string | null = null;
            try {
              warnedFingerprint = sessionStorage.getItem(preflightContinueSessionKey(fingerprint));
            } catch {
              warnedFingerprint = null;
            }
            const decision = decideRenderPreflight(preflight, {
              fingerprint,
              warnedFingerprint,
            });
            if (decision.action === "block" || decision.action === "warn") {
              setRenderPreflight({
                mode: decision.action,
                preflight: decision.preflight,
                issues: decision.action === "block" ? decision.errors : decision.warnings,
                fingerprint,
                resume: { targetNodeId, renderAll, autoAudition },
              });
              setStatus(
                decision.action === "block"
                  ? "Render blocked — fix preflight issues first"
                  : "Heavy template — confirm machine preflight",
              );
              setRunning(false);
              return false;
            }
          } catch {
            // Preflight is advisory for light paths; continue if the endpoint fails.
          }
        }

        setStatus("Rendering…");
        let lastRunningNode: string | undefined;
        const forceRebuild = forceRebuildNext;
        if (forceRebuild) setForceRebuildNext(false);

        const batchNodeId = findPromptBatchDriver(workflow);
        const batchNode = batchNodeId
          ? workflow.nodes.find((node) => node.id === batchNodeId)
          : undefined;
        const batchPrompts = batchNode ? parseBatchPrompts(batchNode.widgets.prompts) : [];
        const saveVideoId = workflow.nodes.find((node) => node.type === "SaveVideo")?.id;
        const runPromptBatch =
          Boolean(batchNodeId) &&
          batchPrompts.length > 0 &&
          (renderAll ||
            targets.some((id) => {
              const node = workflow.nodes.find((item) => item.id === id);
              return id === batchNodeId || node?.type === "SaveVideo";
            }));
        // Always execute SaveVideo on each prompt pass (PING wire is not a dataflow dep).
        if (runPromptBatch && saveVideoId) {
          targets = [...new Set([...targets, saveVideoId])];
        }

        const onProgress = (update: {
          current_node?: string;
          message?: string;
          progress?: number;
        }) => {
          setLastProgressAt(Date.now());
          if (update.current_node) {
            const previousRunning = lastRunningNode;
            lastRunningNode = update.current_node;
            setCurrentNode(update.current_node);
            setNodeStatus((prev) =>
              nodeStatusOnProgress(prev, update.current_node!, previousRunning),
            );
          }
          if (update.message) {
            setRenderMessage(update.message);
          }
          if (update.progress != null) {
            setProgress(update.progress);
          }
        };

        let working = workflow;
        let job: JobState;
        let batchCompleted = 0;

        if (runPromptBatch && batchNodeId) {
          job = { status: "failed", outputs: {}, error: "Prompt batch did not run" };
          const playlistPreviewIds = saveVideoId
            ? previewVideoIdsForSaveVideo(working, saveVideoId)
            : [];
          if (playlistPreviewIds.length) {
            working = setPreviewVideoClips(working, playlistPreviewIds, [], 0);
            setWorkflow(working);
          }
          for (let index = 0; index < batchPrompts.length; index += 1) {
            working = patchBatchPromptPass(working, batchNodeId, {
              index,
              led: "processing",
              saveNodeId: saveVideoId,
            });
            setWorkflow(working);
            setStatus(`Prompt batch ${index + 1}/${batchPrompts.length}…`);
            setProgress(index / batchPrompts.length);
            const execution = await executeWorkflow(
              working,
              targets,
              onProgress,
              { forceRebuild: forceRebuild || index > 0 },
            );
            activeExecutionRef.current = execution;
            job = await execution.promise;
            activeExecutionRef.current = null;
            setLastJob(job);
            if (job.status !== "completed") {
              working = patchBatchPromptPass(working, batchNodeId, {
                index,
                led: "warning",
                saveNodeId: saveVideoId,
              });
              setWorkflow(working);
              break;
            }
            batchCompleted += 1;
            const savedPath = saveVideoId
              ? savedFilePath(job.outputs?.[saveVideoId])
              : null;
            if (savedPath && playlistPreviewIds.length) {
              const audioCacheId =
                playlistPreviewIds
                  .map((id) => resolveNodeListenId(working, id, job.outputs))
                  .find((id): id is string => Boolean(id)) ?? undefined;
              working = appendPreviewVideoClip(
                working,
                playlistPreviewIds,
                {
                  path: savedPath,
                  label: previewClipLabelForPrompt(index, batchPrompts[index] ?? ""),
                  ...(audioCacheId ? { audio_cache_id: audioCacheId } : {}),
                },
                { select: true },
              );
              setWorkflow(working);
            }
            // Explicit PING wire activity: light SaveVideo.done → BatchPrompt.advance.
            const pingIds = pingLinkIdsForBatch(working, batchNodeId);
            if (pingIds.length) {
              if (pingFlashTimerRef.current != null) {
                window.clearTimeout(pingFlashTimerRef.current);
              }
              setPingFlashEdgeIds(new Set(pingIds));
              pingFlashTimerRef.current = window.setTimeout(() => {
                setPingFlashEdgeIds(new Set());
                pingFlashTimerRef.current = null;
              }, 1100);
            }
          }
          if (job.status === "completed") {
            working = patchBatchPromptPass(working, batchNodeId, {
              index: Math.max(0, batchPrompts.length - 1),
              led: "done",
              saveNodeId: saveVideoId,
            });
            setWorkflow(working);
          }
        } else {
          const execution = await executeWorkflow(
            working,
            targets,
            onProgress,
            { forceRebuild },
          );
          activeExecutionRef.current = execution;
          job = await execution.promise;
          activeExecutionRef.current = null;
          setLastJob(job);
        }

        if (job.status === "completed") {
          setFailedNodeId(null);
          const outputs = job.outputs ?? {};
          // Lock PreviewVideo / PreviewImage canvas size to source aspect once dims are known.
          // Non-batch renders reset the playlist to the live take (batch builds its own list).
          setWorkflow((prev) => {
            if (!prev) return prev;
            let changed = false;
            const nodes = prev.nodes.map((node) => {
              if (node.type !== "PreviewVideo" && node.type !== "PreviewImage") return node;
              let next = node;
              if (node.type === "PreviewVideo" && !runPromptBatch) {
                const live = previewVideoPath(outputs[node.id]);
                if (live) {
                  next = {
                    ...next,
                    widgets: {
                      ...next.widgets,
                      preview_clips: [{ path: live, label: "Live" }],
                      preview_clip_index: 0,
                    },
                  };
                  changed = true;
                }
              }
              const aspect =
                next.type === "PreviewImage"
                  ? previewImageAspect(outputs[next.id])
                  : previewVideoAspect(outputs[next.id]);
              if (!aspect) return next;
              const baseW = Number(next.widgets.preview_width) || 240;
              const locked =
                next.type === "PreviewImage"
                  ? lockPreviewImageSize("preview_width", baseW, aspect)
                  : lockPreviewVideoSize("preview_width", baseW, aspect);
              if (
                Number(next.widgets.preview_width) === locked.preview_width &&
                Number(next.widgets.preview_height) === locked.preview_height
              ) {
                return next;
              }
              changed = true;
              return { ...next, widgets: { ...next.widgets, ...locked } };
            });
            return changed ? { ...prev, nodes } : prev;
          });
          setNodeStatus((prev) => ({ ...prev, ...cachedStatusFromOutputs(working, outputs) }));
          let auditionNodeId: string | null = null;
          const videoPreviewId = preferredVideoPreviewNodeId(working, outputs);
          if (autoAudition) {
            recordActivationMilestone("render_completed");
            // Prefer muxed VIDEO preview selection when present (A/V in Node Helper).
            auditionNodeId = preferredAuditionNodeId(working, outputs);
            const selectId = videoPreviewId ?? auditionNodeId;
            if (selectId) {
              setNodes((current) =>
                current.map((node) => ({
                  ...node,
                  selected: node.id === selectId,
                })),
              );
            }
            // Prefer PreviewVideo selection (on-node video); transport auditions its muxed PCM.
            const playId =
              videoPreviewId && resolveNodeListenId(working, videoPreviewId, outputs)
                ? videoPreviewId
                : auditionNodeId;
            if (playId) {
              // Edges animate only after the audio element fires `play` (not eagerly).
              auditionTargetRef.current = playId;
              recordActivationMilestone("playback_requested", {
                preview_node_id: playId,
              });
              setAuditionNonce((nonce) => nonce + 1);
            } else if (videoPreviewId) {
              auditionTargetRef.current = null;
              recordActivationMilestone("playback_requested", {
                preview_node_id: videoPreviewId,
              });
            } else {
              finishActivationSession("failed", {
                reason: "preview_not_listenable",
              });
            }
          } else {
            recordActivationMilestone("render_completed");
          }
          const savedOutput = targets
            .map((nodeId) => {
              const node = working.nodes.find((n) => n.id === nodeId);
              return node?.type === "SaveAudio" ||
                node?.type === "SaveVideo" ||
                node?.type === "SaveImage" ||
                node?.type === "SaveMidi"
                ? outputs[nodeId]
                : undefined;
            })
            .find(Boolean);
          const saved = savedFilePath(savedOutput);
          const provenance = savedProvenancePath(savedOutput);
          const savedKind = targets
            .map((nodeId) => working.nodes.find((n) => n.id === nodeId)?.type)
            .find(
              (type) =>
                type === "SaveVideo" ||
                type === "SaveImage" ||
                type === "SaveMidi" ||
                type === "SaveAudio",
            );
          setStatus(
            runPromptBatch
              ? `Prompt batch done — ${batchCompleted}/${batchPrompts.length} saved`
              : saved && provenance
                ? savedKind === "SaveImage"
                  ? `Saved image + provenance: ${saved}`
                  : savedKind === "SaveVideo"
                    ? `Saved video + provenance: ${saved}`
                    : savedKind === "SaveMidi"
                      ? `Saved MIDI + provenance: ${saved}`
                      : `Saved audio + provenance: ${saved}`
                : saved
                  ? savedKind === "SaveVideo"
                    ? `Saved video to ${saved}`
                    : savedKind === "SaveImage"
                      ? `Saved image to ${saved}`
                      : savedKind === "SaveMidi"
                        ? `Saved MIDI to ${saved}`
                        : `Saved to ${saved}`
                  : autoAudition && !auditionNodeId && !videoPreviewId
                    ? "Render complete — PreviewAudio produced no listenable output"
                    : videoPreviewId
                      ? "Render complete — play muxed video in Node Helper → Outputs"
                      : "Render complete — click Play to audition",
          );
        } else if (job.status === "cancelled") {
          const outputs = job.outputs ?? {};
          setNodeStatus((prev) => ({ ...prev, ...cachedStatusFromOutputs(working, outputs) }));
          setStatus("Cancelled — completed nodes kept");
        } else {
          const message = formatJobError(job.error);
          setStatus(`Failed: ${message}`);
          if (looksLikeGatedAccessError(message) || looksLikeGatedAccessError(job.error)) {
            const gatedId = firstGatedModelId(working);
            if (gatedId) {
              const nodeId = nodeIdForGatedModel(working, gatedId);
              if (nodeId) {
                setNodes((current) =>
                  current.map((node) => ({ ...node, selected: node.id === nodeId })),
                );
              }
              setSelectedEdgeId(null);
              setGatedAccessReason(message);
              setGatedAccessOpenKey((key) => key + 1);
              setGatedAccessModelId(gatedId);
              setGatedAccessBannerId(gatedId);
              openInspector();
            }
          }
          if (job.outputs && Object.keys(job.outputs).length > 0) {
            setNodeStatus((prev) => ({
              ...prev,
              ...cachedStatusFromOutputs(working, job.outputs ?? {}),
            }));
          }
          if (lastRunningNode) {
            setFailedNodeId(lastRunningNode);
            setNodeIssues((prev) => ({ ...prev, [lastRunningNode!]: message }));
            setNodes((current) =>
              current.map((node) => ({ ...node, selected: node.id === lastRunningNode })),
            );
            setSelectedEdgeId(null);
            openInspector();
          }
        }
        return job.status === "completed";
      } catch (err) {
        setStatus(`Error: ${formatJobError(String(err))}`);
        return false;
      } finally {
        activeExecutionRef.current = null;
        setRunning(false);
        setCancelling(false);
        setCurrentNode(undefined);
        setRenderMessage(undefined);
        setRenderStartedAt(undefined);
        setLastProgressAt(undefined);
        setProgress(undefined);
      }
    },
    [workflow, selectedNodeId, openModelBrowser, setNodes, forceRebuildNext, openInspector, inferenceStubActive],
  );

  const cancelRender = useCallback(() => {
    const active = activeExecutionRef.current;
    if (!active || cancelling) return;
    setCancelling(true);
    setStatus("Stopping render…");
    void active.cancel().catch(() => {
      setCancelling(false);
      setStatus("Could not stop render");
    });
  }, [cancelling]);

  const nodeHasTransportAudition = useCallback(
    (nodeId: string) => {
      if (!workflow) return false;
      if (resolveNodeListenId(workflow, nodeId, lastJob?.outputs)) return true;
      const node = workflow.nodes.find((entry) => entry.id === nodeId);
      if (node?.type !== "PreviewVideo") return false;
      return Boolean(
        resolvePreviewVideoAuditionPath(
          node,
          previewVideoPath(lastJob?.outputs?.[nodeId]),
        ),
      );
    },
    [lastJob?.outputs, workflow],
  );

  const auditionNode = useCallback(
    (nodeId: string) => {
      if (!workflow) return;
      setNodes((current) => current.map((node) => ({ ...node, selected: node.id === nodeId })));
      if (!nodeHasTransportAudition(nodeId)) return;
      // Do not set activeEdgeIds here — wait for real `play` (autoplay can fail).
      auditionTargetRef.current = nodeId;
      setAuditionNonce((nonce) => nonce + 1);
    },
    [nodeHasTransportAudition, workflow, setNodes],
  );

  const playSelectedNode = useCallback(() => {
    if (running || !workflow || !selectedNodeId) return;
    if (!nodeHasTransportAudition(selectedNodeId)) {
      setStatus("Render first, then Play — Play only auditions cached PCM");
      setForceRenderCoachNonce((n) => n + 1);
      setHighlightRender(true);
      window.setTimeout(() => setHighlightRender(false), 2400);
      return;
    }
    auditionTargetRef.current = selectedNodeId;
    setAuditionNonce((nonce) => nonce + 1);
  }, [running, workflow, selectedNodeId, nodeHasTransportAudition]);

  const augmentMinimalPatchForNode = useCallback(
    (patch: MinimalPatch, nodeId: string, schema: NodeSchema | undefined) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        const { workflow: next, focusNodeId, changed } = augmentNodeWithExample(
          prev,
          nodeId,
          schema,
          patch,
        );
        if (!changed) {
          setStatus("Node already wired");
          return prev;
        }
        pendingSelectionRef.current = new Set([focusNodeId]);
        setLastJob(null);
        auditionTargetRef.current = null;
        setActiveEdgeIds(
          nextActiveEdgeIds({
            event: "preview_cleared",
            workflow: null,
            targetNodeId: null,
          }),
        );
        setStatus(`Wired example I/O for ${patch.workflow.metadata.title}`);
        return next;
      });
    },
    [setWorkflow],
  );

  const applyHelpExampleToCanvas = useCallback(
    (patch: MinimalPatch) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        const selected = selectedNodeId
          ? prev.nodes.find((node) => node.id === selectedNodeId)
          : null;
        const focus = patch.workflow.nodes.find((node) => node.id === patch.focusNodeId);
        const expandNodeId =
          selected && focus && selected.type === focus.type ? selected.id : undefined;
        const size = selected ? estimateNodeSize(selected) : { width: 200, height: 100 };
        const anchor = expandNodeId
          ? (selected?.pos ?? { x: 320, y: 200 })
          : selected?.pos
            ? { x: selected.pos.x + size.width + 80, y: selected.pos.y }
            : (flowCenterRef.current?.() ?? { x: 320, y: 200 });
        const { workflow: next, focusNodeId, expanded } = applyMinimalPatchToCanvas(
          prev,
          patch,
          anchor,
          { expandNodeId },
        );
        pendingSelectionRef.current = new Set([focusNodeId]);
        setLastJob(null);
        auditionTargetRef.current = null;
        setActiveEdgeIds(
          nextActiveEdgeIds({
            event: "preview_cleared",
            workflow: null,
            targetNodeId: null,
          }),
        );
        setHelperOpen(true);
        setStatus(
          expanded
            ? `Expanded ${selected?.type ?? "node"} with Help example`
            : `Applied Help example: ${patch.workflow.metadata.title}`,
        );
        return next;
      });
    },
    [selectedNodeId, setWorkflow],
  );

  const dismissCreativeSession = useCallback(() => {
    creativePlanningRef.current = false;
    setCreativeSession(null);
    setStatus("Creative dismissed");
  }, []);

  const applyCreativeStep = useCallback(
    (action: CreativeAgentAction) => {
      const current = workflowRef.current;
      if (!current) {
        setStatus("No workflow loaded");
        return "No workflow loaded";
      }
      if (!hasActiveActivationSession()) {
        startActivationSession({ source: "creative_agent" });
      }
      const center = flowCenterRef.current?.() ?? { x: 320, y: 200 };
      const result = applyCreativeAgentAction(current, action, nodeSchemas, center);
      if (result.canvasChanged) {
        setWorkflow(result.workflow);
        setLastJob(null);
        if (result.selectedNodeId) {
          pendingSelectionRef.current = new Set([result.selectedNodeId]);
        }
        // Soft-fit only (creativeSoftFitKey) — hard fitView feels like a spiral jump.
      } else if (result.selectedNodeId) {
        pendingSelectionRef.current = new Set([result.selectedNodeId]);
        setNodes((currentNodes) =>
          currentNodes.map((node) => ({
            ...node,
            selected: node.id === result.selectedNodeId,
          })),
        );
      }
      setStatus(result.statusMessage);
      return result.statusMessage;
    },
    [nodeSchemas, setWorkflow, setNodes],
  );

  const startCreativeTabSession = useCallback(async () => {
    if (creativePlanningRef.current) return false;
    const current = workflowRef.current;
    if (!current) return false;
    creativePlanningRef.current = true;
    const selectedType =
      (selectedNodeId && current.nodes.find((n) => n.id === selectedNodeId)?.type) || null;
    const planningStartedAt = performance.now();
    setCreativeSession({
      goal: null,
      notes: null,
      steps: [],
      cursor: 0,
      planning: true,
      planningStartedAt,
      notice: null,
    });
    setStatus("Creative · AI agent planning…");
    try {
      const data = await planCreativeAgent({
        prompt: creativeTabPrompt({
          selectedNodeId,
          selectedNodeType: selectedType,
          nodeCount: current.nodes.length,
        }),
        canvas: canvasSnapshotForCreative(current),
      });
      recordCreativePlanDuration(performance.now() - planningStartedAt);
      if (data.mode === "needs_api_key" || data.mode === "auth_error") {
        creativePlanningRef.current = false;
        setCreativeSession(null);
        setClaudeAvailable(false);
        setStatus(
          data.mode === "auth_error"
            ? "Creative · Claude key rejected — update Settings → Plan / Claude"
            : "Creative · Claude key needed — falling back to minimal expand",
        );
        return false;
      }
      if (data.mode === "error" || !data.steps?.length) {
        creativePlanningRef.current = false;
        setCreativeSession(null);
        setStatus(
          (data.notes || "Creative · no steps").replace(/^Creative Agent failed:\s*/i, "Creative · "),
        );
        return false;
      }
      const next: CreativeTabSession = {
        goal: data.goal ?? null,
        notes: data.notes ?? null,
        steps: data.steps,
        cursor: 0,
        planning: false,
        planningStartedAt: null,
        notice: `Ready · ${data.steps.length} step${data.steps.length === 1 ? "" : "s"} — Tab to approve`,
      };
      creativePlanningRef.current = false;
      setCreativeSession(next);
      setStatus(creativeSessionStatus(next));
      return true;
    } catch (err) {
      creativePlanningRef.current = false;
      setCreativeSession(null);
      setStatus(`Creative · ${formatJobError(String(err))}`);
      return false;
    }
  }, [selectedNodeId]);

  const advanceCreativeTab = useCallback(
    (mode: "approve" | "skip") => {
      const session = creativeSessionRef.current;
      if (!session || session.planning) return;
      if (session.cursor >= session.steps.length) {
        dismissCreativeSession();
        return;
      }
      const step = session.steps[session.cursor];
      if (mode === "approve") {
        if (step.apply_locked) {
          const notice = `Locked: ${(step.unknown_node_types || []).join(", ") || "unavailable type"} — Shift+Tab to skip`;
          setCreativeSession({ ...session, notice });
          setStatus(`Creative · ${notice}`);
          return;
        }
        let action = step.action;
        // Commit add_node at the ghost's laid-out position so approve matches preview.
        if (action.type === "add_node" && workflowRef.current) {
          const { nodes: ghosts } = projectCreativeGhosts(
            session,
            workflowRef.current,
            nodeSchemas,
          );
          const ghost = ghosts.find((node) => node.id === `__ghost__${step.id}`);
          if (ghost) {
            action = {
              ...action,
              node: { ...action.node, pos: { x: ghost.position.x, y: ghost.position.y } },
            };
          }
        }
        applyCreativeStep(action);
        const nextCursor = session.cursor + 1;
        if (nextCursor >= session.steps.length) {
          const notice = `Approved “${step.title}” · plan complete`;
          setCreativeSession({ ...session, cursor: nextCursor, notice });
          setStatus(`Creative · ${notice} — Esc to clear`);
          return;
        }
        const nextStep = session.steps[nextCursor];
        const notice = `Approved “${step.title}” · next: ${nextStep.title}`;
        const next = { ...session, cursor: nextCursor, notice };
        setCreativeSession(next);
        setStatus(`Creative · ${notice}`);
        return;
      }
      const nextCursor = session.cursor + 1;
      if (nextCursor >= session.steps.length) {
        const notice = `Skipped “${step.title}” · plan complete`;
        setCreativeSession({ ...session, cursor: nextCursor, notice });
        setStatus(`Creative · ${notice} — Esc to clear`);
        return;
      }
      const nextStep = session.steps[nextCursor];
      const notice = `Skipped “${step.title}” · next: ${nextStep.title}`;
      setCreativeSession({ ...session, cursor: nextCursor, notice });
      setStatus(`Creative · ${notice}`);
    },
    [applyCreativeStep, dismissCreativeSession, nodeSchemas],
  );

  const tryMinimalTabExpand = useCallback(() => {
    if (!workflow || selectedNodeIds.length !== 1 || !selectedNodeId) return false;
    const workflowNode = workflow.nodes.find((node) => node.id === selectedNodeId);
    const rfNode = nodes.find((node) => node.id === selectedNodeId);
    const nodeType =
      workflowNode?.type ?? (rfNode?.data as GroovyNodeData | undefined)?.label ?? null;
    if (!nodeType) return false;
    const patch = getMinimalPatch(nodeType, nodeSchemas);
    if (!patch) return false;
    augmentMinimalPatchForNode(patch, selectedNodeId, nodeSchemas[nodeType]);
    return true;
  }, [
    workflow,
    selectedNodeIds,
    selectedNodeId,
    nodes,
    nodeSchemas,
    augmentMinimalPatchForNode,
  ]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      const editing =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        (target instanceof HTMLElement && target.isContentEditable);

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "f") {
        event.preventDefault();
        if (nodeFinderOpen) return;
        setNodePicker(null);
        setNodeFinderOpen(true);
        return;
      }
      // Compliance: ⌘E / Ctrl+E (avoid ⌘C=copy, ⌘L=browser URL bar; no Shift).
      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "e") {
        if (editing) return;
        event.preventDefault();
        setComplianceOpen(true);
        return;
      }

      // Creative Tab loop must work even if Compliance / HUD stole focus.
      if (TAB_GROW_UX_ENABLED && event.key === "Tab" && workflow && creativeSessionRef.current) {
        event.preventDefault();
        const session = creativeSessionRef.current;
        if (session.planning) {
          const notice = "Still planning — wait for ghost steps";
          setCreativeSession({ ...session, notice });
          setStatus(`Creative · ${notice}`);
          return;
        }
        advanceCreativeTab(event.shiftKey ? "skip" : "approve");
        return;
      }
      if (TAB_GROW_UX_ENABLED && event.key === "Escape" && creativeSessionRef.current) {
        event.preventDefault();
        dismissCreativeSession();
        return;
      }

      if (editing) return;

      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openModelBrowser();
        return;
      }
      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "g") {
        if (!CLAUDE_UX_ENABLED) return;
        event.preventDefault();
        setWorkflowBarOpen(true);
        setGenerateOpenNonce((n) => n + 1);
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) {
          redo();
        } else {
          undo();
        }
        setLastJob(null);
        return;
      }
      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "a") {
        if (nodes.length === 0) return;
        event.preventDefault();
        setNodes((current) => current.map((node) => ({ ...node, selected: true })));
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.shiftKey && event.key.toLowerCase() === "a") {
        if (!workflow || workflow.nodes.length === 0) return;
        event.preventDefault();
        const laid = layoutWorkflowNodes(workflow);
        setWorkflow(laid);
        setViewportFitKey((key) => key + 1);
        setStatus("Auto-arranged nodes (⌘⇧A)");
        return;
      }
      // Node copy: ⌘C / Ctrl+C (text fields already returned above via `editing`).
      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "c") {
        if (!workflow || selectedNodeIds.length === 0) return;
        event.preventDefault();
        clipboardRef.current = extractSelection(workflow, selectedNodeIds);
        pasteCountRef.current = 0;
        setStatus(`Copied ${clipboardRef.current.nodes.length} node(s)`);
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "v") {
        const clip = clipboardRef.current;
        if (!clip?.nodes.length || !workflow) return;
        event.preventDefault();
        pasteCountRef.current += 1;
        const offset = { x: 48 * pasteCountRef.current, y: 48 * pasteCountRef.current };
        const { workflow: next, newNodeIds } = pasteSelection(workflow, clip, offset);
        pendingSelectionRef.current = new Set(newNodeIds);
        setWorkflow(next);
        setLastJob(null);
        setStatus(`Pasted ${newNodeIds.length} node(s)`);
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.shiftKey && event.key.toLowerCase() === "d") {
        event.preventDefault();
        const next = !studioDevMode;
        setStudioDevMode(next);
        setStatus(next ? "Dev mode — all templates + nodes" : "Standard mode — ISMIR templates + nodes");
        return;
      }
      if ((event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === "d") {
        if (!workflow || selectedNodeIds.length === 0) return;
        event.preventDefault();
        const { workflow: next, newNodeIds } = duplicateSelection(workflow, selectedNodeIds);
        pendingSelectionRef.current = new Set(newNodeIds);
        setWorkflow(next);
        setLastJob(null);
        setStatus(`Duplicated ${newNodeIds.length} node(s)`);
        return;
      }
      if (TAB_GROW_UX_ENABLED && event.key === "Tab" && workflow) {
        if (event.shiftKey) return;
        // Claude agent when unlocked + key present; else local minimal expand.
        if (CLAUDE_UX_ENABLED && claudeAvailable) {
          event.preventDefault();
          void (async () => {
            const ok = await startCreativeTabSession();
            if (!ok) tryMinimalTabExpand();
          })();
          return;
        }
        if (selectedNodeIds.length === 1 && selectedNodeId) {
          const workflowNode = workflow.nodes.find((node) => node.id === selectedNodeId);
          const rfNode = nodes.find((node) => node.id === selectedNodeId);
          const nodeType =
            workflowNode?.type ?? (rfNode?.data as GroovyNodeData | undefined)?.label ?? null;
          if (nodeType) {
            const patch = getMinimalPatch(nodeType, nodeSchemas);
            if (patch) {
              event.preventDefault();
              augmentMinimalPatchForNode(patch, selectedNodeId, nodeSchemas[nodeType]);
              return;
            }
          }
        }
      }
      if ((event.key === "f" || event.key === "\\") && !event.metaKey && !event.ctrlKey) {
        event.preventDefault();
        setFocusMode((prev) => !prev);
        return;
      }
      // Grid: plain `g` or Quote key (`'` / `"`) — Cmd+G stays Generate.
      const gridKey =
        (!event.metaKey &&
          !event.ctrlKey &&
          !event.altKey &&
          (event.key.toLowerCase() === "g" ||
            event.key === "'" ||
            event.key === '"' ||
            event.code === "Quote")) ||
        false;
      if (gridKey) {
        event.preventDefault();
        setCanvasGrid((prev) => {
          const next = !prev;
          try {
            localStorage.setItem("groovy-canvas-grid", next ? "1" : "0");
          } catch {
            /* ignore quota / private mode */
          }
          queueMicrotask(() => setStatus(next ? "Canvas grid + snap on (g)" : "Canvas grid off (g)"));
          return next;
        });
        return;
      }
      if (event.key === "Escape" && running && activeExecutionRef.current) {
        event.preventDefault();
        cancelRender();
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "j") {
        event.preventDefault();
        if (!running) void runRender(undefined, true);
        return;
      }
      if (event.shiftKey && event.key.toLowerCase() === "r") {
        event.preventDefault();
        if (!running) void runRender(undefined, true);
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [
    running,
    runRender,
    cancelRender,
    undo,
    redo,
    workflow,
    nodes,
    selectedNodeIds,
    selectedNodeId,
    nodeSchemas,
    augmentMinimalPatchForNode,
    openModelBrowser,
    setNodes,
    nodeFinderOpen,
    studioDevMode,
    claudeAvailable,
    startCreativeTabSession,
    tryMinimalTabExpand,
    advanceCreativeTab,
    dismissCreativeSession,
  ]);

  useEffect(() => {
    if (!workflow) return;
    fetchCompliance(workflow)
      .then((data) => setComplianceWarnings(data.warnings.length))
      .catch(() => setComplianceWarnings(0));
  }, [workflow]);

  const handleModelSelect = useCallback(
    (modelId: string) => {
      if (modelPickTarget) {
        const { nodeId, widget } = modelPickTarget;
        const node = workflowRef.current?.nodes.find((entry) => entry.id === nodeId);
        void Promise.all([
          fetchModelCard(modelId).catch(() => null),
          node?.widgets.model
            ? fetchModelCard(String(node.widgets.model)).catch(() => null)
            : Promise.resolve(null),
        ]).then(([nextCard, prevCard]) => {
          const nextParams = resolveInferenceParams(modelId, nextCard?.inference_params);
          const previousParams = resolveInferenceParams(
            String(node?.widgets.model ?? ""),
            prevCard?.inference_params,
          );
          const schema = node ? nodeSchemas[node.type] : undefined;
          const schemaWidgetNames = (schema?.widgets ?? []).map((entry) => entry.name);
          setWorkflow((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              nodes: prev.nodes.map((entry) => {
                if (entry.id !== nodeId) return entry;
                if (widget !== "model") {
                  return { ...entry, widgets: { ...entry.widgets, [widget]: modelId } };
                }
                return {
                  ...entry,
                  widgets: widgetsAfterModelSwap({
                    existing: entry.widgets,
                    modelId,
                    schemaWidgetNames,
                    previousParams,
                    nextParams,
                  }),
                };
              }),
            };
          });
          setNodeStatus((prev) => ({ ...prev, [nodeId]: "stale" }));
          if (widget === "model" && gatedAccessFor(modelId)) {
            setNodes((current) =>
              current.map((entry) => ({ ...entry, selected: entry.id === nodeId })),
            );
            setSelectedEdgeId(null);
            setGatedAccessReason(null);
            setGatedAccessOpenKey((key) => key + 1);
            setGatedAccessModelId(modelId);
            setGatedAccessBannerId(modelId);
            openInspector();
            setStatus(`Set up Hugging Face access for ${gatedAccessFor(modelId)?.name ?? modelId}`);
          } else if (widget === "model") {
            setGatedAccessReason(null);
            setGatedAccessModelId(null);
            setGatedAccessBannerId(null);
          }
        });
        setModelPickTarget(null);
      }
      setModelBrowserOpen(false);
    },
    [modelPickTarget, nodeSchemas, setWorkflow, setNodes, openInspector],
  );

  const handleDropModel = useCallback(
    (modelId: string, nodeType: string) => {
      if (!workflow) return;
      void Promise.all([
        defaultWidgetsForNode(nodeType),
        fetchModelCard(modelId).catch(() => null),
      ]).then(([schemaDefaults, card]) => {
        const params = resolveInferenceParams(modelId, card?.inference_params);
        const widgets = widgetsForDroppedModel({
          schemaDefaults,
          modelId,
          params,
        });
        setWorkflow((prev) => {
          if (!prev) return prev;
          const { workflow: next, nodeId } = addNodeToWorkflow(prev, nodeType, widgets);
          pendingSelectionRef.current = new Set([nodeId]);
          return next;
        });
        setLastJob(null);
        setViewportFitKey((key) => key + 1);
        if (gatedAccessFor(modelId)) {
          setSelectedEdgeId(null);
          setGatedAccessReason(null);
          setGatedAccessOpenKey((key) => key + 1);
          setGatedAccessModelId(modelId);
          setGatedAccessBannerId(modelId);
          openInspector();
          setStatus(`Set up Hugging Face access for ${gatedAccessFor(modelId)?.name ?? modelId}`);
        } else {
          setStatus(`Dropped ${nodeType} with ${modelId}`);
        }
      });
      setModelBrowserOpen(false);
    },
    [workflow, setWorkflow, openInspector],
  );

  const handleMediaDrop = useCallback(
    async (files: FileList | null) => {
      if (!files?.length || !workflow) return;
      const audioMatch = (entry: File) =>
        entry.type.startsWith("audio/") || /\.(wav|flac|mp3|ogg|mp4|m4a)$/i.test(entry.name);
      const imageMatch = (entry: File) =>
        entry.type.startsWith("image/") || /\.(png|jpe?g|webp|bmp|gif)$/i.test(entry.name);
      const image = [...files].find(imageMatch);
      const file = image ?? [...files].find(audioMatch);
      if (!file) {
        setStatus("Drop an audio or image file");
        return;
      }
      const isImage = Boolean(image && file === image);
      try {
        setStatus(isImage ? "Uploading image…" : "Uploading audio…");
        const path = await uploadProjectAudio(file);
        if (!isImage) {
          const stem = file.name.replace(/\.[^.]+$/, "");
          const sidecar = [...files].find((entry) => entry.name === `${stem}.provenance.json`);
          if (sidecar && path.startsWith("assets/uploads/")) {
            await uploadProjectAudio(sidecar);
          }
        }
        setWorkflow((prev) => {
          if (!prev) return prev;
          return isImage ? applyDroppedImage(prev, path) : applyDroppedAudio(prev, path);
        });
        setNodeStatus((prev) => {
          const next = { ...prev };
          const targetType = isImage ? "LoadImage" : "LoadAudio";
          for (const node of workflow.nodes) {
            if (node.type === targetType) next[node.id] = "stale";
          }
          const loadNode = workflow.nodes.find((node) => node.type === targetType);
          if (!loadNode) {
            next[`n${workflow.nodes.length + 1}`] = "stale";
          }
          return next;
        });
        setLastJob(null);
        setStatus(`Loaded ${file.name}`);
      } catch (err) {
        setStatus(`Upload failed: ${formatJobError(String(err))}`);
      }
    },
    [workflow, setWorkflow],
  );

  const activeGroup = useMemo(
    () => (workflow ? groupForSelection(workflow, selectedNodeIds) : null),
    [workflow, selectedNodeIds],
  );

  const handleToggleGroupCollapse = useCallback(() => {
    if (!workflow || !activeGroup) return;
    setWorkflow(toggleGroupCollapsed(workflow, activeGroup.id));
    setStatus(activeGroup.collapsed ? `Expanded ${activeGroup.title}` : `Collapsed ${activeGroup.title}`);
  }, [workflow, activeGroup, setWorkflow]);

  const handleSaveAsTemplate = useCallback(async () => {
    if (!workflow) return;
    try {
      const title = window.prompt("Template title", workflow.metadata.title) ?? workflow.metadata.title;
      const saved = await saveUserTemplate(workflow, title);
      const nextTemplates = await listTemplates();
      setTemplates(nextTemplates);
      // Stay on the current canvas — the graph is already what was saved.
      // Share (workflow bar) is the explicit JSON export path.
      setActiveTemplateId(saved.template_id);
      setStatus(`Saved to Your templates: ${title.trim() || saved.template_id}`);
    } catch (err) {
      setStatus(`Template save failed: ${String(err)}`);
    }
  }, [workflow]);

  const handleShareWorkflow = useCallback(async () => {
    if (!workflow) return;
    try {
      const shared = await shareWorkflow(workflow);
      if (shared.status === "cancelled") {
        // Dialog dismiss is a no-op — keep RND idle (do not set "…cancelled").
        setStatus("Ready");
        return;
      }
      setStatus(`Shared ${shared.relative_path}`);
    } catch (err) {
      setStatus(`Share failed: ${String(err)}`);
    }
  }, [workflow]);

  useEffect(() => {
    const onShareShortcut = (event: KeyboardEvent) => {
      if (
        event.repeat ||
        (!event.metaKey && !event.ctrlKey) ||
        event.altKey ||
        event.shiftKey ||
        event.key.toLowerCase() !== "s"
      ) {
        return;
      }
      event.preventDefault();
      void handleShareWorkflow();
    };
    window.addEventListener("keydown", onShareShortcut);
    return () => window.removeEventListener("keydown", onShareShortcut);
  }, [handleShareWorkflow]);

  const handleDeleteUserTemplate = useCallback(
    async (templateId: string) => {
      try {
        await deleteUserTemplate(templateId);
        const nextTemplates = await listTemplates();
        setTemplates(nextTemplates);
        if (activeTemplateId === templateId) {
          resetHistory(emptyWorkflow());
          setActiveTemplateId("");
          setLastJob(null);
          setNodeStatus({});
          setComplianceFastPath(false);
        }
        setStatus(`Removed from Your templates: ${templateId}`);
      } catch (err) {
        setStatus(`Template remove failed: ${String(err)}`);
      }
    },
    [activeTemplateId, resetHistory],
  );

  const currentNodeLabel = useMemo(() => {
    if (!workflow || !currentNode) return undefined;
    const node = workflow.nodes.find((n) => n.id === currentNode);
    return node?.type ?? currentNode;
  }, [workflow, currentNode]);

  const selectedNode = workflow?.nodes.find((n) => n.id === selectedNodeId) ?? null;
  const selectedLink = workflow?.links.find((link) => link.id === selectedEdgeId) ?? null;
  const selectedNodes = useMemo(() => {
    if (!workflow) return [];
    const byId = new Map(workflow.nodes.map((node) => [node.id, node]));
    return selectedNodeIds.map((id) => byId.get(id)).filter((node): node is NonNullable<typeof node> => Boolean(node));
  }, [workflow, selectedNodeIds]);
  const selectedOutput = selectedNodeId && lastJob?.outputs ? lastJob.outputs[selectedNodeId] : undefined;
  const selectedListenOutput =
    workflow && selectedNodeId
      ? resolveNodeListenOutput(workflow, selectedNodeId, lastJob?.outputs)
      : undefined;
  const selectedInspectorOutput = resolveNodeInspectorOutput(selectedOutput, selectedListenOutput);
  const selectedMidiId = previewMidiId(selectedListenOutput) ?? previewMidiId(selectedOutput);
  const selectedListenId =
    workflow && selectedNodeId
      ? resolveNodeListenId(workflow, selectedNodeId, lastJob?.outputs)
      : null;
  // PreviewVideo: Space / transport must match the *displayed clip* length.
  // Prefer demux WAV from the video file (picture duration). Upstream GenerateAudio
  // cache can be longer (ACE floors / seconds_total) and must not drive the scrubber.
  // Never feed raw video/mp4 into ``<audio>``.
  const selectedPreviewVideoPath =
    selectedNode?.type === "PreviewVideo"
      ? resolvePreviewVideoAuditionPath(selectedNode, previewVideoPath(selectedOutput))
      : null;
  const selectedPreviewVideoCacheId =
    selectedNode?.type === "PreviewVideo"
      ? resolvePreviewVideoAuditionCacheId(
          selectedNode,
          previewVideoPath(selectedOutput),
          selectedListenId,
        )
      : null;
  const selectedNodePreview =
    selectedNode?.type === "PreviewVideo"
      ? selectedPreviewVideoPath
        ? projectAudioPreviewUrl(selectedPreviewVideoPath)
        : selectedPreviewVideoCacheId
          ? previewUrl(selectedPreviewVideoCacheId)
          : null
      : selectedListenId
        ? previewUrl(selectedListenId)
        : null;
  const previewKind =
    selectedMidiId || selectedOutput?.type === "MIDI"
      ? "midi"
      : selectedNodePreview
        ? "audio"
        : selectedNode?.type === "AudioToMIDI" ||
            selectedNode?.type === "LoadMIDI" ||
            selectedNode?.type === "GenerateMidi" ||
            selectedNode?.type === "PreviewMidi"
          ? "midi"
          : null;
  const compareResolution = useMemo(
    () =>
      workflow && selectedNodeIds.length === 2
        ? resolveComparePair(workflow, lastJob?.outputs, selectedNodeIds)
        : null,
    [workflow, selectedNodeIds, lastJob?.outputs],
  );
  const compareKind = compareResolution?.kind ?? null;
  const comparePair = compareResolution?.pair.length ? compareResolution.pair : null;
  const textComparePair = compareResolution?.textPair.length ? compareResolution.textPair : null;
  const curveComparePair = compareResolution?.curvePair.length ? compareResolution.curvePair : null;
  const compareNote = compareResolution?.note ?? null;
  const compareMissingRender = compareResolution?.missingRender ?? false;
  const chainHops = useMemo(
    () => (workflow ? listDistinctChainHops(workflow, lastJob?.outputs) : []),
    [workflow, lastJob?.outputs],
  );
  const focusCompareHop = useCallback(
    (nodeIdA: string, nodeIdB: string) => {
      setNodes((current) =>
        current.map((node) => ({
          ...node,
          selected: node.id === nodeIdA || node.id === nodeIdB,
        })),
      );
    },
    [setNodes],
  );
  const selectedSavedPath = savedFilePath(selectedOutput);
  const transportEmptyHint = !selectedNodeId
    ? "Select a node"
    : selectedNode?.type === "SaveAudio" ||
        selectedNode?.type === "SaveVideo" ||
        selectedNode?.type === "SaveImage" ||
        selectedNode?.type === "SaveMidi"
      ? selectedSavedPath
        ? `Saved to ${selectedSavedPath}`
        : selectedNode.type === "SaveVideo"
          ? "Render to write video under workspace/exports"
          : selectedNode.type === "SaveImage"
            ? "Render to write image under workspace/exports"
            : selectedNode.type === "SaveMidi"
              ? "Render to write MIDI under workspace/exports"
              : "Render to write audio file"
        : selectedMidiId || selectedNodePreview
        ? ""
        : selectedNode?.type === "PreviewVideo"
          ? "Render (or run a batch) to audition the displayed clip"
          : selectedOutput?.type === "VIDEO" && selectedOutput.path
            ? "Render upstream audio — Space / Play drives video + waveform"
            : previewKind === "midi"
              ? "Render to preview MIDI"
              : "Render to preview this node";

  useEffect(() => {
    document.querySelector<HTMLAudioElement>(".transport__audio")?.pause();
    // Keep auditionTarget when it matches the new selection (audition just chose this node).
    // Drop it when the user selects someone else so play highlights the right path.
    if (auditionTargetRef.current && auditionTargetRef.current !== selectedNodeId) {
      auditionTargetRef.current = null;
    }
  }, [selectedNodeId]);

  useEffect(() => {
    if (!selectedMidiId) {
      setTransportMidiRoll(null);
      return;
    }
    fetchMidiRoll(selectedMidiId)
      .then((data) =>
        setTransportMidiRoll({
          duration: data.duration,
          notes: data.notes,
          minPitch: data.min_pitch,
          maxPitch: data.max_pitch,
        }),
      )
      .catch(() => setTransportMidiRoll(null));
  }, [selectedMidiId]);

  useEffect(() => {
    if (!selectedNodePreview || previewKind === "midi") {
      setTransportWaveform([]);
      setTransportWaveformDuration(0);
      return;
    }
    const cacheMatch = selectedNodePreview.match(/\/api\/cache\/([^/?]+)\/preview/);
    if (cacheMatch) {
      fetchWaveform(cacheMatch[1], 512)
        .then((data) => {
          setTransportWaveform(data.peaks);
          setTransportWaveformDuration(data.duration);
        })
        .catch(() => {
          setTransportWaveform([]);
          setTransportWaveformDuration(0);
        });
      return;
    }
    const projectMatch = selectedNodePreview.match(
      /\/api\/project\/audio-preview\?[^#]*\bpath=([^&]+)/,
    );
    if (projectMatch) {
      const path = decodeURIComponent(projectMatch[1]);
      fetchProjectWaveform(path, 512)
        .then((data) => {
          setTransportWaveform(data.peaks);
          setTransportWaveformDuration(data.duration);
        })
        .catch(() => {
          setTransportWaveform([]);
          setTransportWaveformDuration(0);
        });
      return;
    }
    setTransportWaveform([]);
    setTransportWaveformDuration(0);
  }, [selectedNodePreview, previewKind]);

  useEffect(() => {
    if (!selectedNodePreview) {
      auditionTargetRef.current = null;
      setActiveEdgeIds(
        nextActiveEdgeIds({
          event: "preview_cleared",
          workflow: null,
          targetNodeId: null,
        }),
      );
    }
  }, [selectedNodePreview]);

  useEffect(() => {
    const onAudioEvent = (event: Event) => {
      const mediaEvent = event.type as "play" | "pause" | "ended";
      // Do not clear auditionTarget on pause — ensureBlobLoaded() pauses while
      // swapping the blob URL, and we still need the target for the following play.
      if (mediaEvent === "ended") {
        auditionTargetRef.current = null;
      }
      const targetNodeId = resolveEdgePlaybackTarget(
        auditionTargetRef.current,
        selectedNodeId,
      );
      setActiveEdgeIds(
        nextActiveEdgeIds({
          event: mediaEvent,
          workflow: workflowRef.current,
          targetNodeId,
        }),
      );
    };
    const transport = document.querySelector<HTMLAudioElement>(".transport__audio");
    if (!transport) return;
    transport.addEventListener("play", onAudioEvent);
    transport.addEventListener("pause", onAudioEvent);
    transport.addEventListener("ended", onAudioEvent);
    return () => {
      transport.removeEventListener("play", onAudioEvent);
      transport.removeEventListener("pause", onAudioEvent);
      transport.removeEventListener("ended", onAudioEvent);
    };
  }, [selectedNodeId, selectedNodePreview]);

  // PreviewVideo picture locks to transport Space / Play / seek (muted; PCM is master).
  // Only the selected node's video follows — siblings must stay paused.
  useEffect(() => {
    return attachTransportVideoSync({ selectedNodeId });
  }, [selectedNodeId, selectedNodePreview, lastJob]);

  const selectedTemplateId = activeTemplateId;

  const applyWorkflow = useCallback(
    (next: Workflow) => {
      resetHistory(normalizeLoadedWorkflow(ensureNoOverlappingNodes(next)));
      setLastJob(null);
      setNodeStatus({});
      setComplianceFastPath(false);
      setViewportFitKey((key) => key + 1);
      setStatus("Workflow applied — ready to render");
      setLoadError(null);
    },
    [resetHistory],
  );

  const handleImportWorkflow = useCallback(
    async (file: File) => {
      setStatus(`Importing ${file.name}…`);
      try {
        const parsed: unknown = JSON.parse(await file.text());
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          throw new Error("The selected file does not contain a workflow object.");
        }
        const next = parsed as Workflow;
        const validation = await fetchWorkflowValidation(next);
        if (!validation.valid) {
          const details = validation.errors.map((issue) => issue.message).join("; ");
          throw new Error(details || "The workflow is invalid.");
        }
        applyWorkflow(next);
        setActiveTemplateId("");
        clipboardRef.current = null;
        pasteCountRef.current = 0;
        setStatus(`Imported ${file.name}`);
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        setStatus(`Workflow import failed: ${message}`);
      }
    },
    [applyWorkflow],
  );

  const applyGeneratedWorkflow = useCallback(
    (next: Workflow) => {
      if (!hasActiveActivationSession()) {
        startActivationSession({ source: "suggestion_apply" });
      }
      recordActivationMilestone("workflow_applied");
      const sanitized = sanitizePlanWorkflowModels(next, nodeSchemas);
      applyWorkflow(layoutWorkflowNodes(sanitized));
      setComplianceFastPath(true);
      setComplianceOpen(true);
      setStatus("Review licenses before installing or rendering");
    },
    [applyWorkflow, nodeSchemas],
  );

  const installRenderAndAudition = useCallback(async (): Promise<FastPathRunResult> => {
    const current = workflowRef.current;
    if (!current) throw new Error("No workflow is loaded.");
    const previewTarget = resolveFastPathPreviewTarget(current);
    if (!previewTarget) {
      finishActivationSession("failed", { reason: "preview_missing" });
      throw new Error("Fast audition needs a PreviewAudio node.");
    }
    if (!hasActiveActivationSession()) {
      startActivationSession({ source: "fast_path_commit" });
      recordActivationMilestone("workflow_applied");
    }
    recordActivationMilestone("compliance_confirmed", {
      preview_node_id: previewTarget,
    });
    fastPathStopRef.current = false;
    try {
      const result = await runFastPathSequence({
        workflow: current,
        findMissing: findMissingWorkflowModels,
        installModel: installModelWithProgress,
        shouldStop: () => fastPathStopRef.current,
        onInstallStart: (model, _index, total) => {
          recordActivationMilestone("install_started", {
            model_id: model.modelId,
            model_count: total,
          });
        },
        onInstallComplete: (model, _index, total) => {
          recordActivationMilestone("install_completed", {
            model_id: model.modelId,
            model_count: total,
          });
        },
        onInstallProgress: (model, index, total, state) => {
          reportInstallActivity(model.modelId, state, model.name);
          const percent = Math.round((state.progress ?? 0) * 100);
          const detail =
            state.message?.trim() ||
            (state.eta_seconds != null
              ? `ETA ~${Math.round(state.eta_seconds)}s`
              : `${percent}%`);
          setStatus(
            `Installing ${model.name || model.modelId} (${index + 1}/${total}) — ${detail}`,
          );
        },
        renderPreview: async () => {
          setComplianceOpen(false);
          setStatus("Models ready — rendering PreviewAudio branch…");
          recordActivationMilestone("render_started", {
            preview_node_id: previewTarget,
          });
          // Render only — Play remains explicit (patch-bay audition of cached PCM).
          return runRender(previewTarget, false, false);
        },
      });
      if (result === "cancelled") {
        finishActivationSession("cancelled", { reason: "install_stop" });
        setStatus("Install chain stopped safely — render was not started");
        return result;
      }
      setComplianceFastPath(false);
      return result;
    } catch (err) {
      finishActivationSession("failed", { reason: "fast_path_error" });
      setStatus(`Fast path stopped: ${formatJobError(String(err))}`);
      throw err;
    }
  }, [runRender, reportInstallActivity]);

  const stopFastPathInstall = useCallback(() => {
    fastPathStopRef.current = true;
    setStatus("Interrupting active model download…");
  }, []);

  const handleBrowseModelsFromCompliance = useCallback(
    (opts: {
      nodeType?: string;
      commercialOnly?: boolean;
      query?: string;
      mode?: "search" | "recommend";
    }) => {
      setComplianceOpen(false);
      openModelBrowser({
        // Legacy recommend → Search (recommender is merged into Search).
        mode: opts.mode === "recommend" ? "search" : (opts.mode ?? "search"),
        commercialOnly: opts.commercialOnly ?? true,
        taskType: opts.query,
        query: opts.query,
        filterNodeType: opts.nodeType ?? null,
      });
    },
    [openModelBrowser],
  );

  const handleApplyModelSwap = useCallback(
    (nodeId: string, modelId: string, widget = "model") => {
      updateWidget(nodeId, widget, modelId);
      if (!complianceFastPath) setComplianceOpen(false);
      const label = widget === "lora" ? (modelId ? `LoRA → ${modelId}` : "LoRA cleared") : `model → ${modelId}`;
      setStatus(`Swapped ${nodeId} ${label}`);
    },
    [complianceFastPath, updateWidget],
  );

  const handleApplyModelSwaps = useCallback(
    (swaps: Array<{ nodeId: string; modelId: string; widget?: string }>) => {
      setWorkflow((prev) => {
        if (!prev) return prev;
        let next = prev;
        for (const swap of swaps) {
          const widget = swap.widget ?? "model";
          if (widget === "model") {
            next = applyModelSwaps(next, [{ nodeId: swap.nodeId, modelId: swap.modelId }]);
          } else {
            next = {
              ...next,
              nodes: next.nodes.map((node) =>
                node.id === swap.nodeId
                  ? { ...node, widgets: { ...node.widgets, [widget]: swap.modelId } }
                  : node,
              ),
            };
          }
        }
        return next;
      });
      setNodeStatus((prev) => {
        const next = { ...prev };
        for (const swap of swaps) next[swap.nodeId] = "stale";
        return next;
      });
      setStatus(`Applied ${swaps.length} commercial-safe model replacement${swaps.length === 1 ? "" : "s"}`);
    },
    [setWorkflow],
  );

  const inspectFailedNode = useCallback(
    (nodeId: string | null) => {
      if (!nodeId) return;
      setNodes((current) => current.map((node) => ({ ...node, selected: node.id === nodeId })));
      setSelectedEdgeId(null);
      openInspector();
    },
    [setNodes, openInspector],
  );

  const canvasIssueCount = Object.keys(nodeIssues).length;
  const statusLeds = useMemo<StatusLedSpec[]>(() => {
    const apiTone = apiLedTone(apiOnline);
    const rndTone = renderLedTone({ running, statusMessage: status });
    const cvsTone = canvasLedTone({ issueCount: canvasIssueCount, crashed: canvasCrashed });
    const failedNode = workflow?.nodes.find((node) => node.id === failedNodeId);
    const issueLines = Object.entries(nodeIssues)
      .map(([id, message]) => {
        const type = workflow?.nodes.find((node) => node.id === id)?.type ?? id;
        return `• ${type} (${id})\n  ${message}`;
      })
      .join("\n\n");
    const rndReport = [
      status || "Render idle",
      failedNode ? `Node: ${failedNode.type} (${failedNode.id})` : "",
      lastJob?.error && lastJob.error !== status ? lastJob.error : "",
    ]
      .filter(Boolean)
      .join("\n\n");
    const cvsReport = [
      canvasCrashed ? `Canvas crash: ${canvasCrashMessage || "unknown error"}` : "",
      issueLines ? `Node issues:\n${issueLines}` : canvasCrashed ? "" : "No node issues.",
    ]
      .filter(Boolean)
      .join("\n\n");
    return [
      {
        id: "api",
        label: "API",
        tone: apiTone,
        title:
          apiOnline === null
            ? "API status unknown"
            : apiOnline
              ? "API online"
              : "API offline — start groovy-server",
        onInspect: openApiStatus,
      },
      {
        id: "rnd",
        label: "RND",
        tone: rndTone,
        title: running ? "Render in progress" : status || "Render idle",
        report: rndTone === "fault" || rndTone === "warn" ? rndReport : undefined,
        onInspect:
          rndTone === "fault" || rndTone === "warn"
            ? () => inspectFailedNode(failedNodeId)
            : undefined,
      },
      {
        id: "cvs",
        label: "CVS",
        tone: cvsTone,
        title: canvasCrashed
          ? "Canvas crashed — reset to recover"
          : canvasIssueCount > 0
            ? `${canvasIssueCount} node issue${canvasIssueCount === 1 ? "" : "s"}`
            : "Canvas OK",
        report: cvsTone === "fault" || cvsTone === "warn" ? cvsReport : undefined,
        onInspect:
          cvsTone === "fault" || cvsTone === "warn"
            ? () => inspectFailedNode(failedNodeId ?? Object.keys(nodeIssues)[0] ?? null)
            : undefined,
      },
    ];
  }, [
    apiOnline,
    running,
    status,
    canvasIssueCount,
    canvasCrashed,
    canvasCrashMessage,
    failedNodeId,
    lastJob?.error,
    nodeIssues,
    workflow,
    inspectFailedNode,
    openApiStatus,
  ]);

  const resetCanvasAfterCrash = useCallback(() => {
    setCanvasCrashed(false);
    setCanvasCrashMessage(null);
    setViewportFitKey((key) => key + 1);
    setStatus("Canvas reset");
  }, []);

  if (loadError) {
    return (
      <div className="app app--error">
        <p>Could not load template: {loadError}</p>
        <p className="status">Is the API running on port 8188?</p>
      </div>
    );
  }

  if (!workflow) {
    return (
      <div className="app app--loading">
        <p>{status}</p>
      </div>
    );
  }

  return (
    <AuditionContext.Provider value={auditionNode}>
      <PreviewVideoSizeContext.Provider value={previewVideoSizeApi}>
      <TrajectoryEditContext.Provider value={trajectoryEditApi}>
      <div className={`app ${focusMode ? "app--focus" : ""}`}>
        <StudioTopBar
          templates={templates}
          selectedTemplateId={selectedTemplateId}
          onSelectTemplate={(id) => void loadTemplate(id)}
          onDeleteUserTemplate={(id) => void handleDeleteUserTemplate(id)}
          studioDevMode={studioDevMode}
          onApplyWorkflow={applyGeneratedWorkflow}
          onGenerateTaskStart={beginGenerateTask}
          generateOpenNonce={generateOpenNonce}
          complianceWarnings={complianceWarnings}
          inferenceStubActive={inferenceStubActive}
          onStubInferenceClick={() => openStudioSettings({ focusInference: true })}
          onModelBrowser={() => openModelBrowser()}
          onCompliance={() => setComplianceOpen(true)}
          onShareWorkflow={() => void handleShareWorkflow()}
          onAbout={openAbout}
          onApiStatus={openApiStatus}
          workflowBarOpen={workflowBarOpen}
          onToggleWorkflowBar={() => setWorkflowBarOpen((prev) => !prev)}
          settings={{
            groupCollapsed: activeGroup ? (activeGroup.collapsed ?? false) : null,
            paletteOpen,
            helperOpen,
            onImportWorkflow: (file) => void handleImportWorkflow(file),
            onSaveAsTemplate: () => void handleSaveAsTemplate(),
            onToggleGroupCollapse: handleToggleGroupCollapse,
            onTogglePalette: () => setPaletteOpen((prev) => !prev),
            onToggleHelper: () => setHelperOpen((prev) => !prev),
            onOpenStudioSettings: openStudioSettings,
            onOpenTemplateLicenses: openTemplateLicenses,
          }}
        />
        <HeroLoopCoach
          stubActive={inferenceStubActive}
          showRenderCoach={
            Boolean(
              selectedNodeId &&
                selectedNode &&
                isAuditionableCoachNode(selectedNode.type) &&
                !nodeHasTransportAudition(selectedNodeId),
            )
          }
          forceRenderCoachNonce={forceRenderCoachNonce}
          onOpenInferenceSettings={() => openStudioSettings({ focusInference: true })}
          onRender={() => void runRender()}
        />
        <div
          className={[
            "workspace",
            paletteOpen && !focusMode ? "workspace--palette-open" : "",
            helperOpen && !focusMode ? "workspace--helper-open" : "",
            focusMode ? "workspace--focus" : "",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          {!focusMode ? (
            <SidePanel side="left" label="Nodes" open={paletteOpen} onToggle={() => setPaletteOpen((prev) => !prev)}>
              <NodePalette
                studioDevMode={studioDevMode}
                catalog={Object.values(nodeSchemas).map((schema) => ({
                  type: schema.type,
                  category: schema.category ?? "",
                }))}
                onAddNode={(nodeType) => {
                  void defaultWidgetsForNode(nodeType).then((widgets) => {
                    const center = flowCenterRef.current();
                    setWorkflow((prev) => {
                      if (!prev) return prev;
                      const { workflow: next, nodeId } = addNodeToWorkflow(prev, nodeType, widgets, center);
                      pendingSelectionRef.current = new Set([nodeId]);
                      return next;
                    });
                    setLastJob(null);
                    setViewportFitKey((key) => key + 1);
                  });
                }}
              />
            </SidePanel>
          ) : null}
          <div
            className={`canvas${dropHint ? " canvas--drop" : ""}`}
            onDragOver={(event) => {
              event.preventDefault();
              setDropHint(true);
            }}
            onDragLeave={() => setDropHint(false)}
            onDrop={(event) => {
              event.preventDefault();
              setDropHint(false);
              void handleMediaDrop(event.dataTransfer.files);
            }}
          >
            {dropHint ? <div className="canvas__drop-hint">Drop audio or image to load</div> : null}
            <FpsMeter />
            {TAB_GROW_UX_ENABLED && creativeSession ? (
              <CreativeTabHud session={creativeSession} onDismiss={dismissCreativeSession} />
            ) : null}
            <CanvasErrorBoundary
              crashed={canvasCrashed}
              onError={(error) => {
                setCanvasCrashed(true);
                setCanvasCrashMessage(error.message || "Canvas crashed");
                setStatus("Failed: canvas crash");
              }}
              onReset={resetCanvasAfterCrash}
            >
              <ReactFlowProvider>
                <ReactFlow
                  nodes={displayNodes}
                  edges={displayEdges}
                  nodeTypes={nodeTypes}
                  snapToGrid={canvasGrid}
                  snapGrid={[CANVAS_GRID_GAP, CANVAS_GRID_GAP]}
                  nodeOrigin={[0, 0]}
                  onNodesChange={onNodesChange}
                  onEdgesChange={onEdgesChange}
                  onConnect={onConnect}
                  onNodeDragStop={onNodeDragStop}
                  onSelectionChange={({ nodes: selectedFlowNodes, edges: selectedFlowEdges }) => {
                    // Marquee often includes wires between two nodes. Prefer node multi-select
                    // (A/B compare) over edge selection whenever any node is in the box.
                    if (selectedFlowNodes.length > 0) {
                      setSelectedEdgeId(null);
                      return;
                    }
                    const edgeId = selectedFlowEdges[0]?.id ?? null;
                    if (edgeId) {
                      setSelectedEdgeId(edgeId);
                    }
                  }}
                  onSelectionStart={() => {
                    wideAtSelectionStartRef.current = inspectorWide;
                    openInspectorAfterSelectionRef.current = false;
                    setSelectionBusy(true);
                  }}
                  onSelectionEnd={() => {
                    setSelectionBusy(false);
                    if (openInspectorAfterSelectionRef.current) {
                      openInspectorAfterSelectionRef.current = false;
                      openInspector();
                    }
                  }}
                  onNodeClick={() => {
                    setSelectedEdgeId(null);
                    openInspector();
                  }}
                  onEdgeClick={(event, edge) => {
                    event.stopPropagation();
                    setSelectedEdgeId(edge.id);
                    setNodes((current) => current.map((node) => ({ ...node, selected: false })));
                    openInspector();
                  }}
                  onPaneClick={() => {
                    setSelectedEdgeId(null);
                    setNodePicker(null);
                  }}
                  onPaneContextMenu={(event) => {
                    event.preventDefault();
                    setNodePicker({ x: event.clientX, y: event.clientY });
                  }}
                  onNodeContextMenu={(event) => {
                    event.preventDefault();
                    setNodePicker({ x: event.clientX, y: event.clientY });
                  }}
                  onEdgeContextMenu={(event) => {
                    event.preventDefault();
                    setNodePicker({ x: event.clientX, y: event.clientY });
                  }}
                  onNodeDoubleClick={(_, node) => auditionNode(node.id)}
                  deleteKeyCode={["Backspace", "Delete"]}
                  panOnDrag={[1]}
                  panActivationKeyCode="Space"
                  selectionOnDrag
                  selectionKeyCode={null}
                  multiSelectionKeyCode={["Shift", "Meta", "Control"]}
                  edgesFocusable
                  elevateEdgesOnSelect
                  defaultEdgeOptions={{ interactionWidth: 36, selectable: false, focusable: true }}
                  minZoom={CANVAS_MIN_ZOOM}
                  maxZoom={CANVAS_MAX_ZOOM}
                  fitViewOptions={FIT_ALL_OPTIONS}
                  proOptions={{ hideAttribution: true }}
                >
                  {canvasGrid ? <CanvasZoomGrid /> : null}
                  <FlowViewportBridge
                    canvasSelector=".canvas"
                    onCenterReady={registerFlowCenter}
                    nodeSyncKey={flowNodeSyncKey}
                    fitViewKey={viewportFitKey}
                    softFitKey={creativeSoftFitKey}
                  />
                  <Controls
                    className="flow-controls"
                    showInteractive={false}
                    showFitView={false}
                    fitViewOptions={FIT_ALL_OPTIONS}
                  >
                    <FitAllControl />
                    <GridControl
                      enabled={canvasGrid}
                      onToggle={() => {
                        setCanvasGrid((prev) => {
                          const next = !prev;
                          try {
                            localStorage.setItem("groovy-canvas-grid", next ? "1" : "0");
                          } catch {
                            /* ignore */
                          }
                          queueMicrotask(() =>
                            setStatus(next ? "Canvas grid + snap on (g)" : "Canvas grid off (g)"),
                          );
                          return next;
                        });
                      }}
                    />
                  </Controls>
                </ReactFlow>
                {nodePicker ? (
                  <CanvasNodePicker
                    clientX={nodePicker.x}
                    clientY={nodePicker.y}
                    studioDevMode={studioDevMode}
                    onClose={() => setNodePicker(null)}
                    onPick={(nodeType, flowPos) => {
                      setNodePicker(null);
                      void defaultWidgetsForNode(nodeType).then((widgets) => {
                        setWorkflow((prev) => {
                          if (!prev) return prev;
                          const { workflow: next, nodeId } = addNodeToWorkflow(
                            prev,
                            nodeType,
                            widgets,
                            flowPos,
                          );
                          pendingSelectionRef.current = new Set([nodeId]);
                          return next;
                        });
                        setLastJob(null);
                        setViewportFitKey((key) => key + 1);
                      });
                    }}
                  />
                ) : null}
                {nodeFinderOpen ? (
                  <CanvasNodeFinder
                    hits={nodes.map((node) => ({
                      id: node.id,
                      name: String((node.data as { label?: string } | undefined)?.label ?? node.id),
                    }))}
                    onClose={() => setNodeFinderOpen(false)}
                    onPick={(nodeId) => {
                      pendingSelectionRef.current = new Set([nodeId]);
                      setNodeFinderOpen(false);
                      setFoundNodeId(nodeId);
                      setNodes((current) =>
                        current.map((node) => ({ ...node, selected: node.id === nodeId })),
                      );
                      setSelectedEdgeId(null);
                      openInspector();
                    }}
                  />
                ) : null}
              </ReactFlowProvider>
            </CanvasErrorBoundary>
          </div>
          {!focusMode ? (
            <SidePanel
              side="right"
              label="Inspector"
              open={helperOpen}
              wide={selectionBusy ? wideAtSelectionStartRef.current : inspectorWide}
              selectionBusy={selectionBusy}
              onToggle={() => {
                setHelperOpen((prev) => {
                  if (prev) setInspectorWide(false);
                  return !prev;
                });
              }}
            >
              <NodeHelper
                node={selectedNode}
                selectedLink={selectedLink}
                onLinkColorChange={updateLinkColor}
                selectedNodes={selectedNodes}
                selectionOutputs={lastJob?.outputs ?? null}
                loadAudioChannels={loadAudioChannels}
                channelLayouts={channelLayouts}
                workflow={workflow}
                output={selectedInspectorOutput}
                previewUrl={selectedNodePreview}
                comparePair={comparePair}
                textComparePair={textComparePair}
                curveComparePair={curveComparePair}
                compareKind={compareKind}
                compareNote={compareNote}
                compareMissingRender={compareMissingRender}
                chainHops={chainHops}
                onSelectCompareHop={focusCompareHop}
                showCompare={selectedNodeIds.length === 2 && !selectionBusy}
                onWidgetChange={updateWidget}
                onDisconnectPort={disconnectPortCb}
                onDeleteLink={deleteSelectedLink}
                onSubgraphActiveChange={setInspectorWide}
                onApplyHelpExample={applyHelpExampleToCanvas}
                nodeSchemas={nodeSchemas}
                selectionBusy={selectionBusy}
                onBrowseModel={(nodeId, widget) => {
                  setModelPickTarget({ nodeId, widget });
                  openModelBrowser();
                }}
                onAudition={() => {
                  if (selectedNodeId) auditionNode(selectedNodeId);
                }}
                onCompareAudition={(nodeId) => auditionNode(nodeId)}
                onOpenCompliance={() => setComplianceOpen(true)}
                showAbout={inspectorAbout}
                showApiStatus={inspectorApiStatus}
                showStudioSettings={inspectorStudioSettings}
                settingsFocusInferenceNonce={settingsFocusInferenceNonce}
                showTemplateLicenses={inspectorTemplateLicenses}
                onSettingsChange={handleStudioSettingsChange}
                onForceRebuildNext={() => setForceRebuildNext(true)}
                renderIssue={selectedNodeId ? nodeIssues[selectedNodeId] : null}
                renderIssueDetail={
                  failedNodeId === selectedNodeId && lastJob?.status === "failed"
                    ? lastJob.error ?? null
                    : null
                }
              />
            </SidePanel>
          ) : null}
        </div>
        <RenderPreflightDialog
          open={Boolean(renderPreflight)}
          mode={renderPreflight?.mode ?? "warn"}
          preflight={
            renderPreflight?.preflight ?? {
              download: { known_mb: 0, unknown_models: [], already_installed: [] },
              peak_vram_gb: 0,
              render_time: {
                basis_audio_seconds: 60,
                low_seconds: 0,
                high_seconds: 0,
                confidence: "rough",
                note: "",
              },
              models: [],
              nodes: [],
              checks: [],
            }
          }
          issues={renderPreflight?.issues ?? []}
          onCancel={() => setRenderPreflight(null)}
          onContinue={
            renderPreflight?.mode === "warn"
              ? () => {
                  const pending = renderPreflight;
                  try {
                    sessionStorage.setItem(
                      preflightContinueSessionKey(pending.fingerprint),
                      pending.fingerprint,
                    );
                  } catch {
                    // ignore
                  }
                  setRenderPreflight(null);
                  void runRender(
                    pending.resume.targetNodeId,
                    pending.resume.renderAll,
                    pending.resume.autoAudition,
                    { skipPreflight: true },
                  );
                }
              : undefined
          }
          onOpenSettings={() => {
            setRenderPreflight(null);
            openStudioSettings({ focusInference: true });
          }}
          onOpenModelBrowser={() => {
            setRenderPreflight(null);
            openModelBrowser();
          }}
        />
        <InstallActivityBar
          installs={Object.values(activeInstalls)}
          onOpenBrowser={() => openModelBrowser()}
        />
        <RenderActivityBar
          running={running}
          nodeLabel={currentNodeLabel}
          message={downloadHint ?? renderMessage}
          progress={progress}
          startedAt={renderStartedAt}
          lastProgressAt={lastProgressAt}
          downloadingModel={Boolean(downloadHint)}
          cancelling={cancelling}
          onCancel={cancelRender}
        />
        <TransportBar
          previewUrl={selectedNodePreview}
          previewKind={previewKind}
          waveformPeaks={transportWaveform}
          waveformDuration={transportWaveformDuration}
          midiRoll={transportMidiRoll}
          emptyHint={transportEmptyHint}
          running={running}
          statusMessage={status}
          statusLeds={statusLeds}
          onRender={() => void runRender()}
          onRenderAll={() => void runRender(undefined, true)}
          onPlay={playSelectedNode}
          auditionNonce={auditionNonce}
          highlightRender={highlightRender}
          onPlaybackStarted={handlePlaybackStarted}
          onPlaybackFailed={handlePlaybackFailed}
        />
        {gatedAccessBannerId && !gatedAccessModelId ? (
          <div className="gated-access-banner" role="status">
            <span>
              {gatedAccessFor(gatedAccessBannerId)?.name ?? gatedAccessBannerId} needs Hugging Face access.
            </span>
            <button
              type="button"
              onClick={() => {
                setGatedAccessModelId(gatedAccessBannerId);
                setGatedAccessOpenKey((key) => key + 1);
              }}
            >
              Continue setup
            </button>
          </div>
        ) : null}
        {gatedAccessModelId ? (
          <GatedModelAccessGuide
            modelId={gatedAccessModelId}
            reason={gatedAccessReason}
            openKey={gatedAccessOpenKey}
            forceOpen
            docked
            onClose={() => setGatedAccessModelId(null)}
            onReady={() => {
              setGatedAccessBannerId(null);
              setGatedAccessReason(null);
              setStatus("Ready — Render, then Play the cached preview");
            }}
            onOpenSettings={openStudioSettings}
          />
        ) : null}
        <ModelBrowser
          open={modelBrowserOpen}
          onClose={() => {
            setModelBrowserOpen(false);
            setModelBrowserLaunch(null);
            setModelPickTarget(null);
          }}
          onSelectModel={handleModelSelect}
          onDropModel={handleDropModel}
          onApplyWorkflow={applyGeneratedWorkflow}
          onOpenCompliance={() => setComplianceOpen(true)}
          onInstallActivity={reportInstallActivity}
          launch={modelBrowserLaunch}
          filterNodeType={
            modelPickTarget
              ? workflow?.nodes.find((node) => node.id === modelPickTarget.nodeId)?.type ?? null
              : null
          }
        />
        <ComplianceDrawer
          open={complianceOpen}
          workflow={workflow}
          nodeSchemas={nodeSchemas}
          outputs={lastJob?.outputs}
          targetNodeId={selectedNodeId}
          onClose={() => setComplianceOpen(false)}
          onBrowseModels={handleBrowseModelsFromCompliance}
          onApplyModelSwap={handleApplyModelSwap}
          onApplyModelSwaps={handleApplyModelSwaps}
          fastPath={complianceFastPath}
          studioDevMode={studioDevMode}
          onInstallRenderAudition={installRenderAndAudition}
          onCancelInstall={stopFastPathInstall}
        />
        <OnboardingOverlay
          open={onboardingOpen}
          onClose={() => setOnboardingOpen(false)}
          onStartHello={() => void loadTemplate("podcast-denoise")}
        />
      </div>
      </TrajectoryEditContext.Provider>
      </PreviewVideoSizeContext.Provider>
    </AuditionContext.Provider>
  );
}
