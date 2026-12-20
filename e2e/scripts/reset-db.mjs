// Recreates the disposable E2E database and creates the E2E administrator. Short-lived; exits when done.
//
// The Backend only accepts DB_NAME=bk_uni_3, so the E2E database must live in a SEPARATE, disposable PostgreSQL
// server (default: localhost:55432, e.g. `docker run --rm -p 55432:5432 -e POSTGRES_PASSWORD=e2e postgres:17`).
// This script drops and recreates bk_uni_3 on that server, so it refuses port 5432 unless E2E_DB_CONFIRM_RESET=1.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import bcrypt from 'bcryptjs';
import pg from 'pg';
import { E2E } from '../e2e.config.mjs';

const baseline = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'Backend', 'src', 'database', 'baseline');
const { host, port, user, password } = E2E.db;

if (!['localhost', '127.0.0.1', '::1'].includes(host)) throw new Error('E2E database must be local');
if (port === 5432 && process.env.E2E_DB_CONFIRM_RESET !== '1') {
    throw new Error('Refusing to drop bk_uni_3 on port 5432. Use a separate PostgreSQL (E2E_DB_PORT) or set E2E_DB_CONFIRM_RESET=1.');
}

const admin = new pg.Client({ host, port, user, password, database: 'postgres' });
await admin.connect();
await admin.query('DROP DATABASE IF EXISTS bk_uni_3 WITH (FORCE)');
await admin.query('CREATE DATABASE bk_uni_3');
await admin.end();

const db = new pg.Client({ host, port, user, password, database: 'bk_uni_3' });
await db.connect();
for (const file of ['01-schema.sql', '06-student-planner-settings.sql', '07-planning-rules.sql']) {
    await db.query(readFileSync(join(baseline, file), 'utf8'));
    console.log('applied', file);
}
await db.query("INSERT INTO bk_uni.users (email, password_hash, role) VALUES ($1, $2, 'admin')",
    [E2E.admin.email, await bcrypt.hash(E2E.admin.password, 10)]);
console.log('created administrator', E2E.admin.email);
await db.end();
