// Nạp danh mục myBK vào database local riêng; không kết nối database dùng chung.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const backend=path.resolve(__dirname,'../../Backend'),req=createRequire(path.join(backend,'package.json'));
const password=fs.readFileSync(path.resolve(__dirname,'../.runtime/password'),'utf8').trim();
if(!password)throw Error('Thiếu mật khẩu PostgreSQL local của Pods');
const {Client}=req('pg'),dbName='pods_local',config={host:'127.0.0.1',port:25432,user:'pods',password,ssl:false,connectionTimeoutMillis:5000};
async function main(){
 const source=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../data/mybk-daihoc-chinhquy.json'),'utf8'));
 if(source.filter?.trainingLevel!=='DH'||source.filter?.trainingType!=='CQ'||!Array.isArray(source.items))throw Error('Dữ liệu đầu vào không đúng bộ lọc');
 const admin=new Client({...config,database:'postgres'});await admin.connect();let created=false;
 try{const found=await admin.query('SELECT 1 FROM pg_database WHERE datname=$1',[dbName]);if(!found.rowCount){await admin.query('CREATE DATABASE "pods_local"');created=true;}}finally{await admin.end()}
 const db=new Client({...config,database:dbName});await db.connect();
 try{
  if(!created){const marker=await db.query("SELECT to_regclass('pods_source.ownership_marker') AS marker");if(!marker.rows[0].marker)throw Error('Database trùng tên không phải database do Pods tạo; dừng để tránh ghi nhầm');}
  await db.query('BEGIN');
  await db.query('CREATE SCHEMA IF NOT EXISTS pods_source');
  await db.query('CREATE TABLE IF NOT EXISTS pods_source.ownership_marker (id boolean PRIMARY KEY DEFAULT true CHECK (id), created_at timestamptz NOT NULL DEFAULT now())');
  await db.query('INSERT INTO pods_source.ownership_marker(id) VALUES (true) ON CONFLICT DO NOTHING');
  await db.query(`CREATE TABLE IF NOT EXISTS pods_source.curriculum_catalog (
   source_id bigint PRIMARY KEY, source_code text, apply_for_year integer, program_code text,
   degree_level_code text, training_type_code text, parent_source_id bigint,
   source_updated_at text, captured_at timestamptz NOT NULL, payload jsonb NOT NULL)`);
  const query=`INSERT INTO pods_source.curriculum_catalog(source_id,source_code,apply_for_year,program_code,degree_level_code,training_type_code,parent_source_id,source_updated_at,captured_at,payload)
   SELECT (x->>'id')::bigint,x->>'code',NULLIF(x->>'applyForYear','')::int,x#>>'{program,code}',x#>>'{trainingLevel,code}',x#>>'{trainingType,code}',NULLIF(x#>>'{parent,id}','')::bigint,x->>'lastSyncedAt',$2::timestamptz,x
   FROM jsonb_array_elements($1::jsonb) x
   ON CONFLICT(source_id) DO UPDATE SET source_code=EXCLUDED.source_code,apply_for_year=EXCLUDED.apply_for_year,program_code=EXCLUDED.program_code,degree_level_code=EXCLUDED.degree_level_code,training_type_code=EXCLUDED.training_type_code,parent_source_id=EXCLUDED.parent_source_id,source_updated_at=EXCLUDED.source_updated_at,captured_at=EXCLUDED.captured_at,payload=EXCLUDED.payload`;
  await db.query(query,[JSON.stringify(source.items),source.fetched_at]);
  const count=(await db.query('SELECT count(*)::int AS n FROM pods_source.curriculum_catalog')).rows[0].n;
  await db.query('COMMIT');console.log(`Đã nạp ${source.items.length} bản ghi từ myBK; database local ${dbName} có ${count} bản ghi danh mục.`);
 }catch(e){await db.query('ROLLBACK').catch(()=>{});throw e}finally{await db.end()}
}
main().catch(e=>{console.error('Không hoàn tất nạp dữ liệu local:',e.code||e.name,e.message);process.exitCode=1});
