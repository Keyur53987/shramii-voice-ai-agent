CREATE TABLE IF NOT EXISTS customer (
    id text PRIMARY KEY,
    do_not_call boolean NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS technician (
    id text PRIMARY KEY,
    display_name text NOT NULL
);

CREATE TABLE IF NOT EXISTS technician_slot (
    service_date date NOT NULL,
    technician_id text NOT NULL REFERENCES technician,
    start_time time NOT NULL CHECK (start_time IN ('09:00', '11:00', '14:00', '16:00')),
    PRIMARY KEY (service_date, technician_id, start_time)
);

CREATE TABLE IF NOT EXISTS visit (
    service_date date NOT NULL,
    id text NOT NULL,
    customer_id text NOT NULL REFERENCES customer,
    technician_id text NOT NULL,
    start_time time NOT NULL,
    PRIMARY KEY (service_date, id),
    UNIQUE (service_date, technician_id, start_time),
    FOREIGN KEY (service_date, technician_id, start_time) REFERENCES technician_slot
);

CREATE TABLE IF NOT EXISTS waitlist (
    service_date date NOT NULL,
    customer_id text NOT NULL REFERENCES customer,
    queue_position integer NOT NULL CHECK (queue_position > 0),
    preferred_slots time[] NOT NULL,
    PRIMARY KEY (service_date, customer_id),
    UNIQUE (service_date, queue_position)
);

CREATE TABLE IF NOT EXISTS call_response (
    attempt_id uuid PRIMARY KEY,
    service_date date NOT NULL,
    visit_id text NOT NULL,
    raw_key text,
    outcome text NOT NULL CHECK (
        outcome IN ('confirm', 'cancel', 'reschedule', 'wrong_key', 'no_answer', 'suppressed')
    ),
    recorded_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (service_date, visit_id) REFERENCES visit
);

CREATE TABLE IF NOT EXISTS final_schedule (
    service_date date NOT NULL,
    technician_id text NOT NULL,
    start_time time NOT NULL,
    customer_id text NOT NULL REFERENCES customer,
    visit_id text,
    status text NOT NULL CHECK (status IN ('held', 'confirmed', 'waitlist_offer')),
    reason text NOT NULL,
    PRIMARY KEY (service_date, technician_id, start_time),
    UNIQUE (service_date, customer_id),
    FOREIGN KEY (service_date, technician_id, start_time) REFERENCES technician_slot,
    FOREIGN KEY (service_date, visit_id) REFERENCES visit,
    CHECK ((status = 'waitlist_offer') = (visit_id IS NULL))
);

CREATE TABLE IF NOT EXISTS mongo_outbox (
    attempt_id uuid PRIMARY KEY REFERENCES call_response,
    payload jsonb NOT NULL,
    delivered_at timestamptz
);
