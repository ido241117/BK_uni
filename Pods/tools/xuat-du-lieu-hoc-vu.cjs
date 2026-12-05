// Xuất các bảng học vụ BK_uni sang JSON cục bộ. Không đọc bảng tài khoản hay sinh viên.
const fs=require('fs');const path=require('path');const {createRequire}=require('module');
const backend=path.resolve(__dirname,'../../Backend');const req=createRequire(path.join(backend,'package.json'));
const env=req('dotenv').parse(fs.readFileSync(path.join(backend,'.env')));const schema=env.DB_SCHEMA||'public';
if(!/^[a-z_][a-z0-9_]{0,62}$/.test(schema))throw Error('Schema không hợp lệ');
const {Client}=req('pg');const client=new Client({host:env.DB_HOST,port:Number(env.DB_PORT||5432),user:env.DB_USERNAME,password:env.DB_PASSWORD,database:env.DB_NAME,ssl:env.DB_SSL_MODE==='require'?{rejectUnauthorized:false}:false,connectionTimeoutMillis:10000});
const names=['curricula','courses','curriculum_courses','course_groups','course_group_members','curriculum_specializations','course_categories','course_category_members','course_relations','curriculum_regulations','course_opened_semesters','course_outlines','course_outline_prerequisites'];
const quote=s=>'"'+s.replace(/"/g,'""')+'"';
async function main(){
 await client.connect();await client.query('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');await client.query("SET LOCAL statement_timeout='60s'");
 const dest=path.resolve(__dirname,'../data/bkuni-hoc-vu');fs.mkdirSync(dest,{recursive:true});
 const manifest={source:'BK_uni shared PostgreSQL snapshot; not direct myBK API',source_schema:schema,captured_at:new Date().toISOString(),contains_student_records:false,tables:{}};
 for(const name of names){
  const cols=(await client.query('SELECT column_name FROM information_schema.columns WHERE table_schema=$1 AND table_name=$2 ORDER BY ordinal_position',[schema,name])).rows.map(r=>r.column_name).filter(c=>!['updated_by','created_by'].includes(c));
  if(!cols.length)throw Error(`Không tìm thấy bảng ${name}`);
  const rows=(await client.query(`SELECT ${cols.map(quote).join(', ')} FROM ${quote(schema)}.${quote(name)}`)).rows;
  fs.writeFileSync(path.join(dest,`${name}.json`),JSON.stringify(rows,null,2)+'\n','utf8');manifest.tables[name]={rows:rows.length,columns:cols};console.log(`${name}: ${rows.length} dòng`);
 }
 await client.query('ROLLBACK');fs.writeFileSync(path.join(dest,'manifest.json'),JSON.stringify(manifest,null,2)+'\n','utf8');console.log(`Đã lưu ảnh chụp vào ${dest}`);
}
main().catch(e=>{console.error('Không hoàn tất:',e.code||e.name);process.exitCode=1}).finally(()=>client.end());
