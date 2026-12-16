import 'dotenv/config';
import { DataSource } from 'typeorm';
import { entities } from './entities';
import { getDatabaseOptions } from './database-options';

// The schema of bk_uni_3.bk_uni is defined by baseline/01, 06 and 07 (run in that order).
// The migrations in ./migrations belong to the old system and target a different schema.
// Register a migration here only for a schema change made after the baseline.
export default new DataSource({
  ...getDatabaseOptions(process.env),
  entities,
  migrations: [],
});
