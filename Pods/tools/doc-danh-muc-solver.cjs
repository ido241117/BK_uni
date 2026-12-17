// Read one exact Pods curriculum version, without any student records.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..');
const {Client}=createRequire(path.resolve(root,'../Backend/package.json'))('pg');
async function main(){
 const code=process.argv[2],versionId=process.argv[3]||null;
 if(!code)throw Error('Usage: node doc-danh-muc-solver.cjs CURRICULUM_CODE [VERSION_ID]');
 const db=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password:fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim(),ssl:false});
 await db.connect();
 try{
  await db.query('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');
  const versions=await db.query(`SELECT v.id,v.source_batch_id,v.source_version,v.verification_status,c.source_code
    FROM pods_catalog.curriculum c JOIN pods_catalog.curriculum_version v ON v.curriculum_id=c.id
    WHERE c.source_code=$1 AND ($2::uuid IS NULL OR v.id=$2::uuid)`,[code,versionId]);
  if(versions.rowCount!==1)throw Error(`Expected one exact curriculum version; found ${versions.rowCount}`);
  const version=versions.rows[0],id=version.id;
  const queries={
   courses:`SELECT c.code,cc.name,cc.credits,cc.recommended_year,cc.recommended_term FROM pods_catalog.curriculum_course cc JOIN pods_catalog.course c ON c.id=cc.course_id WHERE cc.version_id=$1 ORDER BY c.code`,
   groups:`SELECT id,parent_id,specialization_id,name,source_kind,source_pool_scope,required_count,required_credits,
      source_payload->>'pool_course_credits' AS source_pool_course_credits,
      source_payload->>'recommended_year' AS source_recommended_year,
      source_payload->>'recommended_term' AS source_recommended_term
      FROM pods_catalog.requirement_group WHERE version_id=$1 ORDER BY id`,
   group_courses:`SELECT g.group_id,c.code FROM pods_catalog.group_course g JOIN pods_catalog.course c ON c.id=g.course_id WHERE g.version_id=$1 ORDER BY g.group_id,c.code`,
   relations:`SELECT a.code course,b.code related_course,r.source_relation_type,r.verification_status FROM pods_catalog.course_relation r JOIN pods_catalog.course a ON a.id=r.course_id JOIN pods_catalog.course b ON b.id=r.related_course_id WHERE r.version_id=$1 ORDER BY a.code,b.code,r.source_relation_type`,
   specializations:`SELECT id,code,name FROM pods_catalog.specialization WHERE version_id=$1 ORDER BY id`,
   requirements:`SELECT name,detail FROM pods_catalog.requirement WHERE version_id=$1 ORDER BY name`,
   categories:`SELECT id,name FROM pods_catalog.category WHERE version_id=$1 ORDER BY id`,
   category_courses:`SELECT g.category_id,c.code FROM pods_catalog.category_course g JOIN pods_catalog.course c ON c.id=g.course_id WHERE g.version_id=$1 ORDER BY g.category_id,c.code`,
  };
  const data={version};
  for(const [name,sql] of Object.entries(queries))data[name]=(await db.query(sql,[id])).rows;
  await db.query('ROLLBACK');
  process.stdout.write(JSON.stringify(data));
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e;}finally{await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
