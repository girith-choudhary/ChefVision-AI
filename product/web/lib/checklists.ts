"use client";

import { apiGet, apiJson, apiPost, apiRequest } from "@/lib/api";

export type ChecklistInputType = "check" | "text" | "number" | "photo" | "voice";

export type ChecklistInput = {
  type: ChecklistInputType;
  key: string;
  label: string;
  required: boolean;
  unit?: string;
  min?: number;
  max?: number;
  max_items?: number;
  placeholder?: string;
};

export type ChecklistAction =
  | { type: "none" }
  | { type: "task"; task: string }
  | {
      type: "endpoint";
      method: string;
      path: string;
      query: Record<string, unknown>;
      body: unknown;
    };

export type ChecklistAssignee = {
  scope: "restaurant" | "role" | "membership";
  role_id: number | null;
  membership_id: number | null;
};

export type ChecklistCondition = {
  step_id: string;
  input_key: string;
  operator: ChecklistConditionOperator;
  value: unknown;
} | null;

export type ChecklistConditionOperator =
  | "eq"
  | "neq"
  | "gt"
  | "gte"
  | "lt"
  | "lte"
  | "contains";

export type ChecklistStep = {
  id: string;
  title: string;
  instructions: string;
  inputs: ChecklistInput[];
  action: ChecklistAction;
  assignee: ChecklistAssignee;
  depends_on: string[];
  condition: ChecklistCondition;
};

export type ChecklistActivation = {
  manual: boolean;
  schedules: { cron: string; timezone: string }[];
  events: { type: string; equipment_id: number | null }[];
};

export type ChecklistDefinition = {
  schema_version: 1;
  name: string;
  description: string;
  assignment: ChecklistAssignee;
  activation: ChecklistActivation;
  steps: ChecklistStep[];
};

export type ChecklistRecord = {
  id: number;
  name: string;
  description: string;
  schema_version: number;
  version: number;
  active: boolean;
  definition: ChecklistDefinition;
  assignments: ChecklistAssignment[];
  created_at: string;
  updated_at: string;
};

export type ChecklistAssignment = {
  id: number;
  checklist_id: number;
  scope: "restaurant" | "role" | "membership";
  role_id: number | null;
  membership_id: number | null;
  created_at: string;
};

export type ChecklistRunStatus = "pending" | "in_progress" | "completed" | "cancelled";
export type ChecklistStepRunStatus = "pending" | "in_progress" | "completed" | "skipped";

export type ChecklistStepRun = {
  step_id: string;
  position: number;
  status: ChecklistStepRunStatus;
  assignee_scope: "restaurant" | "role" | "membership" | null;
  assignee_role_id: number | null;
  assignee_membership_id: number | null;
  responses: Record<string, unknown>;
  action_result: Record<string, unknown> | null;
  completed_by: number | null;
  completed_at: string | null;
};

export type ChecklistRun = {
  id: number;
  checklist_id: number;
  checklist_name: string | null;
  definition_version: number;
  definition_snapshot: ChecklistDefinition | null;
  status: ChecklistRunStatus;
  assignment_scope: "restaurant" | "role" | "membership";
  assigned_role_id: number | null;
  assigned_membership_id: number | null;
  started_by: number | null;
  trigger_source: string;
  started_at: string;
  completed_at: string | null;
  steps: ChecklistStepRun[];
};

export type PendingTodo = {
  run_id: number;
  checklist_id: number;
  name: string;
  status: string;
  assignment_scope: "restaurant" | "role" | "membership";
  assigned_role_id: number | null;
  assigned_membership_id: number | null;
  total_steps: number;
  pending_steps: number;
  next_step_id: string | null;
  started_at: string;
};

export type ChecklistAttachment = {
  id: number;
  url: string;
  content_type: string;
  size: number;
};

const CHECKLISTS = "/checklists";

export function listChecklists(): Promise<ChecklistRecord[]> {
  return apiGet<ChecklistRecord[]>(CHECKLISTS);
}

export function getChecklist(id: number): Promise<ChecklistRecord> {
  return apiGet<ChecklistRecord>(`${CHECKLISTS}/${id}`);
}

export function createChecklist(definition: ChecklistDefinition): Promise<ChecklistRecord> {
  return apiPost<ChecklistRecord>(CHECKLISTS, { definition, active: true });
}

export function updateChecklist(
  id: number,
  definition: ChecklistDefinition
): Promise<ChecklistRecord> {
  return apiJson<ChecklistRecord>(`${CHECKLISTS}/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ definition }),
  });
}

export async function deleteChecklist(id: number): Promise<void> {
  const response = await apiRequest(`${CHECKLISTS}/${id}`, { method: "DELETE" });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export function startRun(id: number): Promise<ChecklistRun> {
  return apiPost<ChecklistRun>(`${CHECKLISTS}/${id}/runs`, {});
}

export function getRun(id: number): Promise<ChecklistRun> {
  return apiGet<ChecklistRun>(`${CHECKLISTS}/runs/${id}`);
}

export function listRuns(
  options: { status?: ChecklistRunStatus; checklistId?: number } = {}
): Promise<ChecklistRun[]> {
  const params = new URLSearchParams();
  if (options.status) params.set("status", options.status);
  if (options.checklistId !== undefined) params.set("checklist_id", String(options.checklistId));
  const query = params.toString();
  return apiGet<ChecklistRun[]>(`${CHECKLISTS}/runs${query ? `?${query}` : ""}`);
}

export function submitStep(
  runId: number,
  stepId: string,
  responses: Record<string, unknown>,
  status: "in_progress" | "completed" | "skipped" = "completed"
): Promise<ChecklistRun> {
  return apiPost<ChecklistRun>(
    `${CHECKLISTS}/runs/${runId}/steps/${encodeURIComponent(stepId)}/submit`,
    { responses, status }
  );
}

export function claimStep(runId: number, stepId: string): Promise<ChecklistRun> {
  return apiPost<ChecklistRun>(
    `${CHECKLISTS}/runs/${runId}/steps/${encodeURIComponent(stepId)}/claim`
  );
}

export function assignStep(
  runId: number,
  stepId: string,
  target: ChecklistAssignee
): Promise<ChecklistRun> {
  return apiPost<ChecklistRun>(
    `${CHECKLISTS}/runs/${runId}/steps/${encodeURIComponent(stepId)}/assign`,
    target
  );
}

export function cancelRun(runId: number): Promise<ChecklistRun> {
  return apiPost<ChecklistRun>(`${CHECKLISTS}/runs/${runId}/cancel`);
}

export function pendingTodos(): Promise<PendingTodo[]> {
  return apiGet<PendingTodo[]>(`${CHECKLISTS}/pending`);
}

export function addAssignment(
  checklistId: number,
  target: ChecklistAssignee
): Promise<ChecklistAssignment> {
  return apiPost<ChecklistAssignment>(`${CHECKLISTS}/${checklistId}/assignments`, target);
}

export async function removeAssignment(
  checklistId: number,
  assignmentId: number
): Promise<void> {
  const response = await apiRequest(
    `${CHECKLISTS}/${checklistId}/assignments?assignment_id=${assignmentId}`,
    { method: "DELETE" }
  );
  if (!response.ok) throw new Error(`API responded ${response.status}`);
}

export async function uploadAttachment(file: File): Promise<ChecklistAttachment> {
  const form = new FormData();
  form.append("file", file);
  const response = await apiRequest(`${CHECKLISTS}/attachments`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) throw new Error(`API responded ${response.status}`);
  return (await response.json()) as ChecklistAttachment;
}
