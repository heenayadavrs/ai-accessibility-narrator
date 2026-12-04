"use client";

import type { Segment } from "@/lib/api";

type WordTs = { word: string; start_ms: number; end_ms: number };

type Props = {
  segments: Segment[];
  currentIndex: number;
  title?: string;
  activeWordMs?: number | null;
};

export function NarrationStage({ segments, currentIndex, title, activeWordMs = null }: Props) {
  if (!segments.length) {
    return (
      <section className="narration-stage narration-empty" aria-label="Narration stage">
        <div className="sound-bars" aria-hidden="true">
          <span />
          <span />
          <span />
          <span />
          <span />
        </div>
        <h3>Your narration will appear here</h3>
        <p>Choose a source, then listen as each section is highlighted.</p>
      </section>
    );
  }

  return (
    <section className="narration-stage" aria-label="Narration stage">
      <div className="narration-meta">
        {title ? <span>{title}</span> : null}
        <span aria-hidden="true">
          {String(currentIndex + 1).padStart(2, "0")} / {String(segments.length).padStart(2, "0")}
        </span>
      </div>
      <div className="segment-list" role="list">
        {segments.map((seg, i) => {
          const words = (seg.word_timestamps || []) as WordTs[];
          const showWords = i === currentIndex && words.length > 0 && activeWordMs != null;
          return (
            <p
              key={`${seg.index}-${i}`}
              role="listitem"
              className="segment"
              aria-current={i === currentIndex ? "true" : undefined}
              data-type={seg.type}
              id={seg.section_id ? `section-${seg.section_id}` : undefined}
            >
              <span className="segment-type">{seg.type}</span>
              {showWords
                ? words.map((w, wi) => (
                    <span
                      key={wi}
                      className={
                        activeWordMs! >= w.start_ms && activeWordMs! < w.end_ms ? "word-active" : undefined
                      }
                    >
                      {w.word}{" "}
                    </span>
                  ))
                : seg.text}
            </p>
          );
        })}
      </div>
    </section>
  );
}
