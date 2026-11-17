"use client";

import { useEffect, useRef, useState } from "react";

import { wsUrl } from "@/lib/api";
import type { LiveSnapshot, TrafficPoint } from "@/lib/types";

export type ConnectionState = "connecting" | "open" | "closed";

const MAX_POINTS = 120;

/**
 * Subscribes to /ws/analytics. Data delivered here is SIMULATED (Phase 1) and is exposed with
 * its `source` label so the UI can never present it as a real network measurement.
 */
export function useAnalytics() {
  const [state, setState] = useState<ConnectionState>("connecting");
  const [snapshot, setSnapshot] = useState<LiveSnapshot | null>(null);
  const [points, setPoints] = useState<TrafficPoint[]>([]);
  const retry = useRef(0);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      setState("connecting");
      try {
        ws = new WebSocket(wsUrl("/ws/analytics"));
      } catch {
        setState("closed");
        return;
      }
      ws.onopen = () => {
        retry.current = 0;
        setState("open");
      };
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as LiveSnapshot;
          if (msg.type !== "snapshot") return;
          setSnapshot(msg);
          setPoints((prev) => [...prev, { t: msg.timestamp, pps: msg.pps, bps: msg.bps, flows: msg.flows }].slice(-MAX_POINTS));
        } catch {
          /* ignore malformed frames */
        }
      };
      ws.onclose = () => {
        setState("closed");
        if (disposed) return;
        const delay = Math.min(10000, 1000 * 2 ** retry.current++);
        timer = setTimeout(connect, delay);
      };
      ws.onerror = () => ws?.close();
    };

    connect();
    return () => {
      disposed = true;
      if (timer) clearTimeout(timer);
      ws?.close();
    };
  }, []);

  return { state, snapshot, points };
}
