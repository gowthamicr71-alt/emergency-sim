// src/useSimSocket.js — one WebSocket, the latest snapshot, a KPI history and reconnects.
import { useEffect, useRef, useState } from "react";
import { WS_URL } from "./api.js";

const HISTORY_POINTS = 300;
const MAX_RETRY_MS = 10000;

export function useSimSocket() {
  const [snap, setSnap] = useState(null);
  const [history, setHistory] = useState([]);
  const [status, setStatus] = useState("connecting"); // connecting | open | closed
  const lastStrategy = useRef(null);

  useEffect(() => {
    let ws;
    let alive = true;
    let retryTimer;
    let attempt = 0;

    const connect = () => {
      setStatus("connecting");
      ws = new WebSocket(WS_URL);
      ws.onopen = () => {
        attempt = 0;
        setStatus("open");
      };
      ws.onmessage = (e) => {
        let s;
        try {
          s = JSON.parse(e.data);
        } catch {
          return; // ignore a malformed frame rather than crash the page
        }
        setSnap(s);
        // A new strategy means a new run: start the charts again.
        const fresh = lastStrategy.current !== null && lastStrategy.current !== s.strategy;
        lastStrategy.current = s.strategy;
        setHistory((h) => {
          const base = fresh ? [] : h;
          const point = { hour: +(s.sim_time / 3600).toFixed(3), ...s.kpis };
          if (base.length && base[base.length - 1].hour === point.hour) return base;
          return [...base.slice(-(HISTORY_POINTS - 1)), point];
        });
      };
      ws.onclose = () => {
        setStatus("closed");
        if (!alive) return;
        // Exponential back-off: 1 s, 2 s, 4 s ... up to 10 s.
        const delay = Math.min(1000 * 2 ** attempt, MAX_RETRY_MS);
        attempt += 1;
        retryTimer = setTimeout(connect, delay);
      };
      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      // React dev mode runs effects twice; always close the old socket.
      alive = false;
      clearTimeout(retryTimer);
      if (ws) ws.close();
    };
  }, []);

  return { snap, history, status };
}
