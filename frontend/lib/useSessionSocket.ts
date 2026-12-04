"use client";

import { useEffect, useRef, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type SessionEvent = {
  id: number;
  type: string;
  payload: Record<string, unknown>;
};

export function useSessionSocket(sessionId: string | null, onEvent?: (ev: SessionEvent) => void) {
  const [status, setStatus] = useState<"idle" | "open" | "reconnecting" | "closed">("idle");
  const lastId = useRef(0);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!sessionId) return;
    let closed = false;
    let ws: WebSocket | null = null;
    let retry = 0;

    function connect() {
      if (closed) return;
      setStatus(retry ? "reconnecting" : "open");
      const base = API_BASE.replace(/^http/, "ws");
      ws = new WebSocket(`${base}/ws/sessions/${sessionId}?last_event_id=${lastId.current}`);
      ws.onopen = () => {
        retry = 0;
        setStatus("open");
        ws?.send(JSON.stringify({ last_event_id: lastId.current }));
      };
      ws.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data) as SessionEvent;
          lastId.current = data.id;
          onEventRef.current?.(data);
        } catch {
          /* ignore */
        }
      };
      ws.onclose = () => {
        setStatus("reconnecting");
        const delay = Math.min(8000, 500 * 2 ** retry);
        retry += 1;
        setTimeout(connect, delay);
      };
    }

    connect();
    return () => {
      closed = true;
      setStatus("closed");
      ws?.close();
    };
  }, [sessionId]);

  return { status, lastEventId: lastId.current };
}
