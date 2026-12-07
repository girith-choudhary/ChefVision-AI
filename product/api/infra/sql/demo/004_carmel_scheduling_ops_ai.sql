-- Carmel demo data — Part 4: Scheduling, operations, and AI observability.
-- Restaurant hours, shifts, schedules, timesheets, labor imports, checklists,
-- equipment, corrective actions, announcements, and AI observability.

BEGIN;

WITH RECURSIVE date_series AS (
    SELECT (CURRENT_DATE - 9)::date AS business_date, 1 AS day_seq
    UNION ALL
    SELECT (business_date + 1)::date, day_seq + 1
    FROM date_series
    WHERE business_date < CURRENT_DATE - 1
)
INSERT INTO restaurant_timings (
    id, restaurant_id, timing_date, open_time, close_time, available
)
OVERRIDING SYSTEM VALUE
SELECT 900000 + day_seq,
       r.id,
       ds.business_date,
       TIME '11:00',
       TIME '22:00',
       true
FROM date_series ds
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

WITH RECURSIVE date_series AS (
    SELECT (CURRENT_DATE - 9)::date AS business_date, 1 AS day_seq
    UNION ALL
    SELECT (business_date + 1)::date, day_seq + 1
    FROM date_series
    WHERE business_date < CURRENT_DATE - 1
), shift_slots AS (
    SELECT ds.business_date,
           ds.day_seq,
           slot.slot_number,
           slot.label,
           slot.start_time,
           slot.end_time
    FROM date_series ds
    CROSS JOIN (VALUES
        (1, 'Morning prep', TIME '08:00', TIME '14:00'),
        (2, 'Lunch service', TIME '11:00', TIME '16:00'),
        (3, 'Dinner service', TIME '16:00', TIME '22:30')
    ) AS slot(slot_number, label, start_time, end_time)
)
INSERT INTO shifts (
    id, restaurant_id, shift_date, start_time, end_time, ends_next_day,
    label, status
)
OVERRIDING SYSTEM VALUE
SELECT 910000 + (ss.day_seq - 1) * 10 + ss.slot_number,
       r.id,
       ss.business_date,
       ss.start_time,
       ss.end_time,
       false,
       ss.label,
       'completed'
FROM shift_slots ss
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

WITH RECURSIVE date_series AS (
    SELECT (CURRENT_DATE - 9)::date AS business_date, 1 AS day_seq
    UNION ALL
    SELECT (business_date + 1)::date, day_seq + 1
    FROM date_series
    WHERE business_date < CURRENT_DATE - 1
), daily_staff AS (
    SELECT ds.business_date,
           ds.day_seq,
           slot.slot_number,
           slot.start_time,
           slot.end_time,
           e.id AS employee_id,
           e.name,
           e.role
    FROM date_series ds
    CROSS JOIN (VALUES
        (1, TIME '08:00', TIME '14:00'),
        (2, TIME '11:00', TIME '16:00'),
        (3, TIME '16:00', TIME '22:30')
    ) AS slot(slot_number, start_time, end_time)
    JOIN restaurants r ON r.name = 'Carmel'
    JOIN employees e ON e.restaurant_id = r.id AND e.active
    WHERE e.id = 1 OR (e.id > 1 AND ((e.id + ds.day_seq + slot.slot_number) % 3) = slot.slot_number % 3)
), assigned_staff AS (
    SELECT daily_staff.*,
           ROW_NUMBER() OVER (
               PARTITION BY business_date, slot_number
               ORDER BY CASE
                   WHEN role LIKE '%Chef' THEN 1
                   WHEN role LIKE '%Cook' THEN 2
                   WHEN role LIKE '%Server' THEN 3
                   ELSE 4
               END, employee_id
           ) AS staffing_rank
    FROM daily_staff
)
INSERT INTO employee_schedules (
    id, employee_id, shift_id, scheduled_date, status, notes
)
OVERRIDING SYSTEM VALUE
SELECT 920000 + (staff.day_seq - 1) * 100 + staff.employee_id,
       staff.employee_id,
       910000 + (staff.day_seq - 1) * 10 + staff.slot_number,
       staff.business_date,
       'completed',
       CASE
           WHEN staff.staffing_rank = 1 THEN 'Shift lead'
           ELSE NULL
       END
FROM assigned_staff staff
ON CONFLICT (id) DO NOTHING;

