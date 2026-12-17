// Import an explicitly unverified snapshot; never writes to the shared BK_uni database.
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const root = path.resolve(__dirname, '..');
const requireBackend = createRequire(path.resolve(root, '../Backend/package.json'));
const { Client } = requireBackend('pg');

async function main() {
  const snapshot = JSON.parse(fs.readFileSync(path.join(root, 'data/bkuni-quan-he-tham-khao/snapshot.json'), 'utf8'));
  if (!Array.isArray(snapshot.relations) || !snapshot.relations.length || !snapshot.captured_at) throw Error('Invalid snapshot');
  const password = fs.readFileSync(path.join(root, '.runtime/password'), 'utf8').trim();
  const db = new Client({ host: '127.0.0.1', port: 25432, database: 'pods_local', user: 'pods', password, ssl: false });
  await db.connect();
  try {
    const marker = await db.query("SELECT to_regclass('pods_source.ownership_marker') AS marker");
    if (!marker.rows[0].marker) throw Error('Pods ownership marker missing');
    await db.query('BEGIN');
    await db.query(`CREATE TABLE IF NOT EXISTS pods_source.bkuni_relation_candidates (
      curriculum_source_id bigint NOT NULL,
      curriculum_source_code text NOT NULL,
      curriculum_source_version text,
      bkuni_curriculum_code text NOT NULL,
      cohort integer,
      course_code text NOT NULL,
      related_course_code text NOT NULL,
      relation_type text NOT NULL,
      captured_at timestamptz NOT NULL,
      verification_status text NOT NULL DEFAULT 'unverified',
      PRIMARY KEY (curriculum_source_code, course_code, related_course_code, relation_type)
    )`);
    const result = await db.query(`
      INSERT INTO pods_source.bkuni_relation_candidates
        (curriculum_source_id, curriculum_source_code, curriculum_source_version, bkuni_curriculum_code,
         cohort, course_code, related_course_code, relation_type, captured_at)
      SELECT x.source_id, x.source_code, x.source_version, x.curriculum_code,
             x.cohort, x.course_code, x.related_code, x.type, $2::timestamptz
      FROM jsonb_to_recordset($1::jsonb) AS x(source_id bigint, source_code text, source_version text,
        curriculum_code text, cohort integer, course_code text, related_code text, type text)
      ON CONFLICT (curriculum_source_code, course_code, related_course_code, relation_type)
      DO UPDATE SET curriculum_source_id=EXCLUDED.curriculum_source_id,
        curriculum_source_version=EXCLUDED.curriculum_source_version,
        bkuni_curriculum_code=EXCLUDED.bkuni_curriculum_code, cohort=EXCLUDED.cohort,
        captured_at=EXCLUDED.captured_at`, [JSON.stringify(snapshot.relations), snapshot.captured_at]);
    const counts = await db.query(`SELECT count(*)::int AS relations,
      count(DISTINCT r.curriculum_source_code)::int AS programs,
      count(*) FILTER (WHERE c.source_id IS NOT NULL AND c.source_code=r.curriculum_source_code)::int AS exact_id_code_matches,
      count(*) FILTER (WHERE c.source_id IS NULL OR c.source_code IS DISTINCT FROM r.curriculum_source_code)::int AS missing_or_mismatch
      FROM pods_source.bkuni_relation_candidates r LEFT JOIN pods_source.curriculum_catalog c ON c.source_id=r.curriculum_source_id`);
    const programs = await db.query(`SELECT count(*)::int AS catalog,
      count(*) FILTER (WHERE EXISTS (SELECT 1 FROM pods_source.bkuni_relation_candidates r WHERE r.curriculum_source_id=c.source_id AND r.curriculum_source_code=c.source_code))::int AS with_relations
      FROM pods_source.curriculum_catalog c`);
    await db.query('COMMIT');
    console.log(JSON.stringify({ upserted: result.rowCount, ...counts.rows[0], ...programs.rows[0] }, null, 2));
  } catch (error) {
    await db.query('ROLLBACK').catch(() => {});
    throw error;
  } finally { await db.end(); }
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
