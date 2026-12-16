import type { Workflow } from "../types";
import { CLAUDE_UX_ENABLED } from "../claudeFeatures";
import StudioSettingsMenu, { type StudioSettingsMenuProps } from "./StudioSettingsMenu";
import TemplateSelector from "./TemplateSelector";
import WorkflowGenerateButton from "./WorkflowGenerateButton";

import type { TemplateListItem } from "../api";

type Props = {
  templates: TemplateListItem[];
  selectedTemplateId: string;
  onSelectTemplate: (templateId: string) => void;
  onDeleteUserTemplate?: (templateId: string) => void | Promise<void>;
  studioDevMode?: boolean;
  onApplyWorkflow: (workflow: Workflow) => void;
  onGenerateTaskStart?: () => void;
  generateOpenNonce?: number;
  complianceWarnings: number;
  inferenceStubActive?: boolean;
  onStubInferenceClick?: () => void;
  onModelBrowser: () => void;
  onCompliance: () => void;
  onShareWorkflow: () => void;
  onAbout: () => void;
  onApiStatus: () => void;
  workflowBarOpen: boolean;
  onToggleWorkflowBar: () => void;
  settings: Omit<
    StudioSettingsMenuProps,
    | "onModelBrowser"
    | "onCompliance"
    | "complianceWarnings"
    | "workflowBarOpen"
    | "onToggleWorkflowBar"
    | "onAbout"
    | "onApiStatus"
  >;
};

export default function StudioTopBar({
  templates,
  selectedTemplateId,
  onSelectTemplate,
  onDeleteUserTemplate,
  studioDevMode = false,
  onApplyWorkflow,
  onGenerateTaskStart,
  generateOpenNonce = 0,
  complianceWarnings,
  inferenceStubActive = false,
  onStubInferenceClick,
  onModelBrowser,
  onCompliance,
  onShareWorkflow,
  onAbout,
  onApiStatus,
  workflowBarOpen,
  onToggleWorkflowBar,
  settings,
}: Props) {
  const open = workflowBarOpen;

  return (
    <header className={`top-bar${open ? " top-bar--open" : ""}`}>
      <button
        type="button"
        className="top-bar__brand"
        onClick={onAbout}
        title="About GroovyUI"
        aria-label="About GroovyUI"
      >
        GroovyUI
      </button>

      <div className={`top-bar__content${open ? "" : " top-bar__content--collapsed"}`}>
        <div className="top-bar__drawer">
          <TemplateSelector
            templates={templates}
            selectedId={selectedTemplateId}
            onSelect={onSelectTemplate}
            onDeleteUserTemplate={onDeleteUserTemplate}
            studioDevMode={studioDevMode}
          />
          {CLAUDE_UX_ENABLED ? (
            <WorkflowGenerateButton
              onApply={onApplyWorkflow}
              onTaskStart={onGenerateTaskStart}
              openNonce={generateOpenNonce}
            />
          ) : null}
          <button
            type="button"
            className="top-bar__tool"
            onClick={onModelBrowser}
            title="Model Browser (⌘K / Ctrl+K)"
            aria-keyshortcuts="Meta+K Control+K"
          >
            Model Browser
            <kbd className="workflow-generate__kbd">⌘K</kbd>
          </button>
        </div>
        <div className="top-bar__tools">
          {inferenceStubActive ? (
            <button
              type="button"
              className="top-bar__stub-pill"
              title="Stub inference is active — AI nodes use stand-ins, not real weights. Click to open Settings → Inference."
              onClick={onStubInferenceClick}
            >
              Stub inference
            </button>
          ) : null}
          <button
            type="button"
            className={`top-bar__tool${complianceWarnings > 0 ? " top-bar__tool--warn" : ""}`}
            onClick={onCompliance}
            title="License, provenance, authenticity, and disclosure (⌘E / Ctrl+E)"
            aria-keyshortcuts="Meta+E Control+E"
          >
            Compliance{complianceWarnings > 0 ? ` (${complianceWarnings})` : ""}
            <kbd className="workflow-generate__kbd">⌘E</kbd>
          </button>
          <button
            type="button"
            className="top-bar__tool"
            onClick={onShareWorkflow}
            title="Save workflow JSON (⌘S / Ctrl+S; defaults to workspace/share)"
            aria-keyshortcuts="Meta+S Control+S"
          >
            Share
            <kbd className="workflow-generate__kbd">⌘S</kbd>
          </button>
        </div>
      </div>

      <button
        type="button"
        className="top-bar__tab top-bar__tab--center"
        onClick={onToggleWorkflowBar}
        aria-expanded={open}
        title={open ? "Hide workflow bar" : "Show workflow bar"}
      >
        <span className="top-bar__tab-label">Workflow</span>
      </button>

      <StudioSettingsMenu
        {...settings}
        studioDevMode={studioDevMode}
        workflowBarOpen={workflowBarOpen}
        onToggleWorkflowBar={onToggleWorkflowBar}
        onAbout={onAbout}
        onApiStatus={onApiStatus}
      />
    </header>
  );
}
