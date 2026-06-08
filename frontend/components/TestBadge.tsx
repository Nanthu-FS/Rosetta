"use client";

import clsx from "clsx";
import type { TestResult } from "@/lib/types";

export function TestBadge({ result }: { result: TestResult | null }) {
  if (!result) {
    return (
      <span className="mono rounded-full border border-line px-2.5 py-1 text-[11px] text-fog-1">
        no run yet
      </span>
    );
  }
  const ok = result.success;
  return (
    <span
      className={clsx(
        "mono inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-[11px]",
        ok ? "border-verify/40 bg-verify/10 text-verify" : "border-fail/40 bg-fail/10 text-fail",
      )}
    >
      <span className={clsx("h-1.5 w-1.5 rounded-full", ok ? "bg-verify" : "bg-fail")} />
      {result.passed}/{result.total || "?"} passing
      {result.failed > 0 && ` · ${result.failed} failed`}
      {result.errors > 0 && ` · ${result.errors} err`}
    </span>
  );
}

export function CaseGrid({ result }: { result: TestResult | null }) {
  if (!result || !Object.keys(result.cases).length) return null;
  return (
    <div className="flex flex-wrap gap-1.5 px-4 pb-3">
      {Object.entries(result.cases).map(([name, status]) => (
        <span
          key={name}
          title={`${name}: ${status}`}
          className={clsx(
            "mono rounded px-1.5 py-0.5 text-[10px]",
            status === "passed" && "bg-verify/10 text-verify",
            status === "failed" && "bg-fail/10 text-fail",
            status === "error" && "bg-warn/10 text-warn",
          )}
        >
          {name.replace(/^test_/, "")}
        </span>
      ))}
    </div>
  );
}
