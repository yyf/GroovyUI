import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchModelCard,
  fetchStudioSettings,
  installModelWithProgress,
  updateStudioSettings,
} from "../api";
import {
  gatedAccessAckKey,
  gatedAccessFor,
  gatedModelPageUrl,
} from "../gatedModelAccess";

type Props = {
  modelId: string;
  reason?: string | null;
  openKey?: number;
  forceOpen?: boolean;
  docked?: boolean;
  onClose?: () => void;
  onReady?: () => void;
  onOpenSettings: () => void;
};

function readAck(modelId: string): boolean {
  try {
    return localStorage.getItem(gatedAccessAckKey(modelId)) === "1";
  } catch {
    return false;
  }
}

function writeAck(modelId: string): void {
  try {
    localStorage.setItem(gatedAccessAckKey(modelId), "1");
  } catch {
    // Private mode can block localStorage; the checklist still works for this session.
  }
}

export default function GatedModelAccessGuide({
  modelId,
  reason,
  openKey = 0,
  forceOpen = false,
  docked = false,
  onClose,
  onReady,
  onOpenSettings,
}: Props) {
  const panelClass = docked
    ? "gated-access gated-access--dock"
    : "gated-access gated-access--inline";
  const access = gatedAccessFor(modelId);
  const [agreed, setAgreed] = useState(() => readAck(modelId));
  const [tokenSet, setTokenSet] = useState(false);
  const [statusReady, setStatusReady] = useState(false);
  const [tokenSource, setTokenSource] = useState<string | null>(null);
  const [tokenDraft, setTokenDraft] = useState("");
  const [installed, setInstalled] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savingToken, setSavingToken] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [justReady, setJustReady] = useState(false);
  const panelRef = useRef<HTMLElement | null>(null);

  const refresh = useCallback(async () => {
    const [settings, card] = await Promise.all([
      fetchStudioSettings(),
      fetchModelCard(modelId).catch(() => null),
    ]);
    setTokenSet(Boolean(settings.hf_token_set));
    setTokenSource(settings.hf_token_source);
    setInstalled(card?.install_status === "ready");
    setStatusReady(true);
  }, [modelId]);

  useEffect(() => {
    setAgreed(readAck(modelId));
    setDismissed(false);
    setJustReady(false);
    setStatusReady(false);
    setError(null);
    void refresh().catch(() => {
      setStatusReady(true);
      setError("Could not read model access status. Check that the studio API is running.");
    });
  }, [modelId, openKey, refresh]);

  useEffect(() => {
    if (!statusReady) return;
    panelRef.current?.scrollIntoView({ block: "nearest" });
  }, [modelId, openKey, statusReady, dismissed]);

  if (!access) return null;

  const pageUrl = gatedModelPageUrl(access);
  const setupComplete = statusReady && agreed && tokenSet && installed;
  const ready = agreed && tokenSet && installed;

  const saveToken = async () => {
    const value = tokenDraft.trim();
    if (!value) return;
    setSavingToken(true);
    setError(null);
    try {
      const settings = await updateStudioSettings({ hf_token: value });
      setTokenDraft("");
      setTokenSet(Boolean(settings.hf_token_set));
      setTokenSource(settings.hf_token_source);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the Hugging Face token.");
    } finally {
      setSavingToken(false);
    }
  };

  const install = async () => {
    setInstalling(true);
    setError(null);
    setProgress(0);
    try {
      await installModelWithProgress(modelId, (state) => {
        setProgress(state.progress ?? null);
      });
      setInstalled(true);
      await refresh();
      setJustReady(true);
      onReady?.();
    } catch (err) {
      setInstalled(false);
      setError(
        err instanceof Error
          ? err.message
          : "Install failed. Accept the agreement, save the token, then retry.",
      );
    } finally {
      setInstalling(false);
    }
  };

  if (!statusReady) {
    return (
      <section ref={panelRef} className={panelClass} aria-label="Hugging Face access">
        <p className="gated-access__kicker">Hugging Face access</p>
        <p className="gated-access__lede">Checking access for {access.name}…</p>
      </section>
    );
  }

  if (setupComplete && !forceOpen && !justReady && !reason) return null;

  if (justReady) {
    return (
      <section ref={panelRef} className={panelClass} aria-label="Hugging Face access">
        <p className="gated-access__kicker">Hugging Face access</p>
        <p className="gated-access__lede">
          {access.name} is ready. Render, then Play auditions the cached result.
        </p>
      </section>
    );
  }

  if (dismissed) {
    return (
      <section ref={panelRef} className={`${panelClass} gated-access--compact`} aria-label="Hugging Face access">
        <p className="gated-access__lede">{access.name} needs Hugging Face access before Render.</p>
        <button type="button" onClick={() => setDismissed(false)}>
          Set up access
        </button>
      </section>
    );
  }

  return (
    <section ref={panelRef} className={panelClass} aria-label="Hugging Face access">
      <p className="gated-access__kicker">Hugging Face access</p>
      <h3>{access.name}</h3>
      <p className="gated-access__lede">
        This model is gated. Accept the {access.agreement} and {access.extraTerms} on Hugging Face,
        using the same account as the token GroovyUI will use. Weights download on the first Render.
      </p>
      {reason ? <p className="gated-access__reason">{reason}</p> : null}

      <ol className="gated-access__steps">
        <li className={agreed ? "gated-access__step gated-access__step--done" : "gated-access__step"}>
          <div>
            <strong>1. Agree on Hugging Face</strong>
            <p>Open the model page, sign in, and click Agree.</p>
          </div>
          <div className="gated-access__actions">
            <a href={pageUrl} target="_blank" rel="noreferrer">
              Open agreement
            </a>
            <button
              type="button"
              onClick={() => {
                writeAck(modelId);
                setAgreed(true);
              }}
            >
              {agreed ? "Agreed" : "I accepted it"}
            </button>
          </div>
        </li>

        <li className={tokenSet ? "gated-access__step gated-access__step--done" : "gated-access__step"}>
          <div>
            <strong>2. Token from that account</strong>
            <p>
              {tokenSet
                ? tokenSource === "environment"
                  ? "Using HF_TOKEN from the environment. It must belong to the account that accepted the agreement."
                  : "A Hugging Face token is saved. It must belong to the account that accepted the agreement."
                : "Create a read token on that account, then paste it here. It stays in local settings."}
            </p>
            {!tokenSet ? (
              <label className="gated-access__token">
                HF token
                <input
                  type="password"
                  autoComplete="off"
                  placeholder="hf_…"
                  value={tokenDraft}
                  onChange={(event) => setTokenDraft(event.target.value)}
                />
              </label>
            ) : null}
          </div>
          <div className="gated-access__actions">
            <a href="https://huggingface.co/settings/tokens" target="_blank" rel="noreferrer">
              Create token
            </a>
            {!tokenSet ? (
              <button type="button" disabled={!tokenDraft.trim() || savingToken} onClick={() => void saveToken()}>
                {savingToken ? "Saving…" : "Save token"}
              </button>
            ) : (
              <button type="button" onClick={onOpenSettings}>
                Open Settings
              </button>
            )}
          </div>
        </li>

        <li className={installed ? "gated-access__step gated-access__step--done" : "gated-access__step"}>
          <div>
            <strong>3. Install {access.name}</strong>
            <p>
              {installed
                ? "Model packages are installed. Weights download on the first real Render."
                : !agreed
                  ? "Accept the agreement first. Install then pulls the runtime."
                  : !tokenSet
                    ? "Save the token first. Install then pulls the runtime."
                    : "Install pulls the runtime. The first real Render downloads the gated weights."}
            </p>
            {installing && progress != null ? (
              <p className="gated-access__progress">Installing {Math.round(progress * 100)}%</p>
            ) : null}
          </div>
          <div className="gated-access__actions">
            <button
              type="button"
              disabled={installing || installed || !tokenSet || !agreed}
              onClick={() => void install()}
            >
              {installed ? "Installed" : installing ? "Installing…" : "Install"}
            </button>
          </div>
        </li>
      </ol>

      {error ? <p className="gated-access__error">{error}</p> : null}

      <div className="gated-access__footer">
        <button
          type="button"
          onClick={() => {
            setDismissed(true);
            onClose?.();
          }}
        >
          Later
        </button>
        <button
          type="button"
          className="gated-access__continue"
          disabled={!ready}
          onClick={() => {
            onReady?.();
            onClose?.();
          }}
        >
          Continue
        </button>
      </div>
      <p className="gated-access__hint">
        {ready
          ? "Access is set. Render, then Play auditions the cached result."
          : "Stay on this node. After access is set, edit the prompt if you want, then Render."}
      </p>
    </section>
  );
}
