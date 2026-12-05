// Test with synthetic data inside a transaction; always roll back.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..');
const {Client}=createRequire(path.resolve(root,'../Backend/package.json'))('pg');
async function main(){
 const db=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password:fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim(),ssl:false});
 await db.connect();
 try{
  await db.query('BEGIN');
  const owners=(await db.query('SELECT gen_random_uuid() a,gen_random_uuid() b')).rows[0];
  const versions=(await db.query('SELECT id FROM pods_catalog.curriculum_version ORDER BY id LIMIT 2')).rows;
  if(versions.length!==2)throw Error('Need two local curriculum versions');
  const sync=(await db.query(`INSERT INTO pods_student.sync_batch(owner_id,curriculum_version_id,info_status,progress_status,grades_status,schedule_status)
    VALUES($1,$2,'success','success','success','success') RETURNING id`,[owners.a,versions[0].id])).rows[0].id;
  const group=(await db.query(`INSERT INTO pods_student.progress_group(sync_id,owner_id,source_group_id,source_group_type)
    VALUES($1,$2,'group-fake','TUCHON_TUDO') RETURNING id`,[sync,owners.a])).rows[0].id;
  await db.query(`INSERT INTO pods_student.progress_row(sync_id,owner_id,group_id,source_row_index,source_required_credits,source_earned_credits)
    VALUES($1,$2,$3,0,'9'::jsonb,'3'::jsonb)`,[sync,owners.a,group]);
  await db.query(`INSERT INTO pods_student.course_attempt(sync_id,owner_id,source_row_index,course_code,semester_code,interpreted_result)
    VALUES($1,$2,0,'FAKE01','T1','passed'),($1,$2,1,'FAKE01','T2','failed')`,[sync,owners.a]);
  await db.query(`INSERT INTO pods_student.schedule_course_candidate(sync_id,owner_id,course_code,semester_code,source_row_count)
    VALUES($1,$2,'OUTSIDE_FAKE','T3',2)`,[sync,owners.a]);
  await db.query(`INSERT INTO pods_student.sync_issue(sync_id,owner_id,source,issue_code)
    VALUES($1,$2,'schedule','schedule_course_credits_conflict')`,[sync,owners.a]);
  const plan=(await db.query("INSERT INTO pods_planning.scenario(owner_id,title) VALUES($1,'Synthetic plan') RETURNING id",[owners.a])).rows[0].id;
  async function rejected(name,sql,params,expected){
    await db.query('SAVEPOINT check_reject'); let code=null;
    try{await db.query(sql,params);}catch(e){code=e.code;}
    await db.query('ROLLBACK TO SAVEPOINT check_reject');
    if(code!==expected)throw Error(`${name}: expected ${expected}, got ${code}`);
  }
  const revisionSql=`INSERT INTO pods_planning.scenario_revision(scenario_id,owner_id,revision_number,curriculum_version_id,student_sync_id,contract_version,scenario_data)
    VALUES($1,$2,1,$3,$4,'test','{}')`;
  await rejected('unsealed snapshot',revisionSql,[plan,owners.a,versions[0].id,sync],'23514');
  await db.query('UPDATE pods_student.sync_batch SET sealed=true WHERE id=$1',[sync]);
  await db.query(revisionSql,[plan,owners.a,versions[0].id,sync]);
  await rejected('sealed metadata','UPDATE pods_student.sync_batch SET current_semester=$1 WHERE id=$2',['T4',sync],'55000');
  await rejected('sealed course insertion',`INSERT INTO pods_student.course_attempt(sync_id,owner_id,source_row_index,interpreted_result)
    VALUES($1,$2,2,'unknown')`,[sync,owners.a],'55000');
  await rejected('sealed group update','UPDATE pods_student.progress_group SET source_group_type=$1 WHERE id=$2',['OTHER',group],'55000');
  await rejected('sealed issue insert',`INSERT INTO pods_student.sync_issue(sync_id,owner_id,source,issue_code)
    VALUES($1,$2,'schedule','fake')`,[sync,owners.a],'55000');
  const otherPlan=(await db.query("INSERT INTO pods_planning.scenario(owner_id,title) VALUES($1,'Other synthetic plan') RETURNING id",[owners.b])).rows[0].id;
  await rejected('different owner',revisionSql,[otherPlan,owners.b,versions[0].id,sync],'23503');
  const otherVersionPlan=(await db.query("INSERT INTO pods_planning.scenario(owner_id,title) VALUES($1,'Other version') RETURNING id",[owners.a])).rows[0].id;
  await rejected('different curriculum',revisionSql,[otherVersionPlan,owners.a,versions[1].id,sync],'23503');
  const partial=(await db.query(`INSERT INTO pods_student.sync_batch(owner_id,info_status,progress_status,grades_status,schedule_status)
    VALUES($1,'success','failed','not_requested','not_requested') RETURNING id`,[owners.a])).rows[0].id;
  await rejected('failed progress has rows',`INSERT INTO pods_student.progress_group(sync_id,owner_id,source_group_id)
    VALUES($1,$2,'fake')`,[partial,owners.a],'23514');
  // Deleting an entire snapshot after its dependent plans are removed must work.
  await db.query('DELETE FROM pods_planning.scenario WHERE id=$1',[plan]);
  await db.query('DELETE FROM pods_student.sync_batch WHERE id=$1',[sync]);
  await db.query('ROLLBACK');
  console.log(JSON.stringify({source_rows_preserved:true,repeat_attempts_preserved:true,unsealed_reference_rejected:true,
    sealed_snapshot_immutable:true,owner_and_curriculum_checked:true,failed_source_rows_rejected:true,delete_and_rollback:true}));
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e;}finally{await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
