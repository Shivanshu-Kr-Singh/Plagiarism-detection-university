#!/bin/sh
# Save the data of the running docker-compose stack as the snapshot baked into the public demo image.
# Run from the repository root after seeding (python scripts/demo_data/seed_demo.py --wipe --yes).
set -eu
mkdir -p demo/snapshot/uploads
docker compose exec -T db sh -c \
  'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --routines --triggers --no-tablespaces --single-transaction project_db' \
  2>/dev/null > demo/snapshot/demo_db.sql
rm -f demo/snapshot/uploads/*
docker compose cp backend:/app/data/uploads/. demo/snapshot/uploads/
echo "Snapshot: $(grep -c 'INSERT INTO' demo/snapshot/demo_db.sql) INSERT statements, $(ls demo/snapshot/uploads | wc -l | tr -d ' ') papers"
