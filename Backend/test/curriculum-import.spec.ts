import { INestApplication, Module } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { TypeOrmModule } from '@nestjs/typeorm';
import { randomUUID } from 'crypto';
import { DataType, newDb } from 'pg-mem';
import request from 'supertest';
import { DataSource } from 'typeorm';
import { setupApp } from '../src/app.setup';
import { JwtAuthGuard } from '../src/auth/guards/jwt-auth.guard';
import { RolesGuard } from '../src/auth/guards/roles.guard';
import { CurriculumImportController } from '../src/curriculum/curriculum-import.controller';
import { CurriculumImportService } from '../src/curriculum/curriculum-import.service';
import { entities } from '../src/database/entities';
import { skipDuplicateTypes } from './pg-mem-types';

const origin = 'http://localhost:5173';

@Module({
  imports: [
    TypeOrmModule.forRootAsync({
      useFactory: () => ({ type: 'postgres', autoLoadEntities: true }),
      dataSourceFactory: async () => {
        const db = newDb();
        skipDuplicateTypes(db);
        db.public.registerFunction({ name: 'current_database', returns: DataType.text, implementation: () => 'test' });
        db.public.registerFunction({ name: 'version', returns: DataType.text, implementation: () => 'PostgreSQL 17' });
        db.public.registerFunction({ name: 'gen_random_uuid', returns: DataType.uuid, implementation: randomUUID, impure: true });
        // pg-mem has no advisory locks or isolation levels; the import only needs them for concurrency.
        db.public.registerFunction({ name: 'pg_advisory_xact_lock', args: [DataType.integer], returns: DataType.text, implementation: () => '' });
        db.public.interceptQueries(sql => (/^\s*SET TRANSACTION ISOLATION LEVEL/i.test(sql) ? [] : null));
        return db.adapters.createTypeormDataSource({
          type: 'postgres', entities, synchronize: true, uuidExtension: 'pgcrypto', installExtensions: false,
        }).initialize();
      },
    }),
  ],
  controllers: [CurriculumImportController],
  providers: [CurriculumImportService],
})
class CurriculumImportTestModule {}

function curriculumFile() {
  return {
    format: 'bkuni.curriculum',
    format_version: 1,
    curriculum: {
      code: 'SYN-2026', name: 'Synthetic programme', cohort: 2026, duration_years: 4,
      min_semester_credits: 11, max_semester_credits: 24,
    },
    courses: [
      { code: 'SY1001', name: 'Synthetic A', credits: 3, recommended_year: 1, recommended_term: 1 },
      { code: 'SY1002', name: 'Synthetic B', credits: 3, recommended_year: 1, recommended_term: 2 },
      { code: 'SY2001', name: 'Synthetic C', credits: 4, recommended_year: 2, recommended_term: 1 },
    ],
    knowledge_blocks: [{ name: 'Core', code: 'CORE', course_codes: ['SY1001', 'SY1002', 'SY2001'] }],
    specializations: [],
    elective_groups: [],
    relations: [{ course_code: 'SY2001', related_course_code: 'SY1001', type: 'prerequisite' }],
  };
}

describe('Curriculum import (bkuni.curriculum)', () => {
  let app: INestApplication;
  let db: DataSource;
  const server = () => app.getHttpServer();
  const post = (path: string, body: unknown) =>
    request(server()).post('/api/curricula/import/' + path).set('Origin', origin).send(body as object);

  /** Everything an import can touch, as plain rows, so a failed import can be compared with the state before it. */
  const snapshot = async () => ({
    curricula: await db.query('SELECT code, name, cohort, max_semester_credits FROM curricula ORDER BY code'),
    courses: await db.query('SELECT code, name, credits FROM courses ORDER BY code'),
    assignments: await db.query(
      'SELECT c.code, cc.recommended_year, cc.recommended_term FROM curriculum_courses cc JOIN courses c ON c.id = cc.course_id ORDER BY c.code',
    ),
    blocks: await db.query('SELECT name, code FROM knowledge_blocks ORDER BY name'),
    relations: await db.query('SELECT type FROM course_relations ORDER BY type'),
  });

  beforeAll(async () => {
    const module = await Test.createTestingModule({ imports: [CurriculumImportTestModule] })
      .overrideGuard(JwtAuthGuard).useValue({ canActivate: () => true })
      .overrideGuard(RolesGuard).useValue({ canActivate: () => true })
      .compile();
    app = module.createNestApplication();
    setupApp(app, [origin]);
    await app.init();
    db = module.get(DataSource);
    const preview = await post('preview', curriculumFile()).expect(200);
    await post('commit', { document: curriculumFile(), revision: preview.body.data.revision }).expect(200);
  });

  afterAll(async () => {
    await app.close();
  });

  it('imports a valid file after preview', async () => {
    const state = await snapshot();
    expect(state.curricula).toEqual([expect.objectContaining({ code: 'SYN-2026', name: 'Synthetic programme' })]);
    expect(state.assignments.map((row: { code: string }) => row.code)).toEqual(['SY1001', 'SY1002', 'SY2001']);
    expect(state.relations).toHaveLength(1);
  });

  it('rejects the whole file when one entry is invalid and leaves the existing curriculum unchanged', async () => {
    const before = await snapshot();
    const file = curriculumFile();
    file.curriculum.name = 'Renamed programme';
    file.courses.push({ code: 'SY3001', name: 'New course', credits: 3, recommended_year: 3, recommended_term: 1 });
    file.knowledge_blocks[0].course_codes.push('SY3001', 'UNKNOWN9');
    const preview = await post('preview', file).expect(400);
    expect(JSON.stringify(preview.body)).toContain('UNKNOWN9');
    await post('commit', { document: file, revision: 'a'.repeat(64) }).expect(400);
    expect(await snapshot()).toEqual(before);
  });

  it('rejects the whole file when one course disagrees with the shared catalogue', async () => {
    const before = await snapshot();
    const file = curriculumFile();
    file.curriculum.name = 'Renamed programme';
    file.courses.push({ code: 'SY3001', name: 'New course', credits: 3, recommended_year: 3, recommended_term: 1 });
    file.knowledge_blocks[0].course_codes.push('SY3001');
    file.courses[2].credits = 5; // SY2001 has 4 credits in the shared catalogue
    const preview = await post('preview', file).expect(400);
    expect(JSON.stringify(preview.body)).toContain('SY2001');
    await post('commit', { document: file, revision: 'b'.repeat(64) }).expect(400);
    expect(await snapshot()).toEqual(before);
  });

  it('refuses a commit whose revision does not match the preview', async () => {
    const before = await snapshot();
    const file = curriculumFile();
    file.curriculum.name = 'Renamed programme';
    await post('commit', { document: file, revision: 'c'.repeat(64) }).expect(409);
    expect(await snapshot()).toEqual(before);
  });
});
