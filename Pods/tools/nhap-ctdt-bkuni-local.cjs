// Load the local academic snapshot into an isolated, versioned Pods staging schema.
// This script never connects to, or writes to, the BK_uni source database.
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { createRequire } = require('module');
const root = path.resolve(__dirname, '..');
const req = createRequire(path.resolve(root, '../Backend/package.json'));
const { Client } = req('pg');
const dir = path.join(root, 'data/bkuni-hoc-vu');

// The original row remains available for fields not yet modeled and audit.
const tables = [
  ['program', 'curricula', ['source_code']],
  ['course', 'courses', ['code']],
  ['specialization', 'curriculum_specializations', ['curriculum_id']],
  ['program_course', 'curriculum_courses', ['curriculum_id', 'course_id']],
  ['requirement_group', 'course_groups', ['curriculum_id', 'parent_group_id', 'specialization_id']],
  ['group_course', 'course_group_members', ['curriculum_id', 'group_id', 'course_id']],
  ['course_relation', 'course_relations', ['curriculum_id', 'course_id', 'related_course_id', 'type']],
  ['regulation', 'curriculum_regulations', ['curriculum_id']],
  ['category', 'course_categories', ['curriculum_id']],
  ['category_course', 'course_category_members', ['curriculum_id', 'category_id', 'course_id']],
];
const textFields = new Set(['source_code', 'code', 'type']);

async function main() {
  const manifestBytes = fs.readFileSync(path.join(dir, 'manifest.json'));
  const manifest = JSON.parse(manifestBytes);
  if (manifest.contains_student_records !== false || !manifest.captured_at) throw Error('Invalid academic snapshot manifest');
  const datasets = tables.map(([target, source, fields]) => {
    const bytes = fs.readFileSync(path.join(dir, `${source}.json`));
    const rows = JSON.parse(bytes);
    if (!Array.isArray(rows) || rows.length !== manifest.tables[source]?.rows) throw Error(`Invalid row count: ${source}`);
    return { target, source, fields, rows, hash: crypto.createHash('sha256').update(bytes).digest('hex') };
  });
  const digest = crypto.createHash('sha256').update(JSON.stringify(datasets.map(({source,hash}) => [source,hash]))).digest('hex');
  const password = fs.readFileSync(path.join(root, '.runtime/password'), 'utf8').trim();
  const db = new Client({host:'127.0.0.1', port:25432, database:'pods_local', user:'pods', password, ssl:false});
  await db.connect();
  try {
    const marker = await db.query("SELECT to_regclass('pods_source.ownership_marker') AS marker");
    if (!marker.rows[0].marker) throw Error('Pods ownership marker missing');
    await db.query('BEGIN');
    await db.query('CREATE SCHEMA IF NOT EXISTS pods_academic_source');
    await db.query(`CREATE TABLE IF NOT EXISTS pods_academic_source.import_batch (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, digest text NOT NULL UNIQUE,
      source_description text NOT NULL, source_captured_at timestamptz NOT NULL,
      imported_at timestamptz NOT NULL DEFAULT now(), verification_status text NOT NULL DEFAULT 'unverified')`);
    for (const {target, fields} of datasets) {
      const columns = fields.map(f => `"${f}" ${textFields.has(f) ? 'text' : 'uuid'}`).join(', ');
      await db.query(`CREATE TABLE IF NOT EXISTS pods_academic_source."${target}" (
        batch_id bigint NOT NULL REFERENCES pods_academic_source.import_batch(id),
        source_id uuid NOT NULL, ${columns}, payload jsonb NOT NULL, PRIMARY KEY(batch_id, source_id))`);
    }
    const inserted = await db.query(`INSERT INTO pods_academic_source.import_batch(digest,source_description,source_captured_at)
      VALUES ($1,$2,$3) ON CONFLICT(digest) DO NOTHING RETURNING id`, [digest,manifest.source,manifest.captured_at]);
    if (!inserted.rowCount) {
      const old = await db.query('SELECT id FROM pods_academic_source.import_batch WHERE digest=$1',[digest]);
      await db.query('COMMIT');
      console.log(JSON.stringify({status:'already_imported', batch:old.rows[0].id}));
      return;
    }
    const batch = inserted.rows[0].id;
    for (const {target,source,fields,rows} of datasets) {
      const columns = fields.map(f => `"${f}"`).join(',');
      const expressions = fields.map(f => textFields.has(f) ? `x->>'${f}'` : `nullif(x->>'${f}','')::uuid`).join(',');
      const result = await db.query(`INSERT INTO pods_academic_source."${target}" (batch_id,source_id,${columns},payload)
        SELECT $1,(x->>'id')::uuid,${expressions},x FROM jsonb_array_elements($2::jsonb) x`, [batch,JSON.stringify(rows)]);
      if (result.rowCount !== rows.length) throw Error(`Import count mismatch: ${source}`);
    }
    // Validate references inside the same version, before making the batch visible.
    const checks = [
      ['program_course','curriculum_id','program'], ['program_course','course_id','course'],
      ['specialization','curriculum_id','program'], ['requirement_group','curriculum_id','program'],
      ['requirement_group','parent_group_id','requirement_group'], ['requirement_group','specialization_id','specialization'],
      ['group_course','curriculum_id','program'], ['group_course','group_id','requirement_group'], ['group_course','course_id','course'],
      ['course_relation','curriculum_id','program'], ['course_relation','course_id','course'], ['course_relation','related_course_id','course'],
      ['regulation','curriculum_id','program'], ['category','curriculum_id','program'],
      ['category_course','curriculum_id','program'], ['category_course','category_id','category'], ['category_course','course_id','course'],
    ];
    for (const [child, column, parent] of checks) {
      const q = await db.query(`SELECT count(*)::int AS n FROM pods_academic_source."${child}" c
        LEFT JOIN pods_academic_source."${parent}" p ON p.batch_id=c.batch_id AND p.source_id=c."${column}"
        WHERE c.batch_id=$1 AND c."${column}" IS NOT NULL AND p.source_id IS NULL`, [batch]);
      if (q.rows[0].n) throw Error(`Broken reference: ${child}.${column} (${q.rows[0].n})`);
    }
    await db.query('COMMIT');
    console.log(JSON.stringify({status:'imported',batch,counts:Object.fromEntries(datasets.map(d=>[d.target,d.rows.length]))},null,2));
  } catch (err) { await db.query('ROLLBACK').catch(()=>{}); throw err; }
  finally { await db.end(); }
}
main().catch(err=>{console.error(err.message);process.exitCode=1});
