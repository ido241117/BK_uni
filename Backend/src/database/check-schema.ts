import { PlanningPolicy } from '../planner/graduation-policy';
import dataSource from './data-source';

async function checkSchema(): Promise<void> {
  const db = await dataSource.initialize();
  try {
    const [target] = await db.query('SELECT current_database() AS db, current_schema() AS schema');
    if (target.db !== 'bk_uni_3' || target.schema !== 'bk_uni') {
      throw new Error('Unexpected database or search_path');
    }
    const rows: { key: string }[] = await db.query(`
      SELECT table_name || '.' || column_name AS key
      FROM information_schema.columns
      WHERE table_schema = 'bk_uni' AND table_name <> 'migrations'
    `);
    const actual = new Set(rows.map(row => row.key));
    const expected = new Set(db.entityMetadatas.flatMap(entity =>
      entity.columns.map(column => entity.tableName + '.' + column.databaseName),
    ));
    const missing = [...expected].filter(key => !actual.has(key));
    const extra = [...actual].filter(key => !expected.has(key));
    if (missing.length || extra.length) {
      throw new Error(JSON.stringify({ missing, extra }));
    }
    for (const entity of db.entityMetadatas) {
      await db.getRepository(entity.target).createQueryBuilder('t').where('FALSE').getMany();
    }
    const courses: { code: string }[] = await db.query(`
      SELECT DISTINCT c.code
      FROM bk_uni.knowledge_blocks b
      JOIN bk_uni.knowledge_block_courses m ON m.block_id = b.id
      JOIN bk_uni.courses c ON c.id = m.course_id
      WHERE b.kind = 'graduation'
    `);
    const policy = await PlanningPolicy.load(db.manager);
    for (const course of courses) policy.graduationKind(course.code);
    if (await db.showMigrations()) throw new Error('Run npm run migration:run');
    console.log(`bk_uni_3.bk_uni OK: ${db.entityMetadatas.length} entities, ${actual.size} columns, ${courses.length} graduation courses`);
  } finally {
    await db.destroy();
  }
}

checkSchema().catch((error: Error) => {
  console.error(error.message);
  process.exitCode = 1;
});
