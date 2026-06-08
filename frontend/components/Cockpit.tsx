"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import clsx from "clsx";
import {
  ArrowLeftRight,
  Wrench,
  Play,
  Square,
  FileUp,
  Sparkles,
  ChevronDown,
  Cpu,
  Box,
  Activity,
} from "lucide-react";
import CodePane from "./CodePane";
import Timeline from "./Timeline";
import { TestBadge, CaseGrid } from "./TestBadge";
import { streamMigrate } from "@/lib/sse";
import type {
  Mode,
  Phase,
  StreamEvent,
  TestResult,
  TimelineStep,
} from "@/lib/types";

const LANGS = ["javascript", "typescript", "python", "go", "java", "ruby", "php", "rust", "c"];

const PHASE_LABEL: Record<string, string> = {
  analyze: "Analysing source behaviour",
  spec: "Generating pytest oracle",
  port: "Translating to Python",
  rewrite: "Refactoring in place",
  run: "Running pytest in sandbox",
  repair: "Diagnosing & repairing",
  done: "Run complete",
};

interface Health {
  model?: string;
  ollama?: boolean;
  sandbox?: string;
  sandbox_backend_requested?: string;
  max_iterations?: number;
}

let _id = 0;
const nextId = () => `s${++_id}`;

export default function Cockpit() {
  const [mode, setMode] = useState<Mode>("migrate");
  const [sourceLang, setSourceLang] = useState("javascript");
  const [filename, setFilename] = useState("module");
  const [instructions, setInstructions] = useState("");
  const [source, setSource] = useState("");

  const [running, setRunning] = useState(false);
  const [steps, setSteps] = useState<TimelineStep[]>([]);
  const [analysis, setAnalysis] = useState("");
  const [tests, setTests] = useState("");
  const [code, setCode] = useState("");
  const [result, setResult] = useState<TestResult | null>(null);
  const [done, setDone] = useState<{ success: boolean } | null>(null);
  const [tab, setTab] = useState<"oracle" | "spec">("oracle");
  const [health, setHealth] = useState<Health>({});

  const abortRef = useRef<AbortController | null>(null);
  const targetLang = mode === "migrate" ? "python" : sourceLang;

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth({}));
  }, []);

  const loadSample = useCallback(async () => {
    const r = await fetch("/api/sample").then((res) => res.json());
    setMode(r.mode);
    setSourceLang(r.source_language);
    setFilename(r.filename);
    setSource(r.source_code);
  }, []);

  const onUpload = useCallback((file: File) => {
    const reader = new FileReader();
    reader.onload = () => {
      setSource(String(reader.result ?? ""));
      const base = file.name.replace(/\.[^.]+$/, "");
      setFilename(base || "module");
      const ext = file.name.split(".").pop()?.toLowerCase();
      const map: Record<string, string> = {
        js: "javascript", ts: "typescript", py: "python", go: "go",
        java: "java", rb: "ruby", php: "php", rs: "rust", c: "c",
      };
      if (ext && map[ext]) setSourceLang(map[ext]);
    };
    reader.readAsText(file);
  }, []);

  const push = useCallback((step: Omit<TimelineStep, "id" | "ts">) => {
    setSteps((prev) => {
      // collapse the previous active step of the same phase into "ok"
      const updated = prev.map((s) =>
        s.status === "active" ? { ...s, status: "ok" as const } : s,
      );
      return [...updated, { ...step, id: nextId(), ts: Date.now() }];
    });
  }, []);

  const handleEvent = useCallback(
    (ev: StreamEvent) => {
      switch (ev.type) {
        case "status":
          push({
            phase: (ev.phase as Phase) || "run",
            label: PHASE_LABEL[ev.phase] ?? ev.message,
            iteration: ev.iteration,
            status: "active",
          });
          break;
        case "analysis":
          setAnalysis(ev.data.analysis ?? "");
          break;
        case "tests":
          setTests(ev.data.tests ?? "");
          break;
        case "code":
          setCode(ev.data.code ?? "");
          break;
        case "run": {
          const r = ev.data as TestResult;
          setResult(r);
          push({
            phase: "run",
            label: r.success
              ? `Suite green — ${r.passed}/${r.total} passing`
              : `${r.failed} failed · ${r.errors} errored`,
            detail: r.success ? undefined : firstFailure(r),
            iteration: ev.iteration,
            status: r.success ? "ok" : "fail",
          });
          break;
        }
        case "diagnosis":
          push({
            phase: "repair",
            label: "Diagnosis",
            detail: ev.data.diagnosis,
            iteration: ev.iteration,
            status: "info",
          });
          break;
        case "done":
          setDone({ success: !!ev.data.success });
          push({
            phase: "done",
            label: ev.data.success
              ? "Verified — all tests passing"
              : "Stopped before green (budget reached)",
            iteration: ev.data.iterations,
            status: ev.data.success ? "ok" : "fail",
          });
          break;
        case "error":
          push({ phase: "done", label: `Error: ${ev.message}`, status: "fail" });
          break;
      }
    },
    [push],
  );

  const run = useCallback(async () => {
    if (!source.trim() || running) return;
    setRunning(true);
    setSteps([]);
    setAnalysis("");
    setTests("");
    setCode("");
    setResult(null);
    setDone(null);
    _id = 0;

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      await streamMigrate(
        {
          mode,
          source_language: sourceLang,
          target_language: targetLang,
          filename,
          source_code: source,
          instructions,
        },
        handleEvent,
        ctrl.signal,
      );
    } catch (e: any) {
      if (e?.name !== "AbortError")
        push({ phase: "done", label: `Connection error: ${e?.message ?? e}`, status: "fail" });
    } finally {
      setRunning(false);
      abortRef.current = null;
    }
  }, [source, running, mode, sourceLang, targetLang, filename, instructions, handleEvent, push]);

  const stop = useCallback(() => {
    abortRef.current?.abort();
    setRunning(false);
  }, []);

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <TopBar
        mode={mode}
        setMode={setMode}
        running={running}
        health={health}
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-px bg-line/40 xl:grid-cols-[330px_1fr_1fr_370px]">
        {/* Control rail + source input */}
        <ControlRail
          mode={mode}
          sourceLang={sourceLang}
          setSourceLang={setSourceLang}
          filename={filename}
          setFilename={setFilename}
          instructions={instructions}
          setInstructions={setInstructions}
          running={running}
          onRun={run}
          onStop={stop}
          onSample={loadSample}
          onUpload={onUpload}
          hasSource={!!source.trim()}
        />

        {/* SOURCE pane */}
        <Pane
          title="Source"
          sub={`${sourceLang} · ${filename}`}
          accent="signal"
        >
          <textarea
            value={source}
            onChange={(e) => setSource(e.target.value)}
            spellCheck={false}
            placeholder={`// Paste a self-contained ${sourceLang} module here,\n// or load the sample / upload a file.`}
            className="mono h-full w-full resize-none bg-transparent p-4 text-[12.5px] leading-[1.65] text-fog-3 outline-none placeholder:text-fog-1/60"
          />
        </Pane>

        {/* OUTPUT pane + oracle/spec tabs */}
        <div className="flex min-h-0 flex-col bg-ink-850">
          <PaneHeader
            title={mode === "migrate" ? "Python port" : "Refactored"}
            sub={`${targetLang}${done ? (done.success ? " · verified" : " · unverified") : ""}`}
            accent="verify"
            right={<TestBadge result={result} />}
          />
          <div className="min-h-0 flex-1 overflow-hidden">
            <div className="grid-texture h-full overflow-auto">
              <CodePane
                code={code}
                language="python"
                empty={
                  running
                    ? "Generating…"
                    : "The verified output appears here once you run the loop."
                }
              />
            </div>
          </div>
          <CaseGrid result={result} />
          <OracleDrawer
            tab={tab}
            setTab={setTab}
            tests={tests}
            analysis={analysis}
          />
        </div>

        {/* TIMELINE rail */}
        <div className="flex min-h-0 flex-col bg-ink-800">
          <PaneHeader title="Agent timeline" sub="verification loop" accent="verify" />
          <div className="min-h-0 flex-1 overflow-auto">
            <Timeline steps={steps} />
          </div>
          {done && <DoneBanner success={done.success} result={result} />}
        </div>
      </div>
    </div>
  );
}

