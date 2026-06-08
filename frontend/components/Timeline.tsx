"use client";

import clsx from "clsx";
import {
  ScanLine,
  FlaskConical,
  ArrowLeftRight,
  Wrench,
  PlayCircle,
  CheckCircle2,
  XCircle,
  Loader2,
} from "lucide-react";
import type { Phase, TimelineStep } from "@/lib/types";

const ICONS: Record<Phase, React.ComponentType<{ className?: string }>> = {
  idle: PlayCircle,
  analyze: ScanLine,
  spec: FlaskConical,
  port: ArrowLeftRight,
  rewrite: Wrench,
  run: PlayCircle,
  repair: Wrench,
  done: CheckCircle2,
};

function StatusGlyph({ status }: { status: TimelineStep["status"] }) {
  if (status === "active")
    return <Loader2 className="h-3.5 w-3.5 animate-spin text-verify" />;
  if (status === "ok") return <CheckCircle2 className="h-3.5 w-3.5 text-verify" />;
  if (status === "fail") return <XCircle className="h-3.5 w-3.5 text-fail" />;
  return <span className="h-1.5 w-1.5 rounded-full bg-fog-1" />;
}

export default function Timeline({ steps }: { steps: TimelineStep[] }) {
  if (!steps.length) {
    return (
      <div className="px-4 py-8 text-center text-xs text-fog-1">
        The agent timeline appears here — analyse, generate oracle, translate, run,
        repair — until the suite is green.
      </div>
    );
  }
  return (
    <ol className="relative space-y-1 px-3 py-3">
      <span className="absolute bottom-3 left-[26px] top-3 w-px bg-line" aria-hidden />
      {steps.map((s) => {
        const Icon = ICONS[s.phase] ?? PlayCircle;
        return (
          <li
            key={s.id}
            className="relative flex animate-fade-up items-start gap-3 rounded-md px-2 py-2"
          >
            <span
              className={clsx(
                "z-10 mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border",
                s.status === "active" && "border-verify/40 bg-verify/10 shadow-glow",
                s.status === "ok" && "border-verify/30 bg-ink-700",
                s.status === "fail" && "border-fail/40 bg-fail/10",
                s.status === "info" && "border-line bg-ink-700",
              )}
            >
              <Icon
                className={clsx(
                  "h-3.5 w-3.5",
                  s.status === "active" && "text-verify",
                  s.status === "ok" && "text-verify",
                  s.status === "fail" && "text-fail",
                  s.status === "info" && "text-fog-2",
                )}
              />
            </span>
            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex items-center gap-2">
                <span className="truncate text-[13px] font-medium text-fog-3">
                  {s.label}
                </span>
                {typeof s.iteration === "number" && s.iteration > 0 && (
                  <span className="mono rounded bg-ink-700 px-1.5 py-0.5 text-[10px] text-fog-1">
                    iter {s.iteration}
                  </span>
                )}
                <span className="ml-auto pl-2">
                  <StatusGlyph status={s.status} />
                </span>
              </div>
              {s.detail && (
                <p className="mono mt-1 whitespace-pre-wrap break-words text-[11px] leading-relaxed text-fog-1">
                  {s.detail}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
