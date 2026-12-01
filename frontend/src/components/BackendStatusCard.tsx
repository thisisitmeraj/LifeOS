"use client";

import { useEffect, useState } from "react";

import { checkBackendHealth } from "../lib/health";

type Status = "checking" | "connected" | "unreachable";

export function BackendStatusCard() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let cancelled = false;

    checkBackendHealth().then((ok) => {
      if (!cancelled) {
        setStatus(ok ? "connected" : "unreachable");
      }
    });

    return () => {
      cancelled = true;
    };
  }, []);

  const label =
    status === "checking"
      ? "Checking backend…"
      : status === "connected"
        ? "Backend connected"
        : "Backend not reachable";

  return (
    <p className="rounded-lg border border-zinc-200 bg-white px-4 py-3 text-sm">
      {label}
    </p>
  );
}