/* ---------- sub-components ---------- */

function firstFailure(r: TestResult): string | undefined {
  const lines = (r.stdout + "\n" + r.stderr).split("\n");
  const idx = lines.findIndex((l) => /Error|assert|FAILED|Exception/i.test(l));
  if (idx === -1) return undefined;
  return lines.slice(idx, idx + 3).join("\n").slice(0, 300);
}

function TopBar({
  mode,
  setMode,
  running,
  health,
}: {
  mode: Mode;
  setMode: (m: Mode) => void;
  running: boolean;
  health: Health;
}) {
  return (
    <header className="flex items-center gap-4 border-b border-line bg-ink-850/90 px-4 py-3 backdrop-blur">
      <div className="flex items-center gap-2.5">
        <div className="relative grid h-8 w-8 place-items-center rounded-md border border-verify/30 bg-verify/10">
          <span className="mono text-sm font-bold text-verify">R</span>
          {running && (
            <span className="absolute inset-0 overflow-hidden rounded-md">
              <span className="absolute inset-y-0 w-1/2 animate-sweep bg-gradient-to-r from-transparent via-verify/20 to-transparent" />
            </span>
          )}
        </div>
        <div className="leading-tight">
          <div className="text-[15px] font-semibold tracking-tight text-fog-3">
            Rosetta
          </div>
          <div className="mono text-[10px] text-fog-1">verification-first migration</div>
        </div>
      </div>

      <ModeToggle mode={mode} setMode={setMode} disabled={running} />

      <div className="ml-auto flex items-center gap-2">
        <Pill icon={Cpu} label={health.model ?? "model"} ok={health.ollama} />
        <Pill
          icon={Box}
          label={`sandbox: ${health.sandbox ?? "?"}`}
          ok={health.sandbox === "docker"}
          warn={health.sandbox === "subprocess"}
        />
        <Pill icon={Activity} label={running ? "running" : "idle"} ok={running} />
      </div>
    </header>
  );
}

