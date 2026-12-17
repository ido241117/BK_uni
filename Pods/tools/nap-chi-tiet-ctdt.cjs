// Nạp snapshot CTĐT tải trực tiếp từ myBK vào vùng dữ liệu nguồn PostgreSQL local Pods.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..'),req=createRequire(path.resolve(root,'../Backend/package.json'));
const {Client}=req('pg');
const password=fs.readFileSync(path.join(root,'.runtime/password'),'utf8').trim();
const c=new Client({host:'127.0.0.1',port:25432,database:'pods_local',user:'pods',password,ssl:false,connectionTimeoutMillis:5000});
async function main(){
 const dir=path.join(root,'data/mybk-chi-tiet');const files=fs.readdirSync(dir).filter(x=>/^\d+\.json$/.test(x));
 const items=[];for(const file of files){const x=JSON.parse(fs.readFileSync(path.join(dir,file),'utf8'));if(Number(file.slice(0,-5))!==x.data?.id)throw Error('ID file và ID nguồn không khớp');items.push({id:x.data.id,fetched_at:x.fetched_at,data:x.data});}
 await c.connect();try{
  const marker=await c.query("SELECT to_regclass('pods_source.ownership_marker') AS marker");if(!marker.rows[0].marker)throw Error('Không tìm thấy marker của Pods');
  await c.query('BEGIN');
  await c.query(`CREATE TABLE IF NOT EXISTS pods_source.curriculum_detail (source_id bigint PRIMARY KEY REFERENCES pods_source.curriculum_catalog(source_id), captured_at timestamptz NOT NULL, payload jsonb NOT NULL)`);
  for(let i=0;i<items.length;i+=50){const batch=items.slice(i,i+50);await c.query(`INSERT INTO pods_source.curriculum_detail(source_id,captured_at,payload) SELECT (x->>'id')::bigint,(x->>'fetched_at')::timestamptz,x->'data' FROM jsonb_array_elements($1::jsonb) x ON CONFLICT(source_id) DO UPDATE SET captured_at=EXCLUDED.captured_at,payload=EXCLUDED.payload`,[JSON.stringify(batch)]);}
  await c.query(`CREATE TABLE IF NOT EXISTS pods_source.subject_group (curriculum_id bigint NOT NULL REFERENCES pods_source.curriculum_detail(source_id), source_id bigint NOT NULL, name_vi text, required_type text, min_credits numeric, min_subjects integer, payload jsonb NOT NULL, PRIMARY KEY(curriculum_id,source_id))`);
  await c.query(`CREATE TABLE IF NOT EXISTS pods_source.group_subject (curriculum_id bigint NOT NULL, group_id bigint NOT NULL, source_id bigint NOT NULL, subject_id bigint, subject_code text, payload jsonb NOT NULL, PRIMARY KEY(curriculum_id,group_id,source_id), FOREIGN KEY(curriculum_id,group_id) REFERENCES pods_source.subject_group(curriculum_id,source_id))`);
  await c.query(`CREATE TABLE IF NOT EXISTS pods_source.teaching_plan (curriculum_id bigint NOT NULL REFERENCES pods_source.curriculum_detail(source_id), source_id bigint NOT NULL, semester_code text, subject_id bigint, subject_code text, payload jsonb NOT NULL, PRIMARY KEY(curriculum_id,source_id))`);
  // Thay thế dữ liệu dẫn xuất trong cùng giao dịch, chỉ cho các CTĐT vừa nhập.
  const ids=items.map(x=>x.id);
  if(ids.length){
   await c.query('DELETE FROM pods_source.group_subject WHERE curriculum_id = ANY($1::bigint[])',[ids]);
   await c.query('DELETE FROM pods_source.subject_group WHERE curriculum_id = ANY($1::bigint[])',[ids]);
   await c.query('DELETE FROM pods_source.teaching_plan WHERE curriculum_id = ANY($1::bigint[])',[ids]);
   await c.query(`INSERT INTO pods_source.subject_group(curriculum_id,source_id,name_vi,required_type,min_credits,min_subjects,payload)
     SELECT d.source_id,(g->>'id')::bigint,g->>'nameVi',g->>'requiredType',NULLIF(g->>'numOfCreditsMin','')::numeric,NULLIF(g->>'numOfSubjectsMin','')::integer,g
     FROM pods_source.curriculum_detail d CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(d.payload->'subjectGroups')='array' THEN d.payload->'subjectGroups' ELSE '[]'::jsonb END) g WHERE d.source_id=ANY($1::bigint[])`,[ids]);
   await c.query(`INSERT INTO pods_source.group_subject(curriculum_id,group_id,source_id,subject_id,subject_code,payload)
     SELECT g.curriculum_id,g.source_id,(v->>'id')::bigint,NULLIF(v#>>'{subject,id}','')::bigint,v#>>'{subject,code}',v
     FROM pods_source.subject_group g CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(g.payload->'details')='array' THEN g.payload->'details' ELSE '[]'::jsonb END) v WHERE g.curriculum_id=ANY($1::bigint[])`,[ids]);
   await c.query(`INSERT INTO pods_source.teaching_plan(curriculum_id,source_id,semester_code,subject_id,subject_code,payload)
     SELECT d.source_id,(p->>'id')::bigint,p->>'yearSemesterCode',NULLIF(p#>>'{subject,id}','')::bigint,p#>>'{subject,code}',p
     FROM pods_source.curriculum_detail d CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(d.payload->'teachingPlans')='array' THEN d.payload->'teachingPlans' ELSE '[]'::jsonb END) p WHERE d.source_id=ANY($1::bigint[])`,[ids]);
  }
  const result=await c.query('SELECT count(*)::int AS n FROM pods_source.curriculum_detail');await c.query('COMMIT');console.log(`Đã nạp ${items.length} file; database local có ${result.rows[0].n} bản chi tiết.`);
 }catch(e){await c.query('ROLLBACK').catch(()=>{});throw e}finally{await c.end()}
}
main().catch(e=>{console.error('Không hoàn tất nạp chi tiết:',e.code||e.name);process.exitCode=1});
