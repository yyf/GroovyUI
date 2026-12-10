/** Hugging Face gated models that need an agreement walkthrough before first use. */

export type GatedModelAccess = {
  modelId: string;
  name: string;
  hfRepo: string;
  agreement: string;
  extraTerms: string;
};

export const GATED_MODEL_ACCESS: Record<string, GatedModelAccess> = {
  "stable-audio-3-small-music": {
    modelId: "stable-audio-3-small-music",
    name: "Stable Audio 3 Small Music",
    hfRepo: "stabilityai/stable-audio-3-small-music",
    agreement: "Stability AI Community License",
    extraTerms: "Gemma Terms of Use",
  },
  "stable-audio-3-small-sfx": {
    modelId: "stable-audio-3-small-sfx",
    name: "Stable Audio 3 Small SFX",
    hfRepo: "stabilityai/stable-audio-3-small-sfx",
    agreement: "Stability AI Community License",
    extraTerms: "Gemma Terms of Use",
  },
};

export function gatedAccessFor(modelId: string): GatedModelAccess | null {
  return GATED_MODEL_ACCESS[modelId] ?? null;
}

export function gatedModelPageUrl(access: GatedModelAccess): string {
  return `https://huggingface.co/${access.hfRepo}`;
}

export function firstGatedModelId(workflow: {
  nodes: Array<{ id?: string; widgets?: Record<string, unknown> }>;
}): string | null {
  return firstGatedModelNode(workflow)?.modelId ?? null;
}

export function firstGatedModelNode(workflow: {
  nodes: Array<{ id?: string; widgets?: Record<string, unknown> }>;
}): { nodeId: string | null; modelId: string } | null {
  for (const node of workflow.nodes) {
    const model = node.widgets?.model;
    if (typeof model === "string" && gatedAccessFor(model)) {
      return { nodeId: node.id ?? null, modelId: model };
    }
    const lora = node.widgets?.lora;
    if (typeof lora === "string" && gatedAccessFor(lora)) {
      return { nodeId: node.id ?? null, modelId: lora };
    }
  }
  return null;
}

export function nodeIdForGatedModel(
  workflow: { nodes: Array<{ id?: string; widgets?: Record<string, unknown> }> },
  modelId: string,
): string | null {
  for (const node of workflow.nodes) {
    if (node.widgets?.model === modelId || node.widgets?.lora === modelId) {
      return node.id ?? null;
    }
  }
  return null;
}

export function looksLikeGatedAccessError(message: string | null | undefined): boolean {
  const text = (message ?? "").toLowerCase();
  if (!text) return false;
  return (
    text.includes("gated") ||
    text.includes("401") ||
    text.includes("403") ||
    text.includes("accept the") ||
    text.includes("community license") ||
    text.includes("hf token") ||
    text.includes("hugging face denied") ||
    text.includes("huggingface") && text.includes("denied")
  );
}

export function gatedAccessAckKey(modelId: string): string {
  return `groovy-gated-access-ack:${modelId}`;
}
