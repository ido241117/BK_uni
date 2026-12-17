// Apply local Pods planning schema; does not create accounts or student data.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..');
const {Client}=createRequire(path.resolve(root,'../Backend/package.json'))('pg');
async function main(){
 const db=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password:fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim(),ssl:false});
 await db.connect();
 try{
  const marker=await db.query("SELECT to_regclass('pods_source.ownership_marker') AS marker");
  if(!marker.rows[0].marker)throw Error('Pods ownership marker missing');
  await db.query('BEGIN');
  await db.query(fs.readFileSync(path.join(root,'backend/sql/002_planning_drafts.sql'),'utf8'));
  await db.query('COMMIT');
  console.log('Pods planning tables created or already present; no student records written.');
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e;}finally{await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
