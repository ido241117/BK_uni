// Kiểm tra quan hệ học vụ BK_uni; chỉ đọc dữ liệu chương trình, không đọc hồ sơ sinh viên.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..'),backend=path.resolve(root,'../Backend'),req=createRequire(path.join(backend,'package.json'));
const env=req('dotenv').parse(fs.readFileSync(path.join(backend,'.env'))),schema=env.DB_SCHEMA||'public';
if(!/^[a-z_][a-z0-9_]{0,62}$/.test(schema))throw Error('Schema không hợp lệ');
const {Client}=req('pg');const c=new Client({host:env.DB_HOST,port:Number(env.DB_PORT||5432),user:env.DB_USERNAME,password:env.DB_PASSWORD,database:env.DB_NAME,ssl:env.DB_SSL_MODE==='require'?{rejectUnauthorized:false}:false,connectionTimeoutMillis:10000});
const s='"'+schema+'"';
async function main(){await c.connect();try{await c.query('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');await c.query("SET LOCAL statement_timeout='30s'");
const programs=(await c.query(`SELECT c.id,c.code,c.source_id,c.source_code,c.source_version,c.cohort,c.name,c.total_credits, (SELECT count(*)::int FROM ${s}.curriculum_courses a WHERE a.curriculum_id=c.id) AS courses,(SELECT count(*)::int FROM ${s}.course_relations r WHERE r.curriculum_id=c.id) AS relations FROM ${s}.curricula c ORDER BY c.code`)).rows;
const edges=(await c.query(`SELECT c.source_id,c.source_code,c.source_version,c.code AS curriculum_code,c.cohort,a.code AS course_code,b.code AS related_code,r.type::text AS type FROM ${s}.course_relations r JOIN ${s}.curricula c ON c.id=r.curriculum_id JOIN ${s}.courses a ON a.id=r.course_id JOIN ${s}.courses b ON b.id=r.related_course_id ORDER BY c.source_code,a.code,b.code,r.type::text`)).rows;
const byType={};for(const x of edges)byType[x.type]=(byType[x.type]||0)+1;
const target=programs.filter(p=>p.source_code==='DH_CQ_MT_KHM_2023');
const examples=edges.filter(x=>x.source_code==='DH_CQ_MT_KHM_2023'&&(['CO4029','CO4337','CO2001','LA1005'].includes(x.course_code)));
await c.query('ROLLBACK');const dest=path.join(root,'data/bkuni-quan-he-tham-khao');fs.mkdirSync(dest,{recursive:true});const snapshot={source:'BK_uni PostgreSQL / course_relations; source provenance of individual edges not confirmed',captured_at:new Date().toISOString(),programs:programs.map(({id,...r})=>r),relations:edges};fs.writeFileSync(path.join(dest,'snapshot.json'),JSON.stringify(snapshot,null,2)+'\n','utf8');
console.log('Số CTĐT:',programs.length,'có quan hệ:',programs.filter(x=>x.relations>0).length,'tổng quan hệ:',edges.length,'loại:',JSON.stringify(byType));console.log('KHMT 2023:',JSON.stringify(target.map(({id,...v})=>v)));console.log('Ví dụ đối chiếu PDF:',JSON.stringify(examples));console.log('Đã lưu snapshot tham khảo, không chứa tài khoản sinh viên.');
}catch(e){await c.query('ROLLBACK').catch(()=>{});throw e}finally{await c.end()}}
main().catch(e=>{console.error('Không đọc được BK_uni:',e.code||e.name);process.exitCode=1});