INSERT INTO timesheets (
    id, employee_id, event_type, event_at, source, notes
)
OVERRIDING SYSTEM VALUE
SELECT 930000 + (schedule_row.schedule_seq * 2) + CASE WHEN event.type = 'clock_in' THEN 1 ELSE 2 END,
       schedule_row.employee_id,
       event.type::timesheet_event_type,
       schedule_row.scheduled_date::timestamp
         + CASE WHEN event.type = 'clock_in'
                THEN schedule_row.start_time
                ELSE schedule_row.end_time
           END,
       'POS clock events',
       'Imported Carmel demo schedule'
FROM (
    SELECT schedule.id,
           schedule.employee_id,
           schedule.scheduled_date,
           shift.start_time,
           shift.end_time,
           ROW_NUMBER() OVER (ORDER BY schedule.scheduled_date, shift.start_time, schedule.employee_id) AS schedule_seq
    FROM employee_schedules schedule
    JOIN shifts shift ON shift.id = schedule.shift_id
    WHERE schedule.id BETWEEN 920000 AND 929999
) AS schedule_row
CROSS JOIN (VALUES
    ('clock_in'),
    ('clock_out')
) AS event(type)
ON CONFLICT (id) DO NOTHING;

INSERT INTO labor_import_batches (
    id, restaurant_id, source, external_id, period_start, period_end,
    status, employee_count, event_count, message, payload
)
OVERRIDING SYSTEM VALUE
SELECT 940001,
       r.id,
       'pos_import',
       'CARMEL-LABOR-2026-W49',
       CURRENT_DATE - 9,
       CURRENT_DATE - 1,
       'completed',
       count(DISTINCT timesheet.employee_id),
       count(timesheet.id),
       'Carmel POS labor import completed successfully.',
       '{"provider":"Carmel POS","timezone":"America/Los_Angeles","records_validated":true}'::json
