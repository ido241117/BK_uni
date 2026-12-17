// Chỉ thu thập metadata và số dòng; không in thông tin kết nối hoặc nội dung cá nhân.
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const backend = path.resolve(__dirname, '../../Backend');
const requireBackend = createRequire(path.join(backend, 'package.json'));
const { Client } = requireBackend('pg');
const env = requireBackend('dotenv').parse(fs.readFileSync(path.join(backend, '.env')));
const schema = env.DB_SCHEMA || 'public';
if (!/^[a-z_][a-z0-9_]{0,62}$/.test(schema)) throw new Error('Tên schema không hợp lệ');
const quote = (s) => '"' + s.replace(/"/g, '""') + '"';
const client = new Client({host: env.DB_HOST, port: Number(env.DB_PORT || 5432), user: env.DB_USERNAME, password: env.DB_PASSWORD, database: env.DB_NAME, ssl: env.DB_SSL_MODE === 'require' ? {rejectUnauthorized:false} : false, connectionTimeoutMillis:10000});
async function main() {
  await client.connect();
  await client.query('BEGIN READ ONLY');
  await client.query("SET LOCAL statement_timeout = '20s'");
  const tables = (await client.query(`SELECT table_name FROM information_schema.tables WHERE table_schema=$1 AND table_type='BASE TABLE' ORDER BY table_name`, [schema])).rows;
  const columns = (await client.query(`SELECT table_name,column_name,data_type,is_nullable FROM information_schema.columns WHERE table_schema=$1 ORDER BY table_name,ordinal_position`, [schema])).rows;
  const foreign = (await client.query(`SELECT src.relname AS table_name,sa.attname AS column_name,tn.nspname AS target_schema,dst.relname AS target_table,da.attname AS target_column FROM pg_constraint c JOIN pg_class src ON src.oid=c.conrelid JOIN pg_namespace sn ON sn.oid=src.relnamespace JOIN pg_class dst ON dst.oid=c.confrelid JOIN pg_namespace tn ON tn.oid=dst.relnamespace JOIN LATERAL unnest(c.conkey,c.confkey) AS keys(srcnum,dstnum) ON true JOIN pg_attribute sa ON sa.attrelid=src.oid AND sa.attnum=keys.srcnum JOIN pg_attribute da ON da.attrelid=dst.oid AND da.attnum=keys.dstnum WHERE c.contype='f' AND sn.nspname=$1 ORDER BY src.relname,sa.attname`,[schema])).rows;
  const lines = [`# Kiểm kê database BK_uni cho Pods`, '', `Schema: \`${schema}\` · Bảng: ${tables.length} · Chỉ đọc metadata và đếm dòng.`, '', '> Số liệu là ảnh chụp tại thời điểm chạy, không chứa nội dung bản ghi.', ''];
  for (const {table_name: table} of tables) {
    const row = await client.query(`SELECT count(*)::text AS n FROM ${quote(schema)}.${quote(table)}`);
    lines.push(`## ${table}`, '', `Số dòng: ${row.rows[0].n}`, '', '| Cột | Kiểu | Có thể trống |', '| --- | --- | --- |');
    for (const c of columns.filter(c=>c.table_name===table)) lines.push(`| ${c.column_name} | ${c.data_type} | ${c.is_nullable === 'YES' ? 'Có' : 'Không'} |`);
    const fk = foreign.filter(f=>f.table_name===table);
    if (fk.length) {lines.push('', 'Liên kết:'); for(const f of fk) lines.push(`- \`${f.column_name}\` → \`${f.target_schema}.${f.target_table}.${f.target_column}\``);}
    lines.push('');
  }
  const curriculumStats = (await client.query(`SELECT count(*)::int AS total, count(source_code)::int AS with_source_code, count(total_credits)::int AS with_total_credits, count(*) FILTER (WHERE specialization_required)::int AS specialization_required FROM ${quote(schema)}.curricula`)).rows[0];
  const relationStats = (await client.query(`SELECT type::text AS type, count(*)::int AS n FROM ${quote(schema)}.course_relations GROUP BY type ORDER BY type::text`)).rows;
  const cohortStats = (await client.query(`SELECT cohort, count(*)::int AS n FROM ${quote(schema)}.curricula GROUP BY cohort ORDER BY cohort`)).rows;
  const coverage = (await client.query(`SELECT count(*)::int AS total, count(*) FILTER (WHERE recommended_year IS NOT NULL AND recommended_term IS NOT NULL)::int AS recommended FROM ${quote(schema)}.curriculum_courses`)).rows[0];
  lines.push('## Thống kê dữ liệu phục vụ lộ trình', '', `- Chương trình có mã nguồn: ${curriculumStats.with_source_code}/${curriculumStats.total}.`, `- Chương trình có tổng tín chỉ: ${curriculumStats.with_total_credits}/${curriculumStats.total}.`, `- Chương trình đánh dấu cần chuyên ngành: ${curriculumStats.specialization_required}.`, `- Liên kết môn–chương trình có đủ năm và kỳ khuyến nghị: ${coverage.recommended}/${coverage.total}.`, '', 'Quan hệ môn theo loại:', ...relationStats.map(r=>`- ${r.type}: ${r.n}`), '', 'Chương trình theo khóa:', ...cohortStats.map(r=>`- ${r.cohort}: ${r.n}`), '');
  await client.query('ROLLBACK');
  const target = path.resolve(__dirname, '../docs/kiem-ke-database-bkuni.md');
  fs.writeFileSync(target, lines.join('\n'), 'utf8');
  console.log(`Đã kiểm kê ${tables.length} bảng trong schema ${schema}. Báo cáo: ${target}`);
}
main().catch(e=>{console.error('Không hoàn tất kiểm kê:', e.code || e.name, String(e.message).replace(/postgres(?:ql)?:\/\/\S+/gi,'[connection]'));process.exitCode=1}).finally(()=>client.end());
