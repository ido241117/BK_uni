// Synthetic records are inserted only inside a rolled-back transaction.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..');
const {Client}=createRequire(path.resolve(root,'../Backend/package.json'))('pg');
async function main(){
 const db=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password:fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim(),ssl:false});
 await db.connect();
 try{
  await db.query('BEGIN');
  const ids=(await db.query('SELECT gen_random_uuid() owner_a,gen_random_uuid() owner_b')).rows[0];
  const version=(await db.query('SELECT id FROM pods_catalog.curriculum_version LIMIT 1')).rows[0]?.id;
  if(!version)throw Error('Missing local curriculum');
  const plan=(await db.query("INSERT INTO pods_planning.scenario(owner_id,title) VALUES($1,'Synthetic scenario') RETURNING id",[ids.owner_a])).rows[0].id;
  const insertRevision=async(number,payload)=> (await db.query(`INSERT INTO pods_planning.scenario_revision
    (scenario_id,owner_id,revision_number,curriculum_version_id,contract_version,scenario_data)
    VALUES($1,$2,$3,$4,'draft-test',$5::jsonb) RETURNING id`,[plan,ids.owner_a,number,version,JSON.stringify(payload)])).rows[0].id;
  const r1=await insertRevision(1,{terms:[{code:'T1',enabled:true}]});
  const r2=await insertRevision(2,{terms:[{code:'T1',enabled:true},{code:'S1',enabled:true}]});
  await db.query(`INSERT INTO pods_planning.solve_run(revision_id,owner_id,solver_name,solver_version,result_status,result_data)
    VALUES($1,$2,'synthetic','test','timeout',$3::jsonb),($4,$2,'synthetic','test','infeasible',$3::jsonb)`,[r1,ids.owner_a,'{}',r2]);
  const count=(await db.query(`SELECT r.revision_number,s.result_status FROM pods_planning.scenario_revision r
    JOIN pods_planning.solve_run s ON s.revision_id=r.id AND s.owner_id=r.owner_id
    WHERE r.scenario_id=$1 AND r.owner_id=$2 ORDER BY r.revision_number`,[plan,ids.owner_a])).rows;
  if(count.length!==2 || count[0].result_status!=='timeout' || count[1].result_status!=='infeasible')throw Error('Run history mismatch');
  async function rejected(name,sql,params,expected){
    await db.query('SAVEPOINT check_reject'); let code=null;
    try{await db.query(sql,params);}catch(e){code=e.code;}
    await db.query('ROLLBACK TO SAVEPOINT check_reject');
    if(code!==expected)throw Error(`${name} expected ${expected}, got ${code}`);
  }
  await rejected('cross-owner revision',`INSERT INTO pods_planning.scenario_revision
    (scenario_id,owner_id,revision_number,curriculum_version_id,contract_version,scenario_data)
    VALUES($1,$2,3,$3,'draft-test','{}')`,[plan,ids.owner_b,version],'23503');
  await rejected('cross-owner run',`INSERT INTO pods_planning.solve_run
    (revision_id,owner_id,solver_name,solver_version,result_status,result_data)
    VALUES($1,$2,'synthetic','test','unknown','{}')`,[r1,ids.owner_b],'23503');
  await rejected('change revision',"UPDATE pods_planning.scenario_revision SET scenario_data='{}' WHERE id=$1",[r1],'55000');
  await rejected('duplicate revision number',`INSERT INTO pods_planning.scenario_revision
    (scenario_id,owner_id,revision_number,curriculum_version_id,contract_version,scenario_data)
    VALUES($1,$2,1,$3,'draft-test','{}')`,[plan,ids.owner_a,version],'23505');
  await db.query('ROLLBACK');
  console.log(JSON.stringify({two_revisions_and_runs:true,timeout_distinct_from_infeasible:true,cross_owner_links_rejected:true,snapshots_immutable:true,duplicate_revision_rejected:true,synthetic_data_rolled_back:true}));
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e;}finally{await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
