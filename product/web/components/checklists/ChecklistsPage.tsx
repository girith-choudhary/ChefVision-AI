"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, Lock, Pencil, Play, Plus, Trash2, X } from "lucide-react";

import { PageHeader } from "../shared/ui";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { apiGet } from "@/lib/api";
import {
  addAssignment,
  assignStep,
  cancelRun,
  claimStep,
  createChecklist,
  deleteChecklist,
  getRun,
  listChecklists,
  listRuns,
  removeAssignment,
  startRun,
  submitStep,
  uploadAttachment,
  updateChecklist,
  type ChecklistAssignee,
  type ChecklistAssignment,
  type ChecklistConditionOperator,
  type ChecklistDefinition,
  type ChecklistInput,
  type ChecklistInputType,
  type ChecklistRecord,
  type ChecklistRun,
  type ChecklistRunStatus,
  type ChecklistStep,
} from "@/lib/checklists";

type RoleOption = { id: number; name: string };
type MemberOption = { membership_id: number; display_name: string };

const inputTypes: ChecklistInputType[] = ["check", "text", "number", "photo", "voice"];
const methods = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const runStatuses: ChecklistRunStatus[] = ["pending", "in_progress", "completed", "cancelled"];

const selectClass =
  "h-9 w-full rounded-md border border-app-input bg-app-surface px-2 text-app text-app-fg outline-none focus-visible:border-app-ring";

function emptyAssignee(): ChecklistAssignee {
  return { scope: "restaurant", role_id: null, membership_id: null };
}

function emptyStep(index: number): ChecklistStep {
  return {
    id: `step-${index + 1}`,
    title: "",
    instructions: "",
    inputs: [{ type: "check", key: "done", label: "", required: true }],
    action: { type: "none" },
    assignee: emptyAssignee(),
    depends_on: [],
    condition: null,
  };
}

function emptyDefinition(): ChecklistDefinition {
  return {
    schema_version: 1,
    name: "",
    description: "",
    assignment: emptyAssignee(),
    activation: { manual: true, schedules: [], events: [] },
    steps: [emptyStep(0)],
  };
}

function emptyStepDraft(index: number): StepDraft {
  const step = emptyStep(index);
  return {
    source: step,
    id: step.id,
    title: step.title,
    instructions: step.instructions,
    inputs: step.inputs,
    actionType: "none",
    task: "",
    method: "POST",
    path: "",
    bodyText: "{}",
    assignee: step.assignee,
    dependsOnText: "",
    conditionEnabled: false,
    conditionStepId: "",
    conditionInputKey: "",
    conditionOperator: "eq",
    conditionValue: "",
  };
}

type StepDraft = {
  source: ChecklistStep;
  id: string;
  title: string;
  instructions: string;
  inputs: ChecklistInput[];
  actionType: "none" | "task" | "endpoint";
  task: string;
  method: string;
  path: string;
  bodyText: string;
  assignee: ChecklistAssignee;
  dependsOnText: string;
  conditionEnabled: boolean;
  conditionStepId: string;
  conditionInputKey: string;
  conditionOperator: ChecklistConditionOperator;
  conditionValue: string;
};

type DefinitionDraft = {
  name: string;
  description: string;
  assignment: ChecklistAssignee;
  activation: ChecklistDefinition["activation"];
  steps: StepDraft[];
};

function toDraft(definition: ChecklistDefinition): DefinitionDraft {
  return {
    name: definition.name,
    description: definition.description,
    assignment: definition.assignment,
    activation: definition.activation,
    steps: definition.steps.map((step) => ({
      source: step,
      id: step.id,
      title: step.title,
      instructions: step.instructions,
      inputs: step.inputs.map((input) => ({ ...input })),
      actionType:
        step.action.type === "endpoint"
          ? "endpoint"
          : step.action.type === "task"
            ? "task"
            : "none",
      task: step.action.type === "task" ? step.action.task : "",
      method: step.action.type === "endpoint" ? step.action.method : "POST",
      path: step.action.type === "endpoint" ? step.action.path : "",
      bodyText:
        step.action.type === "endpoint"
          ? JSON.stringify(step.action.body ?? {}, null, 2)
          : "{}",
      assignee: step.assignee,
      dependsOnText: step.depends_on.join(", "),
      conditionEnabled: step.condition !== null,
      conditionStepId: step.condition?.step_id ?? "",
      conditionInputKey: step.condition?.input_key ?? "",
      conditionOperator: step.condition?.operator ?? "eq",
      conditionValue: step.condition ? JSON.stringify(step.condition.value) : "",
    })),
  };
}

