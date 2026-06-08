export type Mode = "migrate" | "refactor";

export type EventType =
  | "status"
  | "log"
  | "analysis"
  | "tests"
  | "code"
  | "run"
  | "diagnosis"
  | "iteration"
  | "done"
  | "error";

export interface TestResult {
  passed: number;
  failed: number;
  errors: number;
  total: number;
  success: boolean;
  duration_ms: number;
  stdout: string;
  stderr: string;
  cases: Record<string, string>;
}

export interface StreamEvent {
  type: EventType;
  phase: string;
  message: string;
  iteration: number;
  data: Record<string, any>;
}

export type Phase =
  | "idle"
  | "analyze"
  | "spec"
  | "port"
  | "rewrite"
  | "run"
  | "repair"
  | "done";

export interface TimelineStep {
  id: string;
  phase: Phase;
  label: string;
  detail?: string;
  iteration?: number;
  status: "active" | "ok" | "fail" | "info";
  ts: number;
}
