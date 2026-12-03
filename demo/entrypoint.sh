#!/bin/sh
# Start MariaDB, load the demo data, then run the app. Everything is random per start and kept in the container.
set -eu

HOME_DIR="${HOME:-/home/user}"
DATADIR="$HOME_DIR/mysql"
SOCKET="$HOME_DIR/mysqld.sock"
PIDFILE="$HOME_DIR/mysqld.pid"
secret() { head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "$1"; }

ROOT_PASSWORD="$(secret 32)"
export DB_HOST=127.0.0.1 DB_PORT=3306 DB_NAME=project_db DB_USER=demo DB_PASSWORD="$(secret 32)"
export JWT_SECRET="$(secret 64)"

echo "[demo] initialising MariaDB"
rm -rf "$DATADIR"
mariadb-install-db --datadir="$DATADIR" --auth-root-authentication-method=normal --skip-test-db >/dev/null
mariadbd --datadir="$DATADIR" --socket="$SOCKET" --pid-file="$PIDFILE" --bind-address=127.0.0.1 --port=3306 \
  --skip-name-resolve --innodb-buffer-pool-size=64M --max-connections=60 >"$HOME_DIR/mariadb.log" 2>&1 &

for i in $(seq 1 60); do
  mariadb-admin --socket="$SOCKET" -uroot ping >/dev/null 2>&1 && break
  sleep 1
done
mariadb-admin --socket="$SOCKET" -uroot ping >/dev/null 2>&1 || { echo "[demo] MariaDB did not start"; tail -20 "$HOME_DIR/mariadb.log"; exit 1; }

echo "[demo] loading the demo class"
mariadb --socket="$SOCKET" -uroot <<SQL
ALTER USER 'root'@'localhost' IDENTIFIED BY '$ROOT_PASSWORD';
CREATE DATABASE project_db CHARACTER SET utf8mb4;
CREATE USER 'demo'@'127.0.0.1' IDENTIFIED BY '$DB_PASSWORD';
GRANT ALL PRIVILEGES ON project_db.* TO 'demo'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
# The snapshot comes from MySQL 8: use a collation MariaDB knows and drop the DEFINER clauses.
sed -e 's/utf8mb4_0900_ai_ci/utf8mb4_general_ci/g' -e 's/DEFINER=`[^`]*`@`[^`]*`//g' /app/demo/demo_db.sql \
  | mariadb --socket="$SOCKET" -uroot -p"$ROOT_PASSWORD" project_db

echo "[demo] starting the app on port ${PORT}"
exec uvicorn api.app:app --host 0.0.0.0 --port "${PORT}"