function optionalNumber(raw: string): number | undefined {
  if (!raw.trim()) return undefined;
  const value = Number(raw);
  return Number.isFinite(value) ? value : undefined;
}

function parseConditionValue(raw: string): unknown {
  const value = raw.trim();
  if (!value) return "";
  try {
    return JSON.parse(value) as unknown;
  } catch {
    return value;
  }
}

function toDefinition(draft: DefinitionDraft): ChecklistDefinition {
  if (!draft.name.trim()) throw new Error("Checklist name is required.");

  const stepIds = new Set<string>();
  const steps = draft.steps.map((step) => {
    const id = step.id.trim();
    if (!id) throw new Error("Every step needs an id.");
    if (stepIds.has(id)) throw new Error(`Duplicate step id: ${id}`);
    stepIds.add(id);

    const inputKeys = new Set<string>();
    const inputs = step.inputs.map((input) => {
      const key = input.key.trim();
      if (!key) throw new Error(`Step ${id}: every input needs a key.`);
      if (inputKeys.has(key)) throw new Error(`Step ${id}: duplicate input key ${key}.`);
      inputKeys.add(key);
      return { ...input, key };
    });

    let action: ChecklistStep["action"] = { type: "none" };
    if (step.actionType === "endpoint") {
      const path = step.path.trim();
      if (!path.startsWith("/") || path.startsWith("//")) {
        throw new Error(`Step ${id}: endpoint path must be relative to this API.`);
      }
      let body: unknown = {};
      try {
        body = step.bodyText.trim() ? JSON.parse(step.bodyText) : {};
      } catch {
        throw new Error(`Step ${id}: request body must be valid JSON.`);
      }
      action = {
        type: "endpoint",
        method: step.method,
        path,
        query: step.source.action.type === "endpoint" ? step.source.action.query : {},
        body,
      };
    } else if (step.actionType === "task") {
      const task = step.task.trim();
      if (!task) throw new Error(`Step ${id}: task description is required.`);
      action = { type: "task", task };
    }

    return {
      ...step.source,
      id,
      title: step.title.trim() || id,
      instructions: step.instructions,
      inputs,
      action,
      assignee: step.assignee,
      depends_on: step.dependsOnText
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
      condition: step.conditionEnabled
        ? {
            step_id: step.conditionStepId.trim(),
            input_key: step.conditionInputKey.trim(),
            operator: step.conditionOperator,
            value: parseConditionValue(step.conditionValue),
          }
        : null,
    };
  });

  return {
    schema_version: 1,
    name: draft.name.trim(),
    description: draft.description,
    assignment: draft.assignment,
    activation: draft.activation,
    steps,
  };
}

function errorMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : "Request failed.";
}

