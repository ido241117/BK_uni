// Local schema foundation only; never imports credentials or student records.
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
  await db.query(fs.readFileSync(path.join(root,'backend/sql/003_student_snapshots.sql'),'utf8'));
  await db.query(fs.readFileSync(path.join(root,'backend/sql/004_student_row_source_fields.sql'),'utf8'));
  await db.query('COMMIT');
  console.log('Student snapshot schema created or already present; no personal data imported.');
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e;}finally{await db.end();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
