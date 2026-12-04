"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Segment } from "./api";

export type PlayerState = {
  index: number;
  playing: boolean;
  rate: number;
  statusText: string;
};

export function useNarrationPlayer(segments: Segment[]) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [statusText, setStatusText] = useState("Ready");
  const [activeWordMs, setActiveWordMs] = useState<number | null>(null);
  const resumeMs = useRef(0);

  const total = segments.length;

  const loadAndPlay = useCallback(
    async (i: number) => {
      if (!segments.length) return;
      const seg = segments[i];
      if (!seg?.audio_url) {
        setStatusText("No audio for this segment");
        return;
      }
      if (!audioRef.current) {
        audioRef.current = new Audio();
      }
      const audio = audioRef.current;
      audio.pause();
      audio.src = seg.audio_url;
      audio.playbackRate = rate;
      setIndex(i);
      setStatusText(`Playing section ${i + 1} of ${total}`);
      const onTime = () => {
        const ms = Math.floor((audio.currentTime || 0) * 1000);
        resumeMs.current = ms;
        setActiveWordMs(ms);
      };
      audio.ontimeupdate = onTime;
      try {
        if (resumeMs.current > 0 && i === index) {
          audio.currentTime = resumeMs.current / 1000;
        }
        await audio.play();
        setPlaying(true);
      } catch {
        setPlaying(false);
        setStatusText("Playback blocked — press Play");
      }
    },
    [segments, rate, total, index]
  );

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    const onEnded = () => {
      setPlaying(false);
      if (index < total - 1) {
        void loadAndPlay(index + 1);
      } else {
        setStatusText("Finished narration");
      }
    };
    audio.addEventListener("ended", onEnded);
    return () => audio.removeEventListener("ended", onEnded);
  }, [index, total, loadAndPlay]);

  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.playbackRate = rate;
    }
  }, [rate]);

  useEffect(() => {
    // Reset when segments change
    setIndex(0);
    setPlaying(false);
    setStatusText(segments.length ? `Loaded ${segments.length} segments` : "Ready");
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.removeAttribute("src");
    }
  }, [segments]);

  const play = useCallback(() => {
    void loadAndPlay(index);
  }, [loadAndPlay, index]);

  const pause = useCallback(() => {
    if (audioRef.current) {
      resumeMs.current = Math.floor(audioRef.current.currentTime * 1000);
      audioRef.current.pause();
    }
    setPlaying(false);
    setStatusText("Paused");
  }, []);

  const bargeIn = useCallback(async () => {
    pause();
    // Cancel pending server synthesis when user barges in
    try {
      const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      // Best-effort: clients may pass last job via custom event later
      void API_BASE;
    } catch {
      /* ignore */
    }
  }, [pause]);

  const toggle = useCallback(() => {
    if (playing) pause();
    else play();
  }, [playing, pause, play]);

  const next = useCallback(() => {
    if (index < total - 1) void loadAndPlay(index + 1);
  }, [index, total, loadAndPlay]);

  const prev = useCallback(() => {
    if (index > 0) void loadAndPlay(index - 1);
    else void loadAndPlay(0);
  }, [index, loadAndPlay]);

  const playAnswer = useCallback(
    async (url: string) => {
      if (!audioRef.current) audioRef.current = new Audio();
      const audio = audioRef.current;
      audio.pause();
      audio.src = url;
      audio.playbackRate = rate;
      setStatusText("Playing answer");
      try {
        await audio.play();
        setPlaying(true);
      } catch {
        setPlaying(false);
      }
    },
    [rate]
  );

  return {
    index,
    playing,
    rate,
    setRate,
    statusText,
    activeWordMs,
    play,
    pause,
    bargeIn,
    toggle,
    next,
    prev,
    playAnswer,
    total,
  };
}
