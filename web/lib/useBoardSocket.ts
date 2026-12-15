"use client";
import { useEffect, useRef, useState } from "react";
import { getToken } from "./api";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const WS_BASE = BASE.replace(/^http/, "ws");

export type BoardEvent = { type: string; task_id: number; by: number; from?: string; to?: string };

export function useBoardSocket(projectId: number | null, onEvent: (e: BoardEvent) => void) {
  const [connected, setConnected] = useState(false);
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (projectId === null) return;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let ping: ReturnType<typeof setInterval> | undefined;
    let attempt = 0;
    let closed = false;

    const open = () => {
      const token = getToken();
      if (!token) return;
      socket = new WebSocket(`${WS_BASE}/ws/projects/${projectId}?token=${encodeURIComponent(token)}`);
      socket.onopen = () => {
        attempt = 0;
        setConnected(true);
        ping = setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send("ping"), 25000);
      };
      socket.onmessage = (m) => {
        try { handler.current(JSON.parse(m.data)); } catch {}
      };
      socket.onclose = (ev) => {
        setConnected(false);
        clearInterval(ping);
        if (closed || ev.code === 4401 || ev.code === 4403) return;
        timer = setTimeout(open, Math.min(30000, 1000 * 2 ** attempt++));
      };
    };

    open();
    return () => {
      closed = true;
      clearTimeout(timer);
      clearInterval(ping);
      socket?.close();
      setConnected(false);
    };
  }, [projectId]);

  return connected;
}
