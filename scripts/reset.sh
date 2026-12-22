#!/bin/bash
docker compose exec -T postgres psql -U pwg -d pwg -c "TRUNCATE orders, webhook_events, outbox, fulfilments, mismatches;"
docker compose exec -T redis redis-cli FLUSHALL