function ModeToggle({
  mode,
  setMode,
  disabled,
}: {
  mode: Mode;
  setMode: (m: Mode) => void;
  disabled: boolean;
}) {
  return (
    <div className="flex rounded-md border border-line bg-ink-900 p-0.5">
      {(
        [
          { id: "migrate" as Mode, label: "Migrate", icon: ArrowLeftRight },
          { id: "refactor" as Mode, label: "Refactor", icon: Wrench },
        ]
      ).map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          disabled={disabled}
          onClick={() => setMode(id)}
          className={clsx(
            "flex items-center gap-1.5 rounded px-3 py-1.5 text-[12px] font-medium transition-colors disabled:opacity-50",
            mode === id
              ? "bg-ink-700 text-fog-3 shadow-panel"
              : "text-fog-1 hover:text-fog-2",
          )}
        >
          <Icon className="h-3.5 w-3.5" />
          {label}
        </button>
      ))}
    </div>
  );
}

function Pill({
  icon: Icon,
  label,
  ok,
  warn,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  ok?: boolean;
  warn?: boolean;
}) {
  return (
    <span
      className={clsx(
        "mono inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[10.5px]",
        ok
          ? "border-verify/30 bg-verify/5 text-verify"
          : warn
            ? "border-warn/30 bg-warn/5 text-warn"
            : "border-line bg-ink-800 text-fog-1",
      )}
    >
      <Icon className="h-3 w-3" />
      {label}
    </span>
  );
}

function ControlRail(props: {
  mode: Mode;
  sourceLang: string;
  setSourceLang: (s: string) => void;
  filename: string;
  setFilename: (s: string) => void;
  instructions: string;
  setInstructions: (s: string) => void;
  running: boolean;
  onRun: () => void;
  onStop: () => void;
  onSample: () => void;
  onUpload: (f: File) => void;
  hasSource: boolean;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  return (
    <aside className="flex min-h-0 flex-col gap-4 overflow-auto bg-ink-800 p-4">
      <Field label={props.mode === "migrate" ? "Source language" : "Language"}>
        <select
          value={props.sourceLang}
          onChange={(e) => props.setSourceLang(e.target.value)}
          disabled={props.running}
          className="mono w-full rounded-md border border-line bg-ink-900 px-2.5 py-2 text-[12px] text-fog-3 outline-none focus:border-verify/40"
        >
          {LANGS.map((l) => (
            <option key={l} value={l}>{l}</option>
          ))}
        </select>
      </Field>

      <Field label="Module name">
        <input
          value={props.filename}
          onChange={(e) => props.setFilename(e.target.value)}
          disabled={props.running}
          className="mono w-full rounded-md border border-line bg-ink-900 px-2.5 py-2 text-[12px] text-fog-3 outline-none focus:border-verify/40"
        />
      </Field>

      <Field label="Steering (optional)" hint="extra instructions for the agent">
        <textarea
          value={props.instructions}
          onChange={(e) => props.setInstructions(e.target.value)}
          disabled={props.running}
          rows={3}
          placeholder="e.g. prefer dataclasses; keep zero deps"
          className="mono w-full resize-none rounded-md border border-line bg-ink-900 px-2.5 py-2 text-[12px] text-fog-3 outline-none placeholder:text-fog-1/50 focus:border-verify/40"
        />
      </Field>

      <div className="mt-auto space-y-2 pt-2">
        <div className="flex gap-2">
          <button
            onClick={props.onSample}
            disabled={props.running}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-md border border-line bg-ink-900 px-3 py-2 text-[12px] text-fog-2 transition-colors hover:border-fog-1/40 hover:text-fog-3 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5" /> Sample
          </button>
          <button
            onClick={() => fileRef.current?.click()}
            disabled={props.running}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-md border border-line bg-ink-900 px-3 py-2 text-[12px] text-fog-2 transition-colors hover:border-fog-1/40 hover:text-fog-3 disabled:opacity-50"
          >
            <FileUp className="h-3.5 w-3.5" /> Upload
          </button>
          <input
            ref={fileRef}
            type="file"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) props.onUpload(f);
              e.target.value = "";
            }}
          />
        </div>

        {props.running ? (
          <button
            onClick={props.onStop}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-fail/40 bg-fail/10 px-3 py-2.5 text-[13px] font-medium text-fail transition-colors hover:bg-fail/20"
          >
            <Square className="h-3.5 w-3.5" /> Stop
          </button>
        ) : (
          <button
            onClick={props.onRun}
            disabled={!props.hasSource}
            className="group flex w-full items-center justify-center gap-2 rounded-md border border-verify/40 bg-verify/15 px-3 py-2.5 text-[13px] font-semibold text-verify shadow-glow transition-colors hover:bg-verify/25 disabled:cursor-not-allowed disabled:border-line disabled:bg-ink-700 disabled:text-fog-1 disabled:shadow-none"
          >
            <Play className="h-4 w-4" />
            {props.mode === "migrate" ? "Migrate & verify" : "Refactor & verify"}
          </button>
        )}
      </div>
    </aside>
  );
}

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1.5">
      <span className="mono block text-[10.5px] uppercase tracking-wider text-fog-1">
        {label}
      </span>
      {children}
      {hint && <span className="block text-[10.5px] text-fog-1/70">{hint}</span>}
    </label>
  );
}

