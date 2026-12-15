/**
 * Four-item OSS / commercial clearance checklist for Compliance License +
 * Model Browser (Model / OSS / Commercial / Why). Templates stay in the
 * internal catalog MD only — not in these UI surfaces.
 */
import type { ModelCard } from "./types";
import { templatesForModel } from "./modelTemplateUsage";

export type ClearanceChecklist = {
  model: string;
  /** Catalog MD / tooling only — omitted from Compliance + Model Browser UI. */
  templates: string;
  oss: "okay" | "not okay";
  oss_ok: boolean;
  commercial: "okay" | "not okay";
  commercial_ok: boolean;
  why: string;
};

const PLACEHOLDER_MARKERS = ["placeholder", "unknown", "n/a", "none", "tbd"];

export function ossOkForSpdx(spdx: string | undefined | null): boolean {
  if (!spdx?.trim()) return false;
  const low = spdx.trim().toLowerCase();
  return !PLACEHOLDER_MARKERS.some((m) => low.includes(m));
}

function ossOkForLicense(license: ModelCard["license"] | undefined): boolean {
  return ossOkForSpdx(license?.spdx);
}

function whyForLicense(license: ModelCard["license"] | undefined): string {
  if (!license) return "Unknown license — do not claim clearance.";
  const notes = license.notes?.trim();
  if (notes) return notes;

  const parts: string[] = [];
  const spdx = license.spdx.trim();
  const code = license.code_spdx?.trim();
  if (code && code !== spdx) {
    parts.push(`Code ${code}; weights ${spdx}.`);
  } else {
    parts.push(`${spdx}.`);
  }
  if (license.attribution_required) {
    parts.push("Attribution required in Compliance and deliverables.");
  }
  if (license.commercial_ok) {
    parts.push("Commercial use allowed under recorded terms.");
  } else {
    parts.push("Not cleared for commercial use — swap or disclose before shipping.");
  }
  return parts.join(" ");
}

/** Templates label for catalog tooling (not shown in Compliance / Model Browser). */
export function templatesLabelForModel(model: Pick<ModelCard, "id" | "compatible_nodes">): string {
  const tpls = templatesForModel(model.id);
  if (tpls.length) return tpls.join("; ");
  const nodes = model.compatible_nodes ?? [];
  if (nodes.length) return `catalog · nodes: ${nodes.join(", ")}`;
  return "—";
}

export function clearanceChecklistForModel(
  model: Pick<ModelCard, "id" | "license" | "compatible_nodes">,
  templatesOverride?: string,
): ClearanceChecklist {
  const license = model.license;
  const oss_ok = ossOkForLicense(license);
  const commercial_ok = Boolean(license?.commercial_ok);
  return {
    model: model.id,
    templates: (templatesOverride ?? templatesLabelForModel(model)).trim() || "—",
    oss: oss_ok ? "okay" : "not okay",
    oss_ok,
    commercial: commercial_ok ? "okay" : "not okay",
    commercial_ok,
    why: whyForLicense(license),
  };
}

/** Fallback when license-scan API predates clearance fields (stale server). */
export function clearanceFromLicenseRow(row: {
  component: string;
  component_id?: string;
  kind: string;
  license_spdx: string;
  commercial_ok: boolean;
  attribution_required?: boolean;
  oss?: string;
  commercial?: string;
  why?: string;
}): Pick<ClearanceChecklist, "model" | "oss" | "commercial" | "why"> {
  const model = row.component_id || row.component;
  if (row.oss && row.commercial && row.why) {
    return {
      model,
      oss: row.oss === "okay" ? "okay" : "not okay",
      commercial: row.commercial === "okay" ? "okay" : "not okay",
      why: row.why,
    };
  }
  const oss_ok = row.kind === "model" ? ossOkForSpdx(row.license_spdx) : true;
  const commercial_ok = Boolean(row.commercial_ok);
  const why =
    row.why ||
    (row.kind === "node"
      ? "Built-in node under Apache-2.0 (app license)."
      : row.kind === "asset"
        ? "User-owned asset — confirm your own rights before commercial use."
        : `${row.license_spdx}. ${
            commercial_ok
              ? "Commercial use allowed under recorded terms."
              : "Not cleared for commercial use — swap or disclose before shipping."
          }${row.attribution_required ? " Attribution required." : ""}`);
  return {
    model,
    oss: oss_ok ? "okay" : "not okay",
    commercial: commercial_ok ? "okay" : "not okay",
    why,
  };
}

/** Ordered rows for Model Browser license block (no Templates). */
export function clearanceChecklistRows(check: ClearanceChecklist): Array<{ label: string; value: string }> {
  return [
    { label: "Model", value: check.model },
    { label: "OSS", value: check.oss },
    { label: "Commercial", value: check.commercial },
    { label: "Why / what to do", value: check.why },
  ];
}
