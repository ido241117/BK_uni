// Build an application catalog from a previously imported local source batch.
// One transaction: no partial application version is visible on errors.
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const root = path.resolve(__dirname, '..');
const { Client } = createRequire(path.resolve(root, '../Backend/package.json'))('pg');
const schemaSql = fs.readFileSync(path.join(root, 'backend/sql/001_academic_catalog.sql'), 'utf8');
const batch = Number(process.argv[2] || 1);
if (!Number.isSafeInteger(batch) || batch <= 0) throw Error('Invalid source batch ID');

const operations = [
  ['curriculum', `INSERT INTO pods_catalog.curriculum(source_code)
    SELECT source_code FROM pods_academic_source.program WHERE batch_id=$1 ON CONFLICT(source_code) DO NOTHING`],
  ['curriculum_version', `INSERT INTO pods_catalog.curriculum_version(curriculum_id,source_batch_id,source_record_id,source_version,name,cohort,total_credits,source_payload)
    SELECT c.id,s.batch_id,s.source_id,s.payload->>'source_version',s.payload->>'name',
      (s.payload->>'cohort')::int,(s.payload->>'total_credits')::numeric,s.payload
    FROM pods_academic_source.program s JOIN pods_catalog.curriculum c ON c.source_code=s.source_code WHERE s.batch_id=$1`],
  ['course', `INSERT INTO pods_catalog.course(code) SELECT code FROM pods_academic_source.course WHERE batch_id=$1 ON CONFLICT(code) DO NOTHING`],
  ['curriculum_course', `INSERT INTO pods_catalog.curriculum_course(version_id,course_id,source_record_id,name,credits,recommended_year,recommended_term,source_payload)
    SELECT v.id,c.id,s.source_id,sc.payload->>'name',(sc.payload->>'credits')::numeric,
      (s.payload->>'recommended_year')::int,(s.payload->>'recommended_term')::int,s.payload
    FROM pods_academic_source.program_course s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    JOIN pods_academic_source.course sc ON sc.batch_id=s.batch_id AND sc.source_id=s.course_id
    JOIN pods_catalog.course c ON c.code=sc.code WHERE s.batch_id=$1`],
  ['specialization', `INSERT INTO pods_catalog.specialization(version_id,source_record_id,code,name,source_payload)
    SELECT v.id,s.source_id,s.payload->>'code',s.payload->>'name',s.payload FROM pods_academic_source.specialization s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id WHERE s.batch_id=$1`],
  ['requirement_group', `INSERT INTO pods_catalog.requirement_group(version_id,source_record_id,specialization_id,name,source_kind,source_pool_scope,required_count,required_credits,source_payload)
    SELECT v.id,s.source_id,sp.id,s.payload->>'name',s.payload->>'kind',s.payload->>'pool_scope',
      (s.payload->>'required_count')::numeric,(s.payload->>'required_credits')::numeric,s.payload
    FROM pods_academic_source.requirement_group s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    LEFT JOIN pods_catalog.specialization sp ON sp.version_id=v.id AND sp.source_record_id=s.specialization_id WHERE s.batch_id=$1`],
  ['group_parent', `UPDATE pods_catalog.requirement_group g SET parent_id=p.id
    FROM pods_academic_source.requirement_group s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    JOIN pods_catalog.requirement_group p ON p.version_id=v.id AND p.source_record_id=s.parent_group_id
    WHERE s.batch_id=$1 AND g.version_id=v.id AND g.source_record_id=s.source_id`],
  ['group_course', `INSERT INTO pods_catalog.group_course(version_id,group_id,course_id,source_record_id,source_payload)
    SELECT v.id,g.id,c.id,s.source_id,s.payload FROM pods_academic_source.group_course s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    JOIN pods_catalog.requirement_group g ON g.version_id=v.id AND g.source_record_id=s.group_id
    JOIN pods_academic_source.course sc ON sc.batch_id=s.batch_id AND sc.source_id=s.course_id
    JOIN pods_catalog.course c ON c.code=sc.code WHERE s.batch_id=$1`],
  ['course_relation', `INSERT INTO pods_catalog.course_relation(version_id,course_id,related_course_id,source_relation_type,source_record_id,source_payload)
    SELECT v.id,c.id,r.id,s.type,s.source_id,s.payload FROM pods_academic_source.course_relation s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    JOIN pods_academic_source.course sc ON sc.batch_id=s.batch_id AND sc.source_id=s.course_id
    JOIN pods_academic_source.course sr ON sr.batch_id=s.batch_id AND sr.source_id=s.related_course_id
    JOIN pods_catalog.course c ON c.code=sc.code JOIN pods_catalog.course r ON r.code=sr.code WHERE s.batch_id=$1`],
  ['requirement', `INSERT INTO pods_catalog.requirement(version_id,source_record_id,name,detail,source_payload)
    SELECT v.id,s.source_id,s.payload->>'name',s.payload->>'detail',s.payload FROM pods_academic_source.regulation s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id WHERE s.batch_id=$1`],
  ['category', `INSERT INTO pods_catalog.category(version_id,source_record_id,name,source_payload)
    SELECT v.id,s.source_id,s.payload->>'name',s.payload FROM pods_academic_source.category s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id WHERE s.batch_id=$1`],
  ['category_course', `INSERT INTO pods_catalog.category_course(version_id,category_id,course_id,source_record_id,source_payload)
    SELECT v.id,g.id,c.id,s.source_id,s.payload FROM pods_academic_source.category_course s
    JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
    JOIN pods_catalog.category g ON g.version_id=v.id AND g.source_record_id=s.category_id
    JOIN pods_academic_source.course sc ON sc.batch_id=s.batch_id AND sc.source_id=s.course_id
    JOIN pods_catalog.course c ON c.code=sc.code WHERE s.batch_id=$1`],
];
const sourceCounts = {curriculum_version:'program',curriculum_course:'program_course',specialization:'specialization',requirement_group:'requirement_group',group_course:'group_course',course_relation:'course_relation',requirement:'regulation',category:'category',category_course:'category_course'};

