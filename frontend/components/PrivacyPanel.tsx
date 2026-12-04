"use client";

import { useEffect, useState } from "react";
import {
  fetchHealth,
  getPreferredMode,
  setPreferredMode,
  type HealthResponse,
  type InferenceMode,
} from "@/lib/api";

type Props = {
  onModeChange?: (mode: InferenceMode) => void;
};

export function PrivacyPanel({ onModeChange }: Props) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<InferenceMode>("local");

  useEffect(() => {
    setMode(getPreferredMode());
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function check(retries = 3) {
      for (let i = 0; i < retries; i++) {
        try {
          const h = await fetchHealth();
          if (!cancelled) {
            setHealth(h);
            setError(null);
          }
          return;
        } catch {
          if (i < retries - 1) {
            await new Promise((r) => setTimeout(r, 800));
          }
        }
      }
      if (!cancelled) setError("Backend unreachable");
    }

    void check();
    return () => {
      cancelled = true;
    };
  }, []);

  function toggleMode() {
    const next: InferenceMode = mode === "local" ? "cloud" : "local";
    setMode(next);
    setPreferredMode(next);
    onModeChange?.(next);
  }

  const isLocal = mode === "local";
  const readyCount = health?.models.filter((model) => model.ready).length ?? 0;

  return (
    <section className="privacy-panel" aria-label="Privacy and runtime status">
      <div className="privacy-icon" aria-hidden="true">
        ◇
      </div>
      <div>
        <strong>{isLocal ? "Private by design" : "Cloud mode (opt-in)"}</strong>
        <span>
          {isLocal
            ? `Images stay on this machine · ${readyCount}/${health?.models.length ?? 0} engines ready`
            : "Session may send content to the configured cloud provider API"}
        </span>
        <button type="button" className="fixture-link" onClick={toggleMode} aria-pressed={!isLocal}>
          {isLocal ? "Switch to cloud (opt-in)" : "Switch to local (offline)"}
        </button>
      </div>
      <span className={isLocal ? "privacy-check ok" : "privacy-check error"} aria-hidden="true">
        {isLocal ? "✓" : "!"}
      </span>
      {error ? <span className="sr-only">{error}</span> : null}
    </section>
  );
}
