# Checklist workflow contract

A checklist is a versioned JSON workflow. The API stores the document and the
web client renders and edits it, so both sides must use this contract.

## Definition (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "name": "Opening checklist",
  "description": "Before the doors open",
  "assignment": {"scope": "restaurant", "role_id": null, "membership_id": null},
  "activation": {
    "manual": true,
    "schedules": [{"cron": "0 8 * * *", "timezone": "America/Los_Angeles"}],
    "events": [{"type": "equipment.breakdown", "equipment_id": null}]
  },
  "steps": [
    {
      "id": "walk-in-temp",
      "title": "Check the walk-in",
      "instructions": "Photograph the thermometer and confirm the reading.",
      "inputs": [
        {"type": "check", "key": "confirmed", "label": "Walk-in is below 41F", "required": true},
        {"type": "number", "key": "temperature", "label": "Temperature", "unit": "F", "min": 32, "max": 41, "required": true},
        {"type": "photo", "key": "photo", "label": "Thermometer photo", "required": true, "max_items": 3},
        {"type": "voice", "key": "note", "label": "Voice note", "required": false},
        {"type": "text", "key": "notes", "label": "Notes", "required": false, "placeholder": "Anything unusual?"}
      ],
      "action": {"type": "none"},
      "assignee": {"scope": "role", "role_id": null, "membership_id": null},
      "depends_on": [],
      "condition": null
    },
    {
      "id": "log-equipment",
      "title": "Log the equipment reading",
      "instructions": "Submits the reading to the equipment endpoint.",
      "inputs": [{"type": "check", "key": "done", "label": "Reading logged", "required": true}],
      "action": {
        "type": "endpoint",
        "method": "POST",
        "path": "/inventory/equipment/temperature-logs",
        "query": {},
        "body": {"equipment_id": 12, "temperature": "{{steps.walk-in-temp.responses.temperature}}"}
      },
      "assignee": {"scope": "membership", "role_id": null, "membership_id": null},
      "depends_on": ["walk-in-temp"],
      "condition": null
    }
  ]
}
```

### Rules

- `schema_version` is required. The server rejects unknown versions.
- `steps[].id` is a stable slug, unique within the definition. Runs reference it.
- `inputs[].type` is one of `check`, `text`, `number`, `photo`, `voice`.
  `photo` and `voice` upload to object storage and store the resulting URL.
- `action.type` is `none`, `task`, or `endpoint`. Endpoint actions use a
  relative path on this API and carry the caller's authorization. Never allow
  an absolute URL.
- `depends_on` lists step ids that must be completed first.
- `condition` is `null` or `{"step_id": "...", "input_key": "...", "operator":
  "eq|neq|gt|gte|lt|lte|contains", "value": ...}`; a false condition skips the
  step.
- `assignment.scope` and `assignee.scope` are `restaurant`, `role`, or
  `membership`. A step assignee overrides the checklist assignment.
- `activation.manual` lets a user start a run. `schedules` and `events` are
  declarative; a scheduler may start runs from them.
- Templates are editable by users and by AI. Validate before saving and bump
  `version` on the stored row.

## Run state

- `checklist_runs` stores a `definition_snapshot` copied when the run starts,
  so later template edits never change an in-flight run.
- `checklist_step_runs` stores `step_id`, `status`
  (`pending|in_progress|completed|skipped`), `responses` (JSON object keyed by
  input key), `action_result`, `completed_by`, and `completed_at`.
- Run status is `pending|in_progress|completed|cancelled`.

## API surface

- `GET/POST /checklists` and `GET/PATCH/DELETE /checklists/{checklist_id}`
- `POST /checklists/{checklist_id}/runs` starts a run
- `GET /checklists/runs` and `GET /checklists/runs/{run_id}`
- `POST /checklists/runs/{run_id}/steps/{step_id}/submit`
- `POST /checklists/runs/{run_id}/steps/{step_id}/claim`
- `POST /checklists/runs/{run_id}/steps/{step_id}/assign`
- `POST /checklists/runs/{run_id}/cancel`
- `GET /checklists/pending` returns the caller's open todos
- `POST/DELETE /checklists/{checklist_id}/assignments`
- `POST /checklists/attachments` and `GET /checklists/attachments/{attachment_id}`

`GET /checklists/runs/{run_id}` returns `definition_snapshot`, the version of
the checklist copied when the run started, so the UI never renders an in-flight
run against a template that has since been edited. Run lists omit the snapshot.

### Step execution

- Steps are completed one at a time through `submit`. The payload is
  `{"responses": {...}, "status": "in_progress|completed|skipped"}`; the run is
  returned with the updated step.
- `claim` assigns the step to the caller's membership. `assign` takes an
  `AssignmentTarget` (`scope`, `role_id`, `membership_id`) and requires the
  checklist write permission.
- Assignment is enforced on `submit`, `claim`, and `assign`: a `role` or
  `membership` step assignee must match the caller. A `restaurant` step
  assignee allows any member. With no step assignee, the run assignment
  applies. Mismatches return `403`.
- `cancel` closes an active run with status `cancelled`.

### Attachments

`POST /checklists/attachments` accepts multipart field `file` (image or audio,
maximum 10 MiB) and returns `{"id", "url", "content_type", "size"}`. The URL is
relative to this API and is what a `photo` or `voice` response stores.
`GET /checklists/attachments/{attachment_id}` returns the bytes with the
original content type; attachments are tenant-scoped.

### Activation

- The schedule worker evaluates `activation.schedules` for active checklists.
  Each due cron occurrence starts at most one run per checklist, with
  `trigger_source: "schedule"` and
  `trigger_detail: {"schedule": "<cron>", "timezone": "<tz>"}`. The worker is
  enabled with `CHECKLISTS_SCHEDULER_ENABLED=true`.
- Event activation calls
  `trigger_event_runs(session, restaurant_id, event_type, equipment_id=None,
  detail={})` from any service. Definitions whose `activation.events` match
  the type (and equipment id, when given) start runs with
  `trigger_source: "event"`.

## Pending todos in the UI

The main surface shows open runs assigned to the signed-in membership, directly
or through one of its roles, immediately below the top rounded border. The
banner uses a matching but distinct surface color and an inverted (bottom)
rounded border. Each todo links to its run.
