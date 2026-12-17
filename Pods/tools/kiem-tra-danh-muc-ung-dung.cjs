const fs=require('fs'), path=require('path'), {createRequire}=require('module');
const root=path.resolve(__dirname,'..');
const {Client}=createRequire(path.resolve(root,'../Backend/package.json'))('pg');
async function main(){
  const db=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password:fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim(),ssl:false});
  await db.connect();
  try {
    await db.query('BEGIN');
    const result=await db.query(`SELECT v.id, v.verification_status,
      (SELECT count(*)::int FROM pods_catalog.curriculum_course cc WHERE cc.version_id=v.id) courses,
      (SELECT count(*)::int FROM pods_catalog.requirement_group g WHERE g.version_id=v.id) groups,
      (SELECT count(*)::int FROM pods_catalog.course_relation r WHERE r.version_id=v.id) relations
      FROM pods_catalog.curriculum c JOIN pods_catalog.curriculum_version v ON v.curriculum_id=c.id
      WHERE c.source_code=$1`,['DH_CQ_MT_KHM_2023']);
    if(result.rowCount!==1) throw Error('Expected one KHMT 2023 version');
    const v=result.rows[0];
    if(v.courses!==96 || v.groups!==10 || v.relations!==37 || v.verification_status!=='unverified') throw Error('Unexpected KHMT catalog values');
    const edges=await db.query(`SELECT a.code course,b.code related,r.source_relation_type type FROM pods_catalog.course_relation r
      JOIN pods_catalog.course a ON a.id=r.course_id JOIN pods_catalog.course b ON b.id=r.related_course_id
      WHERE r.version_id=$1 AND a.code='CO4337'`,[v.id]);
    for(const [related,type] of [['CO3335','prerequisite'],['CO4029','prerequisite']])
      if(!edges.rows.some(x=>x.related===related && x.type===type)) throw Error('Missing example relation');
    const cross=await db.query(`SELECT g.id group_id,cc.version_id,cc.course_id FROM pods_catalog.requirement_group g
      JOIN pods_catalog.curriculum_course cc ON cc.version_id<>g.version_id LIMIT 1`);
    await db.query('SAVEPOINT reject_cross_program');
    let rejected=false;
    try {const x=cross.rows[0]; await db.query(`INSERT INTO pods_catalog.group_course(version_id,group_id,course_id,source_record_id,source_payload)
      VALUES($1,$2,$3,gen_random_uuid(),'{}')`,[x.version_id,x.group_id,x.course_id]);}
    catch(e){if(e.code!=='23503')throw e; rejected=true;}
    await db.query('ROLLBACK TO SAVEPOINT reject_cross_program');
    if(!rejected)throw Error('Cross-program group was not rejected');
    console.log(JSON.stringify({khmt_2023:{courses:v.courses,groups:v.groups,relations:v.relations},example_relations:edges.rows.length,cross_program_rejected:rejected}));
    await db.query('ROLLBACK');
  } finally {await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