export default function ChecklistsPage() {
  const [records, setRecords] = useState<ChecklistRecord[]>([]);
  const [roles, setRoles] = useState<RoleOption[]>([]);
  const [members, setMembers] = useState<MemberOption[]>([]);
  const [draft, setDraft] = useState<DefinitionDraft | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [run, setRun] = useState<ChecklistRun | null>(null);
  const [runs, setRuns] = useState<ChecklistRun[]>([]);
  const [runFilter, setRunFilter] = useState<ChecklistRunStatus | "">("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void refresh();
    void refreshRuns();
    apiGet<RoleOption[]>("/access/roles").then(setRoles).catch(() => setRoles([]));
    apiGet<MemberOption[]>("/access/members").then(setMembers).catch(() => setMembers([]));
    const runId = new URLSearchParams(window.location.search).get("run");
    if (runId) void openRun(Number(runId));
  }, []);

  async function refresh() {
    try {
      setRecords(await listChecklists());
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function refreshRuns(status: ChecklistRunStatus | "" = runFilter) {
    try {
      setRuns(await listRuns(status ? { status } : {}));
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  function edit(record?: ChecklistRecord) {
    setEditingId(record?.id ?? null);
    setDraft(toDraft(record?.definition ?? emptyDefinition()));
    setRun(null);
    setError(null);
  }

  async function save() {
    if (!draft) return;
    try {
      const definition = toDefinition(draft);
      if (editingId === null) await createChecklist(definition);
      else await updateChecklist(editingId, definition);
      setDraft(null);
      setEditingId(null);
      setError(null);
      await refresh();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function remove(record: ChecklistRecord) {
    if (!window.confirm(`Delete ${record.definition.name}?`)) return;
    try {
      await deleteChecklist(record.id);
      await refresh();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function runChecklist(record: ChecklistRecord) {
    try {
      setRun(await startRun(record.id));
      setDraft(null);
      setError(null);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function openRun(runId: number) {
    try {
      setRun(await getRun(runId));
      setDraft(null);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  if (draft) {
    return (
      <ChecklistEditor
        draft={draft}
        error={error}
        members={members}
        onCancel={() => setDraft(null)}
        onChange={setDraft}
        onSave={() => void save()}
        roles={roles}
        title={editingId === null ? "New checklist" : "Edit checklist"}
      />
    );
  }

  if (run) {
    return (
      <RunDetail
        members={members}
        onBack={() => {
          setRun(null);
          window.history.replaceState(null, "", "/product/checklists");
        }}
        onChanged={async () => setRun(await getRun(run.id))}
        roles={roles}
        run={run}
      />
    );
  }

  return (
    <div className="space-y-3">
      <PageHeader
        action={
          <Button onClick={() => edit()} size="sm">
            <Plus /> New checklist
          </Button>
        }
        title="Checklists"
      />
      {error ? <p className="text-app text-app-danger">{error}</p> : null}
      {records.length === 0 ? (
        <p className="text-app text-app-muted">No checklists yet.</p>
      ) : (
        <ul className="space-y-2">
          {records.map((record) => (
            <li
              className="space-y-2 rounded-2xl border border-app-border bg-app-panel p-4"
              key={record.id}
            >
              <div className="flex flex-wrap items-center gap-2">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-app-fg">{record.definition.name}</p>
                  <p className="text-app text-app-muted">
                    {record.definition.description || `${record.definition.steps.length} steps`} · v
                    {record.version}
                  </p>
                </div>
                <Button onClick={() => edit(record)} size="sm" variant="outline">
                  <Pencil /> Edit
                </Button>
                <Button onClick={() => void runChecklist(record)} size="sm">
                  <Play /> Start
                </Button>
                <Button onClick={() => void remove(record)} size="sm" variant="ghost">
                  <Trash2 />
                </Button>
              </div>
              <AssignmentManager
                members={members}
                onChanged={refresh}
                record={record}
                roles={roles}
              />
            </li>
          ))}
        </ul>
      )}

      <section className="space-y-2 rounded-2xl border border-app-border bg-app-panel p-4">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-medium text-app-fg">Run history</p>
          <select
            className={`${selectClass} ml-auto w-auto`}
            onChange={(event) => {
              const value = event.target.value as ChecklistRunStatus | "";
              setRunFilter(value);
              void refreshRuns(value);
            }}
            value={runFilter}
          >
            <option value="">All statuses</option>
            {runStatuses.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        {runs.length === 0 ? (
          <p className="text-app text-app-muted">No runs yet.</p>
        ) : (
          <ul className="space-y-1">
            {runs.map((item) => (
              <li key={item.id}>
                <button
                  className="flex w-full flex-wrap items-center gap-2 rounded-xl px-2 py-1.5 text-left text-app hover:bg-app-hover"
                  onClick={() => void openRun(item.id)}
                  type="button"
                >
                  <span className="min-w-0 flex-1 truncate text-app-fg">
                    {item.checklist_name ?? `Checklist ${item.checklist_id}`}
                  </span>
                  <span className="text-app-muted">{item.status}</span>
                  <span className="text-app-muted">
                    {new Date(item.started_at).toLocaleString()}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function AssignmentManager({
  record,
  roles,
  members,
  onChanged,
}: {
  record: ChecklistRecord;
  roles: RoleOption[];
  members: MemberOption[];
  onChanged: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState<ChecklistAssignee>(emptyAssignee());
  const [error, setError] = useState<string | null>(null);

  function targetLabel(assignment: ChecklistAssignment): string {
    if (assignment.scope === "role") {
      const role = roles.find((item) => item.id === assignment.role_id);
      return `Role: ${role?.name ?? assignment.role_id}`;
    }
    if (assignment.scope === "membership") {
      const member = members.find((item) => item.membership_id === assignment.membership_id);
      return `Member: ${member?.display_name ?? assignment.membership_id}`;
    }
    return "Whole restaurant";
  }

  async function add() {
    try {
      await addAssignment(record.id, target);
      setTarget(emptyAssignee());
      setError(null);
      await onChanged();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  async function remove(assignmentId: number) {
    try {
      await removeAssignment(record.id, assignmentId);
      setError(null);
      await onChanged();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  const incompleteTarget =
    (target.scope === "role" && target.role_id === null) ||
    (target.scope === "membership" && target.membership_id === null);

  return (
    <div className="space-y-2 border-t border-app-border pt-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-app text-app-muted">Assignments</span>
        {record.assignments.map((assignment) => (
          <span
            className="inline-flex items-center gap-1 rounded-full bg-app-hover px-2 py-0.5 text-app text-app-fg"
            key={assignment.id}
          >
            {targetLabel(assignment)}
            <button
              aria-label="Remove assignment"
              className="text-app-muted hover:text-app-danger"
              onClick={() => void remove(assignment.id)}
              type="button"
            >
              <X className="size-3" />
            </button>
          </span>
        ))}
        <Button onClick={() => setOpen(!open)} size="xs" variant="outline">
          {open ? "Close" : "Add assignment"}
        </Button>
      </div>
      {open ? (
        <div className="space-y-2">
          <AssigneeFields
            members={members}
            onChange={setTarget}
            roles={roles}
            value={target}
          />
          <Button disabled={incompleteTarget} onClick={() => void add()} size="xs">
            Add
          </Button>
        </div>
      ) : null}
      {error ? <p className="text-app text-app-danger">{error}</p> : null}
    </div>
  );
}

function AssigneeFields({
  members,
  onChange,
  roles,
  value,
}: {
  members: MemberOption[];
  onChange: (value: ChecklistAssignee) => void;
  roles: RoleOption[];
  value: ChecklistAssignee;
}) {
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <div className="space-y-1">
        <Label>Assign to</Label>
        <select
          className={selectClass}
          onChange={(event) =>
            onChange({
              scope: event.target.value as ChecklistAssignee["scope"],
              role_id: null,
              membership_id: null,
            })
          }
          value={value.scope}
        >
          <option value="restaurant">Whole restaurant</option>
          <option value="role">A role</option>
          <option value="membership">A member</option>
        </select>
      </div>
      {value.scope === "role" ? (
        <div className="space-y-1">
          <Label>Role</Label>
          <select
            className={selectClass}
            onChange={(event) =>
              onChange({ ...value, role_id: event.target.value ? Number(event.target.value) : null })
            }
            value={value.role_id ?? ""}
          >
            <option value="">Select a role</option>
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {role.name}
              </option>
            ))}
          </select>
        </div>
      ) : null}
      {value.scope === "membership" ? (
        <div className="space-y-1">
          <Label>Member</Label>
          <select
            className={selectClass}
            onChange={(event) =>
              onChange({
                ...value,
                membership_id: event.target.value ? Number(event.target.value) : null,
              })
            }
            value={value.membership_id ?? ""}
          >
            <option value="">Select a member</option>
            {members.map((member) => (
              <option key={member.membership_id} value={member.membership_id}>
                {member.display_name}
              </option>
            ))}
          </select>
        </div>
      ) : null}
    </div>
  );
}

function ChecklistEditor({
  draft,
  roles,
  members,
  error,
  title,
  onChange,
  onCancel,
  onSave,
}: {
  draft: DefinitionDraft;
  roles: RoleOption[];
  members: MemberOption[];
  error: string | null;
  title: string;
  onChange: (draft: DefinitionDraft) => void;
  onCancel: () => void;
  onSave: () => void;
}) {
  function updateStep(index: number, patch: Partial<StepDraft>) {
    onChange({
      ...draft,
      steps: draft.steps.map((step, position) =>
        position === index ? { ...step, ...patch } : step
      ),
    });
  }

  function updateInput(stepIndex: number, inputIndex: number, patch: Partial<ChecklistInput>) {
    const step = draft.steps[stepIndex];
    updateStep(stepIndex, {
      inputs: step.inputs.map((input, position) =>
        position === inputIndex ? { ...input, ...patch } : input
      ),
    });
  }

  function updateSchedule(index: number, patch: Partial<ChecklistDefinition["activation"]["schedules"][number]>) {
    onChange({
      ...draft,
      activation: {
        ...draft.activation,
        schedules: draft.activation.schedules.map((item, position) =>
          position === index ? { ...item, ...patch } : item
        ),
      },
    });
  }

  function updateEvent(index: number, patch: Partial<ChecklistDefinition["activation"]["events"][number]>) {
    onChange({
      ...draft,
      activation: {
        ...draft.activation,
        events: draft.activation.events.map((item, position) =>
          position === index ? { ...item, ...patch } : item
        ),
      },
    });
  }

  return (
    <div className="space-y-3">
      <PageHeader title={title} />
      {error ? <p className="text-app text-app-danger">{error}</p> : null}
      <div className="space-y-3 rounded-2xl border border-app-border bg-app-panel p-4">
        <div className="grid gap-2 sm:grid-cols-2">
          <Input
            onChange={(event) => onChange({ ...draft, name: event.target.value })}
            placeholder="Checklist name"
            value={draft.name}
          />
          <Input
            onChange={(event) => onChange({ ...draft, description: event.target.value })}
            placeholder="Description"
            value={draft.description}
          />
        </div>
        <AssigneeFields
          members={members}
          onChange={(assignment) => onChange({ ...draft, assignment })}
          roles={roles}
          value={draft.assignment}
        />
        <label className="flex items-center gap-2 text-app text-app-fg">
          <input
            checked={draft.activation.manual}
            onChange={(event) =>
              onChange({
                ...draft,
                activation: { ...draft.activation, manual: event.target.checked },
              })
            }
            type="checkbox"
          />
          Users can start this checklist manually
        </label>
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <Label>Schedule triggers</Label>
            <Button
              onClick={() =>
                onChange({
                  ...draft,
                  activation: {
                    ...draft.activation,
                    schedules: [
                      ...draft.activation.schedules,
                      { cron: "", timezone: "UTC" },
                    ],
                  },
                })
              }
              size="xs"
              variant="outline"
            >
              <Plus /> Schedule
            </Button>
          </div>
          {draft.activation.schedules.map((schedule, index) => (
            <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_10rem_auto]" key={index}>
              <Input
                onChange={(event) => updateSchedule(index, { cron: event.target.value })}
                placeholder="0 9 * * *"
                value={schedule.cron}
              />
              <Input
                onChange={(event) => updateSchedule(index, { timezone: event.target.value })}
                placeholder="Timezone"
                value={schedule.timezone}
              />
              <Button
                onClick={() =>
                  onChange({
                    ...draft,
                    activation: {
                      ...draft.activation,
                      schedules: draft.activation.schedules.filter(
                        (_, position) => position !== index
                      ),
                    },
                  })
                }
                size="xs"
                variant="ghost"
              >
                <Trash2 />
              </Button>
            </div>
          ))}
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <Label>Event triggers</Label>
            <Button
              onClick={() =>
                onChange({
                  ...draft,
                  activation: {
                    ...draft.activation,
                    events: [...draft.activation.events, { type: "", equipment_id: null }],
                  },
                })
              }
              size="xs"
              variant="outline"
            >
              <Plus /> Event
            </Button>
          </div>
          {draft.activation.events.map((event, index) => (
            <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_10rem_auto]" key={index}>
              <Input
                onChange={(item) => updateEvent(index, { type: item.target.value })}
                placeholder="Event type"
                value={event.type}
              />
              <Input
                onChange={(item) =>
                  updateEvent(index, { equipment_id: optionalNumber(item.target.value) ?? null })
                }
                placeholder="Equipment id"
                type="number"
                value={event.equipment_id ?? ""}
              />
              <Button
                onClick={() =>
                  onChange({
                    ...draft,
                    activation: {
                      ...draft.activation,
                      events: draft.activation.events.filter((_, position) => position !== index),
                    },
                  })
                }
                size="xs"
                variant="ghost"
              >
                <Trash2 />
              </Button>
            </div>
          ))}
        </div>
      </div>

      {draft.steps.map((step, index) => (
        <div
          className="space-y-3 rounded-2xl border border-app-border bg-app-panel p-4"
          key={index}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="font-medium text-app-fg">Step {index + 1}</p>
            <Button
              disabled={draft.steps.length === 1}
              onClick={() =>
                onChange({ ...draft, steps: draft.steps.filter((_, position) => position !== index) })
              }
              size="xs"
              variant="ghost"
            >
              <Trash2 />
            </Button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <Input
              onChange={(event) => updateStep(index, { id: event.target.value })}
              placeholder="Step id"
              value={step.id}
            />
            <Input
              onChange={(event) => updateStep(index, { title: event.target.value })}
              placeholder="Title"
              value={step.title}
            />
          </div>
          <Textarea
            onChange={(event) => updateStep(index, { instructions: event.target.value })}
            placeholder="Instructions"
            value={step.instructions}
          />
          <AssigneeFields
            members={members}
            onChange={(assignee) => updateStep(index, { assignee })}
            roles={roles}
            value={step.assignee}
          />
          <Input
            onChange={(event) => updateStep(index, { dependsOnText: event.target.value })}
            placeholder="Depends on step ids (comma separated)"
            value={step.dependsOnText}
          />
          <label className="flex items-center gap-2 text-app text-app-fg">
            <input
              checked={step.conditionEnabled}
              onChange={(event) =>
                updateStep(index, { conditionEnabled: event.target.checked })
              }
              type="checkbox"
            />
            Only run when a previous answer matches
          </label>
          {step.conditionEnabled ? (
            <div className="grid gap-2 sm:grid-cols-4">
              <Input
                onChange={(event) =>
                  updateStep(index, { conditionStepId: event.target.value })
                }
                placeholder="Step id"
                value={step.conditionStepId}
              />
              <Input
                onChange={(event) =>
                  updateStep(index, { conditionInputKey: event.target.value })
                }
                placeholder="Input key"
                value={step.conditionInputKey}
              />
              <select
                className={selectClass}
                onChange={(event) =>
                  updateStep(index, {
                    conditionOperator: event.target.value as ChecklistConditionOperator,
                  })
                }
                value={step.conditionOperator}
              >
                {["eq", "neq", "gt", "gte", "lt", "lte", "contains"].map((operator) => (
                  <option key={operator} value={operator}>
                    {operator}
                  </option>
                ))}
              </select>
              <Input
                onChange={(event) => updateStep(index, { conditionValue: event.target.value })}
                placeholder="Value"
                value={step.conditionValue}
              />
            </div>
          ) : null}

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <Label>Inputs</Label>
              <Button
                onClick={() =>
                  updateStep(index, {
                    inputs: [
                      ...step.inputs,
                      { type: "text", key: `input-${step.inputs.length + 1}`, label: "", required: false },
                    ],
                  })
                }
                size="xs"
                variant="outline"
              >
                <Plus /> Input
              </Button>
            </div>
            {step.inputs.map((input, inputIndex) => (
              <div
                className="grid gap-2 sm:grid-cols-[7rem_minmax(0,1fr)_minmax(0,1fr)_auto_auto]"
                key={inputIndex}
              >
                <select
                  className={selectClass}
                  onChange={(event) =>
                    updateInput(index, inputIndex, {
                      type: event.target.value as ChecklistInputType,
                    })
                  }
                  value={input.type}
                >
                  {inputTypes.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
                <Input
                  onChange={(event) => updateInput(index, inputIndex, { key: event.target.value })}
                  placeholder="key"
                  value={input.key}
                />
                <Input
                  onChange={(event) => updateInput(index, inputIndex, { label: event.target.value })}
                  placeholder="Label"
                  value={input.label}
                />
                <label className="flex items-center gap-1 text-app text-app-muted">
                  <input
                    checked={input.required}
                    onChange={(event) =>
                      updateInput(index, inputIndex, { required: event.target.checked })
                    }
                    type="checkbox"
                  />
                  Required
                </label>
                <Button
                  disabled={step.inputs.length === 1}
                  onClick={() =>
                    updateStep(index, {
                      inputs: step.inputs.filter((_, position) => position !== inputIndex),
                    })
                  }
                  size="xs"
                  variant="ghost"
                >
                  <Trash2 />
                </Button>
                {input.type === "number" ? (
                  <>
                    <Input
                      onChange={(event) =>
                        updateInput(index, inputIndex, { unit: event.target.value || undefined })
                      }
                      placeholder="Unit"
                      value={input.unit ?? ""}
                    />
                    <Input
                      onChange={(event) =>
                        updateInput(index, inputIndex, { min: optionalNumber(event.target.value) })
                      }
                      placeholder="Min"
                      type="number"
                      value={input.min ?? ""}
                    />
                    <Input
                      onChange={(event) =>
                        updateInput(index, inputIndex, { max: optionalNumber(event.target.value) })
                      }
                      placeholder="Max"
                      type="number"
                      value={input.max ?? ""}
                    />
                    <Input
                      onChange={(event) =>
                        updateInput(index, inputIndex, {
                          placeholder: event.target.value || undefined,
                        })
                      }
                      placeholder="Placeholder"
                      value={input.placeholder ?? ""}
                    />
                  </>
                ) : null}
                {input.type === "text" ? (
                  <Input
                    onChange={(event) =>
                      updateInput(index, inputIndex, {
                        placeholder: event.target.value || undefined,
                      })
                    }
                    placeholder="Placeholder"
                    value={input.placeholder ?? ""}
                  />
                ) : null}
                {input.type === "photo" || input.type === "voice" ? (
                  <Input
                    onChange={(event) =>
                      updateInput(index, inputIndex, {
                        max_items: optionalNumber(event.target.value),
                      })
                    }
                    placeholder="Max items"
                    type="number"
                    value={input.max_items ?? ""}
                  />
                ) : null}
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <Label>Action</Label>
            <select
              className={selectClass}
              onChange={(event) =>
                updateStep(index, {
                  actionType: event.target.value as "none" | "task" | "endpoint",
                })
              }
              value={step.actionType}
            >
              <option value="none">None</option>
              <option value="task">Do a task</option>
              <option value="endpoint">Call an endpoint</option>
            </select>
            {step.actionType === "task" ? (
              <Input
                onChange={(event) => updateStep(index, { task: event.target.value })}
                placeholder="Task description"
                value={step.task}
              />
            ) : null}
            {step.actionType === "endpoint" ? (
              <div className="space-y-2">
                <div className="grid gap-2 sm:grid-cols-[7rem_minmax(0,1fr)]">
                  <select
                    className={selectClass}
                    onChange={(event) => updateStep(index, { method: event.target.value })}
                    value={step.method}
                  >
                    {methods.map((method) => (
                      <option key={method} value={method}>
                        {method}
                      </option>
                    ))}
                  </select>
                  <Input
                    onChange={(event) => updateStep(index, { path: event.target.value })}
                    placeholder="/inventory/equipment/temperature-logs"
                    value={step.path}
                  />
                </div>
                <Textarea
                  onChange={(event) => updateStep(index, { bodyText: event.target.value })}
                  placeholder="Request body JSON"
                  value={step.bodyText}
                />
              </div>
            ) : null}
          </div>
        </div>
      ))}

      <Button
        onClick={() =>
          onChange({ ...draft, steps: [...draft.steps, emptyStepDraft(draft.steps.length)] })
        }
        variant="outline"
      >
        <Plus /> Step
      </Button>

      <div className="flex gap-2">
        <Button onClick={onSave}>Save</Button>
        <Button onClick={onCancel} variant="ghost">
          Cancel
        </Button>
      </div>
    </div>
  );
}

function InputField({
  input,
  value,
  onChange,
}: {
  input: ChecklistInput;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  if (input.type === "check") {
    return (
      <label className="flex items-center gap-2 text-app text-app-fg">
        <input
          checked={Boolean(value)}
          onChange={(event) => onChange(event.target.checked)}
          type="checkbox"
        />
        {input.label}
        {input.required ? " *" : ""}
      </label>
    );
  }

  if (input.type === "photo" || input.type === "voice") {
    return (
      <div className="space-y-1">
        <Label>
          {input.label}
          {input.required ? " *" : ""}
        </Label>
        <input
          accept={input.type === "photo" ? "image/*" : "audio/*"}
          capture={input.type === "photo" ? "environment" : undefined}
          className="block w-full text-app text-app-muted"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (!file) return;
            setUploading(true);
            uploadAttachment(file)
              .then((attachment) => {
                setUploadError(null);
                onChange(attachment.url);
              })
              .catch((cause) => setUploadError(errorMessage(cause)))
              .finally(() => setUploading(false));
          }}
          type="file"
        />
        {uploading ? <p className="text-app text-app-muted">Uploading…</p> : null}
        {uploadError ? <p className="text-app text-app-danger">{uploadError}</p> : null}
      </div>
    );
  }

  return (
    <div className="space-y-1">
      <Label>
        {input.label}
        {input.required ? " *" : ""}
      </Label>
      <Input
        max={input.max}
        min={input.min}
        onChange={(event) =>
          onChange(
            input.type === "number"
              ? event.target.value === ""
                ? null
                : Number(event.target.value)
              : event.target.value
          )
        }
        placeholder={input.placeholder}
        type={input.type === "number" ? "number" : "text"}
        value={typeof value === "string" || typeof value === "number" ? value : ""}
      />
    </div>
  );
}

function RunDetail({
  run,
  roles,
  members,
  onBack,
  onChanged,
}: {
  run: ChecklistRun;
  roles: RoleOption[];
  members: MemberOption[];
  onBack: () => void;
  onChanged: () => Promise<void>;
}) {
  const [responses, setResponses] = useState<Record<string, Record<string, unknown>>>({});
  const [assignTargets, setAssignTargets] = useState<Record<string, ChecklistAssignee>>({});
  const [error, setError] = useState<string | null>(null);

  function setResponse(stepId: string, key: string, value: unknown) {
    setResponses((current) => ({
      ...current,
      [stepId]: { ...(current[stepId] ?? {}), [key]: value },
    }));
  }

  async function act(action: () => Promise<unknown>) {
    try {
      setError(null);
      await action();
      await onChanged();
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  function assigneeLabel(
    scope: string | null | undefined,
    roleId: number | null | undefined,
    membershipId: number | null | undefined
  ): string {
    if (scope === "role") {
      return `role ${roles.find((item) => item.id === roleId)?.name ?? roleId}`;
    }
    if (scope === "membership") {
      return (
        members.find((item) => item.membership_id === membershipId)?.display_name ??
        `member ${membershipId}`
      );
    }
    if (scope === "restaurant") return "the whole restaurant";
    return "unassigned";
  }

  const statusById = new Map(run.steps.map((item) => [item.step_id, item.status]));
  const isClosed = (status: string | undefined) =>
    status === "completed" || status === "skipped";
  const active = run.status === "pending" || run.status === "in_progress";

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={onBack} size="sm" variant="ghost">
          <ArrowLeft /> Back
        </Button>
        <h1 className="min-w-0 truncate font-display text-xl tracking-tight text-app-fg">
          {run.definition_snapshot?.name ?? run.checklist_name ?? "Checklist"}
        </h1>
        <span className="ml-auto rounded-full bg-app-hover px-3 py-1 text-app text-app-muted">
          {run.status}
        </span>
        {active ? (
          <Button onClick={() => void act(() => cancelRun(run.id))} size="sm" variant="ghost">
            Cancel run
          </Button>
        ) : null}
      </div>
      {error ? <p className="text-app text-app-danger">{error}</p> : null}
      {(run.definition_snapshot?.steps ?? []).map((step) => {
        const stepRun = run.steps.find((item) => item.step_id === step.id);
        const done = isClosed(stepRun?.status);
        const locked = step.depends_on.some((stepId) => !isClosed(statusById.get(stepId)));
        const scope = stepRun?.assignee_scope ?? step.assignee.scope;
        const roleId = stepRun?.assignee_role_id ?? step.assignee.role_id;
        const membershipId = stepRun?.assignee_membership_id ?? step.assignee.membership_id;
        return (
          <section
            className="space-y-3 rounded-2xl border border-app-border bg-app-panel p-4"
            key={step.id}
          >
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-medium text-app-fg">{step.title}</p>
              <span className="ml-auto text-app text-app-muted">
                {stepRun?.status ?? "pending"}
              </span>
            </div>
            <p className="text-app text-app-muted">
              Assigned to {assigneeLabel(scope, roleId, membershipId)}
            </p>
            {step.instructions ? (
              <p className="text-app text-app-muted">{step.instructions}</p>
            ) : null}
            {done || !active ? (
              <dl className="grid gap-1">
                {Object.entries(stepRun?.responses ?? {}).map(([key, value]) => (
                  <div className="flex gap-2 text-app" key={key}>
                    <dt className="text-app-muted">{key}</dt>
                    <dd className="min-w-0 truncate text-app-fg">{String(value)}</dd>
                  </div>
                ))}
                {stepRun?.action_result ? (
                  <div className="flex gap-2 text-app">
                    <dt className="text-app-muted">result</dt>
                    <dd className="min-w-0 truncate text-app-fg">
                      {JSON.stringify(stepRun.action_result)}
                    </dd>
                  </div>
                ) : null}
              </dl>
            ) : locked ? (
              <p className="flex items-center gap-1 text-app text-app-muted">
                <Lock className="size-3" /> Locked until {step.depends_on.join(", ")} is completed.
              </p>
            ) : (
              <>
                <div className="space-y-2">
                  {step.inputs.map((input) => (
                    <InputField
                      input={input}
                      key={input.key}
                      onChange={(value) => setResponse(step.id, input.key, value)}
                      value={responses[step.id]?.[input.key]}
                    />
                  ))}
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    onClick={() =>
                      void act(() =>
                        submitStep(run.id, step.id, responses[step.id] ?? {})
                      )
                    }
                    size="sm"
                  >
                    Submit step
                  </Button>
                  <Button
                    onClick={() =>
                      void act(() =>
                        submitStep(run.id, step.id, responses[step.id] ?? {}, "skipped")
                      )
                    }
                    size="sm"
                    variant="outline"
                  >
                    Skip
                  </Button>
                  <Button
                    onClick={() => void act(() => claimStep(run.id, step.id))}
                    size="sm"
                    variant="outline"
                  >
                    Claim
                  </Button>
                </div>
                <div className="space-y-2 rounded-xl border border-app-border p-2">
                  <AssigneeFields
                    members={members}
                    onChange={(target) =>
                      setAssignTargets((current) => ({ ...current, [step.id]: target }))
                    }
                    roles={roles}
                    value={assignTargets[step.id] ?? emptyAssignee()}
                  />
                  <Button
                    onClick={() =>
                      void act(() =>
                        assignStep(
                          run.id,
                          step.id,
                          assignTargets[step.id] ?? emptyAssignee()
                        )
                      )
                    }
                    size="xs"
                    variant="outline"
                  >
                    Assign
                  </Button>
                </div>
              </>
            )}
          </section>
        );
      })}
    </div>
  );
}