FROM restaurants r
JOIN timesheets timesheet ON timesheet.id BETWEEN 930000 AND 939999
WHERE r.name = 'Carmel'
GROUP BY r.id
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_checklist_templates (
    id, restaurant_id, name, template_type, recurrence, outlet, department,
    shift, assigned_role, assigned_employee, reminder_minutes, escalation_minutes,
    sop_url, active
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, r.id, seed.name, seed.template_type, seed.recurrence, seed.outlet,
       seed.department, seed.shift, seed.assigned_role, seed.assigned_employee,
       seed.reminder_minutes, seed.escalation_minutes, seed.sop_url, true
FROM (VALUES
    (950001, 'Kitchen opening checklist', 'operational', 'daily', 'Main', 'Kitchen', 'Morning prep', 'Kitchen', '', 30, 60, 'https://sop.carmel.example/kitchen-opening'),
    (950002, 'Kitchen closing checklist', 'operational', 'daily', 'Main', 'Kitchen', 'Dinner service', 'Kitchen', '', 15, 45, 'https://sop.carmel.example/kitchen-closing'),
    (950003, 'Cold storage temperature audit', 'temperature', 'daily', 'Main', 'Kitchen', 'Lunch service', 'Kitchen', '', 20, 30, 'https://sop.carmel.example/cold-storage')
) AS seed(id, name, template_type, recurrence, outlet, department, shift, assigned_role, assigned_employee, reminder_minutes, escalation_minutes, sop_url)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_checklist_template_items (
    id, template_id, title, description, item_type, minimum_temperature,
    maximum_temperature, temperature_unit, requires_photo, standard_photo_url, position
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.template_id, seed.title, seed.description, seed.item_type,
       seed.minimum_temperature, seed.maximum_temperature, seed.temperature_unit,
       seed.requires_photo, '', seed.position
FROM (VALUES
    (951001, 950001, 'Pizza oven preheated', 'Confirm oven reaches 450°C before first bake.', 'pass_fail', NULL, NULL, 'C', false, 1),
    (951002, 950001, 'Dough station sanitized', 'Sanitize benches, cutters, and containers.', 'pass_fail', NULL, NULL, 'C', true, 2),
    (951003, 950001, 'Pasta water station ready', 'Fill, season, and verify heating.', 'pass_fail', NULL, NULL, 'C', false, 3),
    (951004, 950002, 'Pizza oven turned down', 'Set overnight hold temperature.', 'pass_fail', NULL, NULL, 'C', false, 1),
    (951005, 950002, 'Walk-in cooler closed', 'Confirm door seal and internal light off.', 'pass_fail', NULL, NULL, 'C', false, 2),
    (951006, 950002, 'Floor cleaning completed', 'Kitchen and prep floors cleaned and dried.', 'pass_fail', NULL, NULL, 'C', true, 3),
    (951007, 950003, 'Walk-in cooler temperature', 'Record mid-service cooler temperature.', 'temperature', 1.00, 4.00, 'C', false, 1),
    (951008, 950003, 'Dough retarder temperature', 'Record retarder temperature.', 'temperature', 2.00, 5.00, 'C', false, 2),
    (951009, 950003, 'Prep table temperature', 'Record refrigerated prep table temperature.', 'temperature', 1.00, 5.00, 'C', false, 3)
) AS seed(id, template_id, title, description, item_type, minimum_temperature, maximum_temperature, temperature_unit, requires_photo, position)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_checklist_runs (
    id, template_id, restaurant_id, scheduled_for, due_at, status,
    assigned_role, assigned_employee, outlet, department, shift,
    started_at, completed_at, completed_by, audit_score
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.template_id, r.id, seed.scheduled_for, seed.due_at, seed.status,
       seed.assigned_role, seed.assigned_employee, 'Main', 'Kitchen', seed.shift,
       seed.started_at, seed.completed_at, seed.completed_by, seed.audit_score
FROM (VALUES
    (952001, 950001, (CURRENT_DATE - 2)::timestamp + TIME '07:45', (CURRENT_DATE - 2)::timestamp + TIME '08:30', 'completed', 'Kitchen', 'Marco Bianchi', 'Morning prep', (CURRENT_DATE - 2)::timestamp + TIME '07:52', (CURRENT_DATE - 2)::timestamp + TIME '08:16', 'Marco Bianchi', 100.00),
    (952002, 950002, (CURRENT_DATE - 2)::timestamp + TIME '22:10', (CURRENT_DATE - 2)::timestamp + TIME '23:00', 'completed', 'Kitchen', 'Priya Nair', 'Dinner service', (CURRENT_DATE - 2)::timestamp + TIME '22:18', (CURRENT_DATE - 2)::timestamp + TIME '22:47', 'Priya Nair', 66.67),
    (952003, 950003, (CURRENT_DATE - 1)::timestamp + TIME '12:30', (CURRENT_DATE - 1)::timestamp + TIME '13:15', 'completed', 'Kitchen', 'Elena Rossi', 'Lunch service', (CURRENT_DATE - 1)::timestamp + TIME '12:33', (CURRENT_DATE - 1)::timestamp + TIME '12:54', 'Elena Rossi', 100.00),
    (952004, 950001, CURRENT_DATE::timestamp + TIME '07:45', CURRENT_DATE::timestamp + TIME '08:30', 'scheduled', 'Kitchen', '', 'Morning prep', NULL, NULL, '', NULL)
) AS seed(id, template_id, scheduled_for, due_at, status, assigned_role, assigned_employee, shift, started_at, completed_at, completed_by, audit_score)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_checklist_results (
    id, checklist_run_id, template_item_id, passed, value, photo_evidence_url,
    verification_status, verification_notes, notes, completed_at, completed_by
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.checklist_run_id, seed.template_item_id, seed.passed, seed.value,
       seed.photo_evidence_url, seed.verification_status, seed.verification_notes,
       seed.notes, seed.completed_at, seed.completed_by
FROM (VALUES
    (953001, 952001, 951001, true, 'Pass', '', 'approved', 'Oven reached 455°C.', 'Ready for service.', (CURRENT_DATE - 2)::timestamp + TIME '08:04', 'Marco Bianchi'),
    (953002, 952001, 951002, true, 'Pass', 'https://photos.carmel.example/dough-station.jpg', 'approved', 'Sanitizer concentration verified.', '', (CURRENT_DATE - 2)::timestamp + TIME '08:11', 'Marco Bianchi'),
    (953003, 952001, 951003, true, 'Pass', '', 'approved', 'Pasta station ready by 08:15.', '', (CURRENT_DATE - 2)::timestamp + TIME '08:16', 'Marco Bianchi'),
    (953004, 952002, 951004, true, 'Pass', '', 'approved', 'Oven set to overnight hold.', '', (CURRENT_DATE - 2)::timestamp + TIME '22:24', 'Priya Nair'),
    (953005, 952002, 951005, false, 'Fail', '', 'needs_attention', 'Door gasket loose; cooler still sealed.', 'Logged for equipment follow-up.', (CURRENT_DATE - 2)::timestamp + TIME '22:38', 'Priya Nair'),
    (953006, 952002, 951006, true, 'Pass', 'https://photos.carmel.example/floor-clean.jpg', 'approved', 'Floors cleaned and dried.', '', (CURRENT_DATE - 2)::timestamp + TIME '22:47', 'Priya Nair'),
    (953007, 952003, 951007, true, '3.2', '', 'approved', 'Within 1-4°C range.', '', (CURRENT_DATE - 1)::timestamp + TIME '12:43', 'Elena Rossi'),
    (953008, 952003, 951008, true, '3.8', '', 'approved', 'Within 2-5°C range.', '', (CURRENT_DATE - 1)::timestamp + TIME '12:50', 'Elena Rossi'),
    (953009, 952003, 951009, true, '4.1', '', 'approved', 'Within 1-5°C range.', '', (CURRENT_DATE - 1)::timestamp + TIME '12:54', 'Elena Rossi')
) AS seed(id, checklist_run_id, template_item_id, passed, value, photo_evidence_url, verification_status, verification_notes, notes, completed_at, completed_by)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_corrective_actions (
    id, checklist_run_id, checklist_result_id, title, description, owner_employee,
    owner_role, due_at, status, escalation_level, closed_at, closed_by
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.checklist_run_id, seed.checklist_result_id, seed.title,
       seed.description, seed.owner_employee, seed.owner_role, seed.due_at,
       seed.status, seed.escalation_level, seed.closed_at, seed.closed_by
FROM (VALUES
    (954001, 952002, 953005, 'Replace walk-in cooler door gasket', 'Cooler door gasket is loose. Replace and verify seal.', 'Tony Moretti', 'Owner / General Manager', (CURRENT_DATE - 1)::timestamp + TIME '18:00', 'closed', 0, (CURRENT_DATE - 1)::timestamp + TIME '15:30', 'Tony Moretti'),
    (954002, 952002, 953005, 'Schedule refrigeration technician follow-up', 'Confirm gasket repair and inspect hinge alignment.', 'Marco Bianchi', 'Sous Chef', (CURRENT_DATE + 3)::timestamp + TIME '18:00', 'in_progress', 0, NULL, '')
) AS seed(id, checklist_run_id, checklist_result_id, title, description, owner_employee, owner_role, due_at, status, escalation_level, closed_at, closed_by)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_equipment (
    id, restaurant_id, name, asset_tag, category, outlet, location, serial_number,
    status, sensor_id, minimum_temperature, maximum_temperature, temperature_unit,
    purchase_cost, installed_at, active
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, r.id, seed.name, seed.asset_tag, seed.category, seed.outlet,
       seed.location, seed.serial_number, seed.status, seed.sensor_id,
       seed.minimum_temperature, seed.maximum_temperature, seed.temperature_unit,
       seed.purchase_cost, seed.installed_at, true
FROM (VALUES
    (955001, 'Deck pizza oven', 'CRM-OVEN-01', 'Cooking', 'Main', 'Pizza line', 'MRO-4471', 'operational', '', NULL, NULL, 'C', 18500.00, CURRENT_DATE - 700),
    (955002, 'Walk-in cooler', 'CRM-COOL-01', 'Refrigeration', 'Main', 'Dry storage corridor', 'WIC-8823', 'attention', 'SENSOR-COOL-01', 1.00, 4.00, 'C', 24000.00, CURRENT_DATE - 900),
    (955003, 'Spiral dough mixer', 'CRM-MIX-01', 'Preparation', 'Main', 'Dough room', 'MIX-2290', 'operational', '', NULL, NULL, 'C', 9200.00, CURRENT_DATE - 520),
    (955004, 'Pasta cooker', 'CRM-PASTA-01', 'Cooking', 'Main', 'Pasta line', 'PCK-1092', 'operational', '', NULL, NULL, 'C', 4100.00, CURRENT_DATE - 380),
    (955005, 'Refrigerated prep table', 'CRM-PREP-02', 'Refrigeration', 'Main', 'Pizza line', 'PREP-5581', 'operational', 'SENSOR-PREP-02', 1.00, 5.00, 'C', 6800.00, CURRENT_DATE - 260)
) AS seed(id, name, asset_tag, category, outlet, location, serial_number, status, sensor_id, minimum_temperature, maximum_temperature, temperature_unit, purchase_cost, installed_at)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_equipment_contracts (
    id, equipment_id, contract_type, provider, start_date, end_date, terms, status
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.equipment_id, seed.contract_type, seed.provider, seed.start_date,
       seed.end_date, seed.terms, seed.status
FROM (VALUES
    (956001, 955002, 'maintenance', 'Northline Refrigeration', CURRENT_DATE - 180, CURRENT_DATE + 185, 'Quarterly inspection and 4-hour emergency response.', 'active'),
    (956002, 955001, 'warranty', 'Forni Bravo Service', CURRENT_DATE - 700, CURRENT_DATE + 300, 'Parts coverage through manufacturer warranty.', 'active'),
    (956003, 955003, 'maintenance', 'Kitchen Mechanics Group', CURRENT_DATE - 90, CURRENT_DATE + 275, 'Semiannual mixer inspection and belt replacement.', 'active')
) AS seed(id, equipment_id, contract_type, provider, start_date, end_date, terms, status)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_equipment_maintenance_schedules (
    id, equipment_id, title, frequency, interval_days, next_due_at,
    assigned_to, checklist_template_id, active
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.equipment_id, seed.title, seed.frequency, seed.interval_days,
       seed.next_due_at, seed.assigned_to, seed.checklist_template_id, true
FROM (VALUES
    (957001, 955002, 'Walk-in cooler inspection', 'quarterly', 90, (CURRENT_DATE + 18)::timestamp + TIME '09:00', 'Northline Refrigeration', 950003::integer),
    (957002, 955001, 'Pizza oven burner service', 'semiannual', 180, (CURRENT_DATE + 52)::timestamp + TIME '08:00', 'Forni Bravo Service', NULL),
    (957003, 955003, 'Dough mixer belt and bearing check', 'semiannual', 180, (CURRENT_DATE + 84)::timestamp + TIME '10:00', 'Kitchen Mechanics Group', NULL),
    (957004, 955005, 'Prep table refrigeration check', 'quarterly', 90, (CURRENT_DATE + 31)::timestamp + TIME '09:30', 'Northline Refrigeration', 950003::integer)
) AS seed(id, equipment_id, title, frequency, interval_days, next_due_at, assigned_to, checklist_template_id)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_equipment_temperature_logs (
    id, equipment_id, temperature, temperature_unit, status, source, recorded_at, acknowledged_by
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.equipment_id, seed.temperature, seed.temperature_unit, seed.status,
       seed.source, seed.recorded_at, seed.acknowledged_by
FROM (VALUES
    (958001, 955002, 3.20, 'C', 'normal', 'sensor', (CURRENT_DATE - 2)::timestamp + TIME '08:00', 'Marco Bianchi'),
    (958002, 955002, 3.80, 'C', 'normal', 'sensor', (CURRENT_DATE - 2)::timestamp + TIME '14:00', 'Marco Bianchi'),
    (958003, 955002, 4.20, 'C', 'warning', 'sensor', (CURRENT_DATE - 1)::timestamp + TIME '08:00', 'Tony Moretti'),
    (958004, 955002, 3.10, 'C', 'normal', 'manual', (CURRENT_DATE - 1)::timestamp + TIME '20:00', 'Priya Nair'),
    (958005, 955005, 4.10, 'C', 'normal', 'sensor', (CURRENT_DATE - 1)::timestamp + TIME '12:30', 'Elena Rossi'),
    (958006, 955005, 3.70, 'C', 'normal', 'sensor', (CURRENT_DATE - 1)::timestamp + TIME '18:30', 'Priya Nair'),
    (958007, 955002, 2.90, 'C', 'normal', 'sensor', CURRENT_DATE::timestamp + TIME '07:00', 'Marco Bianchi'),
    (958008, 955005, 3.90, 'C', 'normal', 'sensor', CURRENT_DATE::timestamp + TIME '07:10', 'Marco Bianchi')
) AS seed(id, equipment_id, temperature, temperature_unit, status, source, recorded_at, acknowledged_by)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory_equipment_work_orders (
    id, equipment_id, work_type, issue, fault_code, priority, status, reported_by,
    assigned_to, due_at, opened_at, closed_at, escalation_level, repair_cost,
    downtime_hours, resolution_notes
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.equipment_id, seed.work_type, seed.issue, seed.fault_code,
       seed.priority, seed.status, seed.reported_by, seed.assigned_to, seed.due_at,
       seed.opened_at, seed.closed_at, seed.escalation_level, seed.repair_cost,
       seed.downtime_hours, seed.resolution_notes
FROM (VALUES
    (959001, 955002, 'repair', 'Walk-in cooler door gasket loose', 'SEAL-LOOSE', 'high', 'closed', 'Priya Nair', 'Northline Refrigeration', (CURRENT_DATE - 1)::timestamp + TIME '18:00', (CURRENT_DATE - 2)::timestamp + TIME '22:40', (CURRENT_DATE - 1)::timestamp + TIME '15:30', 0, 185.00, 0.50, 'Replaced door gasket and verified seal; temperature normalized.'),
    (959002, 955002, 'inspection', 'Follow-up refrigeration inspection after gasket repair', 'POST-REPAIR', 'normal', 'in_progress', 'Marco Bianchi', 'Northline Refrigeration', (CURRENT_DATE + 3)::timestamp + TIME '17:00', (CURRENT_DATE - 1)::timestamp + TIME '16:00', NULL, 0, 0.00, 0.00, ''),
    (959003, 955001, 'maintenance', 'Quarterly burner and thermostat service', 'PM-QTR', 'normal', 'open', 'Marco Bianchi', 'Forni Bravo Service', (CURRENT_DATE + 14)::timestamp + TIME '09:00', CURRENT_DATE::timestamp + TIME '08:00', NULL, 0, 0.00, 0.00, '')
) AS seed(id, equipment_id, work_type, issue, fault_code, priority, status, reported_by, assigned_to, due_at, opened_at, closed_at, escalation_level, repair_cost, downtime_hours, resolution_notes)
ON CONFLICT (id) DO NOTHING;

INSERT INTO team_announcements (
    id, restaurant_id, title, body, priority, audience_role, created_by, published_at
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, r.id, seed.title, seed.body, seed.priority, seed.audience_role,
       seed.created_by, seed.published_at
FROM (VALUES
    (960001, 'Weekend service briefing', 'Expect high demand for Margherita and Rigatoni al Forno. Prep dough by 10:15 and check sauce levels hourly.', 'high', NULL, 'Tony Moretti', (CURRENT_DATE - 2)::timestamp + TIME '07:30'),
    (960002, 'Walk-in cooler repair complete', 'The door gasket was replaced. Report any temperature alerts to Marco immediately.', 'normal', NULL, 'Tony Moretti', (CURRENT_DATE - 1)::timestamp + TIME '16:00'),
    (960003, 'New closing checklist reminder', 'Please photograph the cleaned floor before clocking out.', 'normal', 'Kitchen', 'Elena Rossi', CURRENT_DATE::timestamp + TIME '07:00')
) AS seed(id, title, body, priority, audience_role, created_by, published_at)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

INSERT INTO announcement_acknowledgments (
    id, announcement_id, employee_id, acknowledged_at
)
OVERRIDING SYSTEM VALUE
SELECT seed.id, seed.announcement_id, seed.employee_id, seed.acknowledged_at
FROM (VALUES
    (961001, 960001, 2, (CURRENT_DATE - 2)::timestamp + TIME '07:45'),
    (961002, 960001, 3, (CURRENT_DATE - 2)::timestamp + TIME '07:52'),
    (961003, 960001, 6, (CURRENT_DATE - 2)::timestamp + TIME '08:10'),
    (961004, 960002, 2, (CURRENT_DATE - 1)::timestamp + TIME '16:10'),
    (961005, 960002, 5, (CURRENT_DATE - 1)::timestamp + TIME '17:20')
) AS seed(id, announcement_id, employee_id, acknowledged_at)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_conversations (
    id, restaurant_id, employee_id, channel, title, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, r.id, seed.employee_id, seed.channel, seed.title, seed.metadata::jsonb
FROM (VALUES
    ('11111111-1111-4111-8111-111111111111', 2, 'chat', 'Tonight prep and stock risk', '{"topic":"inventory","demo":true}'),
    ('22222222-2222-4222-8222-222222222222', 1, 'chat', 'Weekly cost and margin review', '{"topic":"finance","demo":true}'),
    ('33333333-3333-4333-8333-333333333333', 3, 'voice', 'Dough prep schedule assistant', '{"topic":"operations","demo":true}')
) AS seed(id, employee_id, channel, title, metadata)
JOIN restaurants r ON r.name = 'Carmel'
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_artifacts (
    id, conversation_id, kind, url, content_type, size_bytes, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.conversation_id::uuid, seed.kind, seed.url, seed.content_type,
       seed.size_bytes, seed.metadata::jsonb
FROM (VALUES
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', '11111111-1111-4111-8111-111111111111', 'document', 'https://ai.carmel.example/artifacts/tonight-stock-risk.json', 'application/json', 2480, '{"generated_by":"inventory_agent","demo":true}'),
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2', '22222222-2222-4222-8222-222222222222', 'document', 'https://ai.carmel.example/artifacts/weekly-margin-review.csv', 'text/csv', 5210, '{"generated_by":"finance_agent","demo":true}'),
    ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3', '33333333-3333-4333-8333-333333333333', 'document', 'https://ai.carmel.example/artifacts/dough-prep-plan.json', 'application/json', 1830, '{"generated_by":"ops_agent","demo":true}')
) AS seed(id, conversation_id, kind, url, content_type, size_bytes, metadata)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_messages (
    id, conversation_id, role, content, artifact_ids, audio_url, transcript, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.conversation_id::uuid, seed.role, seed.content, seed.artifact_ids::uuid[],
       seed.audio_url, seed.transcript, seed.metadata::jsonb
FROM (VALUES
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb01', '11111111-1111-4111-8111-111111111111', 'user', 'Which ingredients are at risk for tonight?', '{}', NULL, NULL, '{"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb02', '11111111-1111-4111-8111-111111111111', 'assistant', 'Fresh basil and heavy cream are below target. Use basil first and order cream tomorrow morning.', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1}', NULL, NULL, '{"confidence":0.92,"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb03', '11111111-1111-4111-8111-111111111111', 'user', 'Please turn that into a prep note.', '{}', NULL, NULL, '{"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb04', '22222222-2222-4222-8222-222222222222', 'user', 'How did food cost trend this week?', '{}', NULL, NULL, '{"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb05', '22222222-2222-4222-8222-222222222222', 'assistant', 'Food cost stayed near target. Cheese and tomato usage remain the largest variance drivers.', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2}', NULL, NULL, '{"confidence":0.88,"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb06', '22222222-2222-4222-8222-222222222222', 'user', 'Summarize the two largest actions.', '{}', NULL, NULL, '{"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb07', '33333333-3333-4333-8333-333333333333', 'user', 'What dough should we prep first tomorrow?', '{}', NULL, NULL, '{"demo":true}'),
    ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb08', '33333333-3333-4333-8333-333333333333', 'assistant', 'Start with dinner-service dough, then lunch backup. The first proof batch should be ready by 10:15.', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3}', 'https://audio.carmel.example/prep-answer.wav', 'Start with dinner-service dough, then lunch backup. The first proof batch should be ready by 10:15.', '{"confidence":0.9,"demo":true}')
) AS seed(id, conversation_id, role, content, artifact_ids, audio_url, transcript, metadata)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_traces (
    id, conversation_id, input_message_id, output_message_id, input_artifact_ids,
    output_artifact_ids, status, environment, app_version, started_at, completed_at,
    latency_ms, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.conversation_id::uuid, seed.input_message_id::uuid, seed.output_message_id::uuid,
       seed.input_artifact_ids::uuid[], seed.output_artifact_ids::uuid[], 'success', 'development',
       'demo-1.0', seed.started_at, seed.completed_at, seed.latency_ms, seed.metadata::jsonb
FROM (VALUES
    ('cccccccc-cccc-4ccc-8ccc-ccccccccccc1', '11111111-1111-4111-8111-111111111111', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb01', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb02', '{}', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1}', 'completed', (CURRENT_DATE - 1)::timestamptz + TIME '10:00', (CURRENT_DATE - 1)::timestamptz + TIME '10:00' + INTERVAL '2.4 seconds', 2400, '{"route":"inventory_agent","demo":true}'),
    ('cccccccc-cccc-4ccc-8ccc-ccccccccccc2', '22222222-2222-4222-8222-222222222222', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb04', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb05', '{}', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2}', 'completed', (CURRENT_DATE - 1)::timestamptz + TIME '14:00', (CURRENT_DATE - 1)::timestamptz + TIME '14:00' + INTERVAL '3.1 seconds', 3100, '{"route":"finance_agent","demo":true}'),
    ('cccccccc-cccc-4ccc-8ccc-ccccccccccc3', '33333333-3333-4333-8333-333333333333', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb07', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb08', '{}', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3}', 'completed', CURRENT_DATE::timestamptz + TIME '07:20', CURRENT_DATE::timestamptz + TIME '07:20' + INTERVAL '1.8 seconds', 1800, '{"route":"ops_agent","demo":true}')
) AS seed(id, conversation_id, input_message_id, output_message_id, input_artifact_ids, output_artifact_ids, status, started_at, completed_at, latency_ms, metadata)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_spans (
    id, trace_id, parent_span_id, input_artifact_ids, output_artifact_ids, span_kind,
    name, status, input, output, error, model, provider, prompt_tokens,
    completion_tokens, total_tokens, cost_usd, started_at, completed_at, latency_ms, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.trace_id::uuid, seed.parent_span_id::uuid, seed.input_artifact_ids::uuid[],
       seed.output_artifact_ids::uuid[], seed.span_kind, seed.name, 'success', seed.input::jsonb,
       seed.output::jsonb, NULL, seed.model, seed.provider, seed.prompt_tokens,
       seed.completion_tokens, seed.prompt_tokens + seed.completion_tokens,
       seed.cost_usd, seed.started_at, seed.completed_at, seed.latency_ms, seed.metadata::jsonb
FROM (VALUES
    ('dddddddd-dddd-4ddd-8ddd-ddddddddddd1', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1', NULL, '{}', '{}', 'llm', 'Inventory stock agent', '{"question":"Which ingredients are at risk?"}', '{"answer":"Fresh basil and heavy cream are below target."}', 'gpt-4o-mini', 'openai', 640, 180, 0.0021, (CURRENT_DATE - 1)::timestamptz + TIME '10:00', (CURRENT_DATE - 1)::timestamptz + TIME '10:00' + INTERVAL '1.5 seconds', 1500, '{"demo":true}'),
    ('dddddddd-dddd-4ddd-8ddd-ddddddddddd2', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1', 'dddddddd-dddd-4ddd-8ddd-ddddddddddd1', '{}', '{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1}', 'tool', 'Calculate stock risk', '{"horizon_days":1}', '{"low_stock":["Fresh Basil","Heavy Cream"]}', NULL, NULL, 0, 0, 0.0000, (CURRENT_DATE - 1)::timestamptz + TIME '10:00' + INTERVAL '1.5 seconds', (CURRENT_DATE - 1)::timestamptz + TIME '10:00' + INTERVAL '2.4 seconds', 900, '{"demo":true}'),
    ('dddddddd-dddd-4ddd-8ddd-ddddddddddd3', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc2', NULL, '{}', '{}', 'llm', 'Cost review agent', '{"question":"How did food cost trend?"}', '{"answer":"Food cost stayed near target."}', 'gpt-4o-mini', 'openai', 720, 210, 0.0027, (CURRENT_DATE - 1)::timestamptz + TIME '14:00', (CURRENT_DATE - 1)::timestamptz + TIME '14:00' + INTERVAL '3.1 seconds', 3100, '{"demo":true}'),
    ('dddddddd-dddd-4ddd-8ddd-ddddddddddd4', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc3', NULL, '{}', '{}', 'llm', 'Ops scheduling agent', '{"question":"What dough should we prep first?"}', '{"answer":"Start with dinner-service dough."}', 'gpt-4o-mini', 'openai', 520, 140, 0.0018, CURRENT_DATE::timestamptz + TIME '07:20', CURRENT_DATE::timestamptz + TIME '07:20' + INTERVAL '1.8 seconds', 1800, '{"demo":true}')
) AS seed(id, trace_id, parent_span_id, input_artifact_ids, output_artifact_ids, span_kind, name, input, output, model, provider, prompt_tokens, completion_tokens, cost_usd, started_at, completed_at, latency_ms, metadata)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_scores (
    id, trace_id, span_id, name, value, source, comment, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.trace_id::uuid, seed.span_id::uuid, seed.name, seed.value, seed.source,
       seed.comment, seed.metadata::jsonb
FROM (VALUES
    ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1', 'dddddddd-dddd-4ddd-8ddd-ddddddddddd1', 'answer_relevance', 0.94, 'evaluator', 'Directly answered prep risk question.', '{"demo":true}'),
    ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee2', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1', 'dddddddd-dddd-4ddd-8ddd-ddddddddddd2', 'tool_accuracy', 0.97, 'evaluator', 'Stock risk matched current demo inventory.', '{"demo":true}'),
    ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee3', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc2', 'dddddddd-dddd-4ddd-8ddd-ddddddddddd3', 'answer_relevance', 0.90, 'evaluator', 'Provided useful cost trend summary.', '{"demo":true}'),
    ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee4', 'cccccccc-cccc-4ccc-8ccc-ccccccccccc3', 'dddddddd-dddd-4ddd-8ddd-ddddddddddd4', 'operational_usability', 0.92, 'user', 'Clear prep sequence for the morning team.', '{"demo":true}')
) AS seed(id, trace_id, span_id, name, value, source, comment, metadata)
ON CONFLICT (id) DO NOTHING;

INSERT INTO ai_artifact_versions (
    id, artifact_id, version_number, parent_version_id, url, content_hash, metadata
)
OVERRIDING SYSTEM VALUE
SELECT seed.id::uuid, seed.artifact_id::uuid, seed.version_number, seed.parent_version_id::uuid,
       seed.url, seed.content_hash, seed.metadata::jsonb
FROM (VALUES
    ('ffffffff-ffff-4fff-8fff-fffffffffff1', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', 1, NULL, 'https://ai.carmel.example/artifacts/tonight-stock-risk.json', 'sha256:demo-stock-risk-v1', '{"demo":true}'),
    ('ffffffff-ffff-4fff-8fff-fffffffffff2', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', 2, 'ffffffff-ffff-4fff-8fff-fffffffffff1', 'https://ai.carmel.example/artifacts/tonight-stock-risk-v2.json', 'sha256:demo-stock-risk-v2', '{"demo":true}')
) AS seed(id, artifact_id, version_number, parent_version_id, url, content_hash, metadata)
ON CONFLICT (id) DO NOTHING;

COMMIT;
