CREATE TABLE ORDERS(
    order_id TEXT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'CREATED',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE WEBHOOK_events(
    provider TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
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