function PaneHeader({
  title,
  sub,
  accent,
  right,
}: {
  title: string;
  sub?: string;
  accent?: "verify" | "signal";
  right?: React.ReactNode;
}) {
  return (
    <div className="flex items-center gap-2 border-b border-line bg-ink-850 px-4 py-2.5">
      <span
        className={clsx(
          "h-1.5 w-1.5 rounded-full",
          accent === "verify" ? "bg-verify" : "bg-signal",
        )}
      />
      <span className="text-[12px] font-semibold uppercase tracking-wide text-fog-3">
        {title}
      </span>
      {sub && <span className="mono text-[11px] text-fog-1">{sub}</span>}
      {right && <span className="ml-auto">{right}</span>}
    </div>
  );
}

function Pane({
  title,
  sub,
  accent,
  children,
}: {
  title: string;
  sub?: string;
  accent?: "verify" | "signal";
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-0 flex-col bg-ink-850">
      <PaneHeader title={title} sub={sub} accent={accent} />
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </div>
  );
}

function OracleDrawer({
  tab,
  setTab,
  tests,
  analysis,
}: {
  tab: "oracle" | "spec";
  setTab: (t: "oracle" | "spec") => void;
  tests: string;
  analysis: string;
}) {
  const [open, setOpen] = useState(true);
  return (
    <div className="border-t border-line bg-ink-800">
      <div className="flex items-center gap-1 px-3 py-2">
        <button
          onClick={() => setTab("oracle")}
          className={clsx(
            "mono rounded px-2 py-1 text-[11px]",
            tab === "oracle" ? "bg-ink-700 text-fog-3" : "text-fog-1 hover:text-fog-2",
          )}
        >
          pytest oracle
        </button>
        <button
          onClick={() => setTab("spec")}
          className={clsx(
            "mono rounded px-2 py-1 text-[11px]",
            tab === "spec" ? "bg-ink-700 text-fog-3" : "text-fog-1 hover:text-fog-2",
          )}
        >
          behaviour spec
        </button>
        <button
          onClick={() => setOpen((o) => !o)}
          className="ml-auto rounded p-1 text-fog-1 hover:text-fog-3"
          aria-label={open ? "Collapse" : "Expand"}
        >
          <ChevronDown
            className={clsx("h-4 w-4 transition-transform", !open && "-rotate-90")}
          />
        </button>
      </div>
      {open && (
        <div className="max-h-48 overflow-auto border-t border-line">
          {tab === "oracle" ? (
            <CodePane code={tests} language="python" empty="No oracle generated yet." />
          ) : (
            <pre className="mono whitespace-pre-wrap p-4 text-[11.5px] leading-relaxed text-fog-2">
              {analysis || "No behaviour spec yet."}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

function DoneBanner({
  success,
  result,
}: {
  success: boolean;
  result: TestResult | null;
}) {
  return (
    <div
      className={clsx(
        "border-t px-4 py-3 text-[12px]",
        success
          ? "border-verify/30 bg-verify/5 text-verify"
          : "border-warn/30 bg-warn/5 text-warn",
      )}
    >
      <div className="font-semibold">
        {success ? "Verified migration" : "Unverified — needs attention"}
      </div>
      <div className="mono mt-0.5 text-[11px] opacity-80">
        {result
          ? `${result.passed}/${result.total} tests · ${result.duration_ms} ms`
          : "no run"}
      </div>
    </div>
  );
}
