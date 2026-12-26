CREATE TABLE orders(
    order_id TEXT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'CREATED',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE webhook_events(
    provider TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reaper_tries INT NOT NULL DEFAULT 0,
    PRIMARY KEY (provider,event_id)
);

CREATE TABLE outbox(
    id BIGSERIAL PRIMARY KEY,
    order_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE fulfilments(
    idempotency_key TEXT PRIMARY KEY,
    order_id TEXT NOT NULL
);

CREATE TABLE mismatches (
    id             BIGSERIAL PRIMARY KEY,
    order_id       TEXT NOT NULL,
    our_state      TEXT NOT NULL,
    provider_state TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved       BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (order_id, provider_state)
);

CREATE TABLE agent_runs (
    id             BIGSERIAL PRIMARY KEY,
    case_id        TEXT NOT NULL,
    step           INT NOT NULL,
    tool           TEXT NOT NULL,
    args           JSONB,
    result_preview TEXT,
    tokens         INT NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE proposals (
    id          BIGSERIAL PRIMARY KEY,
    case_id     TEXT NOT NULL,
    order_id    TEXT NOT NULL,
    cause       TEXT NOT NULL,
    explanation TEXT,
    action      TEXT NOT NULL,
    action_args JSONB,
    status      TEXT NOT NULL DEFAULT 'pending',
    result      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at  TIMESTAMPTZ
);

-- benchmark baseline only
CREATE TABLE naive_orders (order_id TEXT PRIMARY KEY, state TEXT);
CREATE TABLE naive_fulfilments (id BIGSERIAL PRIMARY KEY, order_id TEXT);