async function main() {
  const password = fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim();
  const db = new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password,ssl:false});
  await db.connect();
  try {
    if (!(await db.query("SELECT to_regclass('pods_source.ownership_marker') AS marker")).rows[0].marker) throw Error('Pods ownership marker missing');
    await db.query('BEGIN');
    await db.query("SELECT pg_advisory_xact_lock(hashtext('pods_catalog_import'))");
    if (!(await db.query('SELECT id FROM pods_academic_source.import_batch WHERE id=$1',[batch])).rowCount) throw Error('Source batch not found');
    await db.query(schemaSql);
    const already = await db.query('SELECT count(*)::int AS n FROM pods_catalog.curriculum_version WHERE source_batch_id=$1',[batch]);
    if (already.rows[0].n) { await db.query('COMMIT'); console.log(JSON.stringify({status:'already_imported',batch,versions:already.rows[0].n})); return; }
    const counts = {};
    for (const [name, sql] of operations) {
      const result = await db.query(sql,[batch]); counts[name]=result.rowCount;
      if (sourceCounts[name]) {
        const expected = await db.query(`SELECT count(*)::int AS n FROM pods_academic_source."${sourceCounts[name]}" WHERE batch_id=$1`,[batch]);
        if (result.rowCount !== expected.rows[0].n) throw Error(`Count mismatch: ${name}: ${result.rowCount}/${expected.rows[0].n}`);
      }
    }
    const missingParents = await db.query(`SELECT count(*)::int AS n FROM pods_academic_source.requirement_group s
      JOIN pods_catalog.curriculum_version v ON v.source_batch_id=s.batch_id AND v.source_record_id=s.curriculum_id
      JOIN pods_catalog.requirement_group g ON g.version_id=v.id AND g.source_record_id=s.source_id
      WHERE s.batch_id=$1 AND ((s.parent_group_id IS NOT NULL AND g.parent_id IS NULL) OR (s.specialization_id IS NOT NULL AND g.specialization_id IS NULL))`,[batch]);
    if (missingParents.rows[0].n) throw Error('Missing group parent or specialization');
    await db.query('COMMIT');
    console.log(JSON.stringify({status:'imported',batch,counts},null,2));
  } catch (err) { await db.query('ROLLBACK').catch(()=>{}); throw err; }
  finally { await db.end(); }
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
