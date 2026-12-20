import { DataSource } from 'typeorm';
import { policy, thresholds } from './planning-policy';
import { GraduationRule, CoursePlanningRule } from '../src/planner/graduation-policy';
import { roadmapEntities } from '../src/planner/roadmap.entities';
import { ExecutionContext, INestApplication, Module } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { TypeOrmModule, getRepositoryToken } from '@nestjs/typeorm';
import { randomUUID } from 'crypto';
import { DataType, newDb } from 'pg-mem';
import request from 'supertest';
import { ObjectLiteral, Repository } from 'typeorm';
import { setupApp } from '../src/app.setup';
import { JwtAuthGuard } from '../src/auth/guards/jwt-auth.guard';
import { Course } from '../src/course/entities/course.entity';
import { CourseOpenedSemester } from '../src/course/entities/course-opened-semester.entity';
import { CourseCategory } from '../src/curriculum/entities/course-category.entity';
import { CourseCategoryMember } from '../src/curriculum/entities/course-category-member.entity';
import { CourseGroupMember } from '../src/curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../src/curriculum/entities/course-group.entity';
import { CourseRelation } from '../src/curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../src/curriculum/entities/curriculum-course.entity';
import { CurriculumSpecialization } from '../src/curriculum/entities/curriculum-specialization.entity';
import { Curriculum } from '../src/curriculum/entities/curriculum.entity';
import { CourseGroupKind } from '../src/curriculum/enum/course-group-kind';
import { CourseRelationType } from '../src/curriculum/enum/course-relation-type';
import { buildPlannerInput, englishFlag, semestersFor } from '../src/planner/planner-input';
import { PlannerController } from '../src/planner/planner.controller';
import { SolverClient } from '../src/planner/solver.client';
import { PlannerService } from '../src/planner/planner.service';
import { CourseResultStatus, StudentCourseResult } from '../src/student/entities/student-course-result.entity';
import { StudentProfile } from '../src/student/entities/student-profile.entity';
import { StudentPlannerSettings } from '../src/student/entities/student-planner-settings.entity';
import { StudentCourseStatus } from '../src/student/enum/student-course-status';
import { User } from '../src/user/entities/user.entity';
import { ROLE } from '../src/user/enum/role';

const origin = 'http://localhost:5173';
const studentId = randomUUID();
const entities = [
  GraduationRule, CoursePlanningRule, User, Course, CourseOpenedSemester, Curriculum, CurriculumCourse, CourseGroup, CourseGroupMember, CourseRelation,
  CourseCategory, CourseCategoryMember, CurriculumSpecialization, StudentProfile, StudentCourseResult,
  StudentPlannerSettings, ...roadmapEntities,
];

@Module({
  imports: [
    TypeOrmModule.forRootAsync({
      useFactory: () => ({ type: 'postgres', autoLoadEntities: true }),
      dataSourceFactory: async () => {
        const db = newDb();
        db.public.registerFunction({ name: 'current_database', returns: DataType.text, implementation: () => 'test' });
        db.public.registerFunction({ name: 'version', returns: DataType.text, implementation: () => 'PostgreSQL 17' });
        db.public.registerFunction({ name: 'gen_random_uuid', returns: DataType.uuid, implementation: randomUUID, impure: true });
        return db.adapters.createTypeormDataSource({
          type: 'postgres', entities, synchronize: true, uuidExtension: 'pgcrypto', installExtensions: false,
        }).initialize();
      },
    }),
    TypeOrmModule.forFeature(entities),
  ],
  controllers: [PlannerController],
  providers: [PlannerService, SolverClient],
})
class PlannerTestModule {}

describe('Planner API (POST /api/plans/solve)', () => {
  let app: INestApplication;
  let runner: SolverClient;
  let curriculumId: string;
  const server = () => app.getHttpServer();

  beforeAll(async () => {
    const module = await Test.createTestingModule({ imports: [PlannerTestModule] })
      .overrideGuard(JwtAuthGuard).useValue({
        canActivate: (context: ExecutionContext) => {
          context.switchToHttp().getRequest().user = { id: studentId, email: 's@example.edu', role: ROLE.STUDENT,
            sessionId: randomUUID() };
          return true;
        },
      })
      .compile();
    app = module.createNestApplication();
    setupApp(app, [origin]);
    await app.init();
    await app.get(DataSource).getRepository(GraduationRule).insert(
      Object.entries(thresholds).map(([kind, ratio]) => ({ kind: kind as GraduationRule['kind'], ratio })),
    );
    runner = module.get(SolverClient);

    const repo = <T extends ObjectLiteral>(entity: new () => T) => module.get<Repository<T>>(getRepositoryToken(entity));
    await repo(User).save({ id: studentId, email: 's@example.edu', password: 'hash', role: ROLE.STUDENT });
    // Chương trình giả lập cho API.
    const specs: [string, number, number | null][] = [
      ['MA101', 3, 1], ['CS101', 3, 1], ['MA102', 3, 1], ['CS102', 3, 1], ['CS201', 4, 2], ['CS202', 3, 2],
      ['MA201', 3, 2], ['CS301', 3, 2], ['CS302', 3, 2], ['CS401', 2, 3],
      ['EL301', 3, null], ['EL302', 3, null], ['EL303', 3, null], ['EL304', 3, null],
    ];
    const course: Record<string, Course> = {};
    for (const [code, credits] of specs) {
      course[code] = await repo(Course).save({ code, name: `Mon ${code}`, credits });
    }
    const curriculum = await repo(Curriculum).save({
      code: 'TOY-2025', name: 'Chuong trinh do choi', major: 'X', faculty: 'X', cohort: 2025, duration_years: 3,
      min_semester_credits: 3, max_semester_credits: 12,
    });
    curriculumId = curriculum.id;
    for (const [code, , year] of specs) {
      await repo(CurriculumCourse).save({ curriculum_id: curriculum.id, course_id: course[code].id,
        recommended_year: year, recommended_term: year ? 1 : null });
    }
    const group = await repo(CourseGroup).save({ curriculum_id: curriculum.id, name: 'Tu chon',
      kind: CourseGroupKind.ELECTIVE, required_credits: 6 });
    for (const code of ['EL301', 'EL302', 'EL303', 'EL304']) {
      await repo(CourseGroupMember).save({ curriculum_id: curriculum.id, group_id: group.id, course_id: course[code].id });
    }
    const rels: [string, string, CourseRelationType][] = [
      ['CS102', 'CS101', CourseRelationType.PREREQUISITE], ['MA201', 'MA102', CourseRelationType.PREREQUISITE],
      ['CS201', 'CS102', CourseRelationType.PREREQUISITE], ['CS301', 'CS201', CourseRelationType.PREREQUISITE],
      ['CS301', 'CS202', CourseRelationType.COREQUISITE], ['CS302', 'CS201', CourseRelationType.PREREQUISITE],
      ['CS401', 'CS301', CourseRelationType.PREREQUISITE], ['CS401', 'CS302', CourseRelationType.PREREQUISITE],
      ['EL301', 'MA201', CourseRelationType.PREREQUISITE], ['EL302', 'CS302', CourseRelationType.PREREQUISITE],
      ['EL303', 'CS301', CourseRelationType.COREQUISITE], ['EL304', 'MA102', CourseRelationType.RECOMMENDED],
    ];
    for (const [c, r, type] of rels) {
      await repo(CourseRelation).save({ curriculum_id: curriculum.id, course_id: course[c].id,
        related_course_id: course[r].id, type });
    }
    await repo(StudentProfile).save({ user_id: studentId, curriculum_id: curriculumId });
    const statuses: [string, StudentCourseStatus][] = [
      ['MA101', StudentCourseStatus.COMPLETED], ['CS101', StudentCourseStatus.COMPLETED],
      ['CS102', StudentCourseStatus.COMPLETED], ['MA102', StudentCourseStatus.FAILED],
      ['CS201', StudentCourseStatus.IN_PROGRESS], ['CS202', StudentCourseStatus.IN_PROGRESS],
    ];
    for (const [code, status] of statuses) {
      const result = status === StudentCourseStatus.COMPLETED ? CourseResultStatus.PASSED
        : status === StudentCourseStatus.IN_PROGRESS ? CourseResultStatus.IN_PROGRESS : CourseResultStatus.FAILED;
      await repo(StudentCourseResult).save({ user_id: studentId, course_id: course[code].id, status: result });
    }
  });

  afterAll(async () => {
    await app.close();
  });

  it('refuses when the student has not chosen a curriculum', async () => {
    const profiles = app.get<Repository<StudentProfile>>(getRepositoryToken(StudentProfile));
    const unknownStudent = app.get<Repository<StudentCourseResult>>(getRepositoryToken(StudentCourseResult));
    const savedResults = await unknownStudent.findBy({ user_id: studentId });
    await profiles.delete({ user_id: studentId });
    const res = await request(server()).post('/api/plans/solve').set('Origin', origin).send({}).expect(400);
    await profiles.save({ user_id: studentId, curriculum_id: curriculumId });
    await unknownStudent.save(savedResults);
    expect(JSON.stringify(res.body)).toContain('chưa chọn chương trình');
  });

  it('builds solver input from the database without personal data', async () => {
    await app.get<Repository<StudentProfile>>(getRepositoryToken(StudentProfile)).save({
      user_id: studentId,
      curriculum_id: curriculumId,
    });
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL' });
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ max_credits: 9, in_progress_results: { CS201: 'fail' }, summer_opt_in: ['263'] }).expect(200);
    type SolverInput = {
      course_groups: { members: string[] }[];
      course_relations: unknown[];
      scenario: unknown;
      curriculum: { cohort: number };
    };
    const [input, solver] = spy.mock.calls[0] as unknown as [SolverInput, string];
    spy.mockRestore();
    expect(solver).toBe('cpsat');
    expect(input.course_groups[0].members).toEqual(
      ['CS101', 'CS102', 'CS201', 'CS202', 'CS301', 'CS302', 'CS401', 'MA101', 'MA102', 'MA201']);
    expect(input.course_relations).toContainEqual(
      { course_code: 'CS301', related_course_code: 'CS202', type: 'corequisite', source: 'curriculum' });
    expect(input.scenario).toMatchObject({ max_credits: 9, summer_opt_in: ['263'],
      in_progress_results: { CS201: 'fail', CS202: 'pass' } });
    expect(input.curriculum.cohort).toBe(2025);
    const text = JSON.stringify(input);
    expect(text).not.toContain('Ten That');
    expect(text).not.toContain('2399999');
  });

  it('adds offering history, myBK scores and graduation conditions for the ASP solver', async () => {
    const repo = <T extends ObjectLiteral>(entity: new () => T) => app.get<Repository<T>>(getRepositoryToken(entity));
    const ma201 = await repo(Course).findOneByOrFail({ code: 'MA201' });
    await repo(CourseOpenedSemester).save([{ course_id: ma201.id, semester_code: '252' },
      { course_id: ma201.id, semester_code: '242' }]);
    const ma101 = await repo(Course).findOneByOrFail({ code: 'MA101' });
    const ma102 = await repo(Course).findOneByOrFail({ code: 'MA102' });
    const eng = await repo(Course).save({ code: 'ENG_GC_600', name: 'Tieng Anh', credits: 0 });
    await repo(CurriculumCourse).save({ curriculum_id: curriculumId, course_id: eng.id });
    const block = await repo(CourseCategory).save({ curriculum_id: curriculumId, name: 'Điều kiện', code: 'DIEUKIEN_TOTNGHIEP' });
    await repo(CourseCategory).query("UPDATE knowledge_blocks SET kind = 'graduation_condition' WHERE id = $1", [block.id]);
    await repo(CourseCategoryMember).save({ curriculum_id: curriculumId, category_id: block.id, course_id: eng.id });
    await repo(StudentCourseResult).update({ user_id: studentId, course_id: ma101.id }, { score: '8.5', letter_grade: 'A' });
    await repo(StudentCourseResult).update({ user_id: studentId, course_id: ma102.id }, { score: '3.0', letter_grade: 'F' });
    await repo(StudentCourseResult).save({ user_id: studentId, course_id: eng.id, status: CourseResultStatus.PASSED });
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL' });
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ solver: 'clingo', skip_semesters: ['262'] }).expect(200);
    type AspInput = { offering_history: Record<string, string[]>; opened_semesters: Record<string, string[]>; scenario: { skip_semesters?: string[] };
      student: { scores: unknown[]; graduation_conditions: unknown[] } };
    const [input] = spy.mock.calls[0] as unknown as [AspInput, string];
    spy.mockRestore();
    expect(input.offering_history.MA201).toEqual(['2']);
    expect(input.opened_semesters.MA201).toEqual(['242', '252']);
    expect(input.student.scores).toEqual([
      { code: 'MA101', score: '8.5', letter: 'A' }, { code: 'MA102', score: '3', letter: 'F' }]);
    expect(input.student.graduation_conditions).toEqual([{ code: 'ENG_GC_600', passed: true }]);
    expect(input.scenario.skip_semesters).toEqual(['262']);
    const text = JSON.stringify(input);
    expect(text).not.toContain('Ten That');
    expect(text).not.toContain('2399999');
    expect(text).not.toContain('Giai tich');
    // Dọn để các test sau không bị ảnh hưởng.
    await repo(StudentCourseResult).delete({ user_id: studentId, course_id: eng.id });
    await repo(CurriculumCourse).delete({ curriculum_id: curriculumId, course_id: eng.id });
    await repo(CourseCategory).delete({ id: block.id });
    await repo(Course).delete({ id: eng.id });
    await repo(StudentCourseResult).update({ user_id: studentId }, { score: null, letter_grade: null });
  });

  it('treats ENG_GC_600 and SA4001 as graduation conditions from the block kind', () => {
    const c = (code: string, credits: number) => ({ id: code, code, name: code, credits });
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: [c('CO1005', 3), c('ENG_GC_600', 0), c('SA4001', 0)].map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], categories: [{ name: 'Điều kiện', kind: 'graduation_condition', member_course_ids: ['ENG_GC_600', 'SA4001'] }], specializations: [], policy, openedSemesters: [],
      profile: { admission_year: 2023, target_specialization_id: null }, studentCourses: [],
    }, {}, new Date('2026-11-20T00:00:00Z'));
    expect(input.conditions).toEqual(['ENG_GC_600', 'SA4001']);
    expect((input.course_groups[0] as { members: string[] }).members).toEqual(['CO1005']);
  });

  it('reads graduation courses from the "Tốt nghiệp" category of the myBK data', () => {
    const c = (code: string, name: string, credits: number) => ({ id: code, code, name, credits });
    const courses = [c('CO1005', 'Nhap mon', 3), c('CO3335', 'Thực tập ngoài trường', 2),
      c('CO4029', 'Đồ án tốt nghiệp', 4), c('CO4337', 'Đồ án chuyên ngành', 2), c('IM1027', 'Kinh te', 3)];
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: courses.map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], specializations: [], policy, openedSemesters: [],
      categories: [
        { name: 'Tốt nghiệp', kind: 'graduation', member_course_ids: ['CO3335', 'CO4029', 'CO4337'] },
        { name: 'Quản lý - nhóm D', member_course_ids: ['IM1027'] },
      ],
      profile: { admission_year: 2023, target_specialization_id: null }, studentCourses: [],
    }, {}, new Date('2026-11-20T00:00:00Z'));
    expect(input.graduation_courses).toEqual({ internship: ['CO3335'], thesis: ['CO4337'], specialized_project: ['CO4029'] });
  });

  it('applies planning rules: English 1-4 not scheduled, configured graduation project, offering terms, absolute pins', () => {
    const c = (code: string, name: string, credits: number) => ({ id: code, code, name, credits });
    const courses = [c('LA1003', 'Anh văn 1', 2), c('CO1005', 'Nhap mon', 3), c('EE4345', 'Đồ án 2 (Thiết kế vi mạch)', 2),
      c('EE4349', 'Đồ án tốt nghiệp (Thiết kế vi mạch)', 4)];
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: courses.map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], specializations: [],
      policy, openedSemesters: [{ course_id: 'CO1005', semester_code: '241' }, { course_id: 'CO1005', semester_code: '243' }],
      categories: [{ name: 'Tốt nghiệp bậc cử nhân', kind: 'graduation', member_course_ids: ['EE4345', 'EE4349'] }, { name: 'Điều kiện', kind: 'graduation_condition', member_course_ids: ['LA1003'] }],
      profile: { admission_year: 2023, target_specialization_id: null }, studentCourses: [],
    }, { target_semester_credits: 17, skip_semesters: ['272'], semester_targets: { '262': 15 }, frozen_semesters: ['271'] }, new Date('2026-11-20T00:00:00Z'));
    expect(input.rules.graduation_thresholds).toEqual(thresholds);
    expect(input.summer_excluded).toEqual(['EE4345', 'EE4349']);
    expect(input.conditions).toContain('LA1003');
    expect(input.graduation_courses).toEqual({ specialized_project: ['EE4345'], thesis: ['EE4349'] });
    expect(input.offering_history).toEqual({ CO1005: ['1', '3'] });
    expect(input.rules).toMatchObject({ pins_absolute: true, offering_soft: true, year_by_credits: [28, 56, 84] });
    expect(input.rules).toMatchObject({ credits_min: 14, credits_max: 21 });
    expect(input.student.target_specialization).toBeNull();
    expect(input.scenario.semester_targets).not.toHaveProperty('263');
    expect(input.scenario.semester_targets).not.toHaveProperty('272');
    expect(input.scenario).toMatchObject({ semester_targets: { '262': 15, '271': 17 }, frozen_semesters: ['271'] });
  });

  it('saves planner settings in their own table, without a myBK file', async () => {
    const settingsRepo = app.get<Repository<StudentPlannerSettings>>(getRepositoryToken(StudentPlannerSettings));
    expect((await request(server()).get('/api/plans/settings').set('Origin', origin).expect(200)).body.data)
      .toEqual({ settings: null });
    const settings = { locked: [{ course_code: 'CS301', semester_code: '262' }], skip_semesters: ['271'] };
    await request(server()).put('/api/plans/settings').set('Origin', origin).send({ settings }).expect(200);
    await request(server()).put('/api/plans/settings').set('Origin', origin).send({ settings }).expect(200);
    expect((await request(server()).get('/api/plans/settings').set('Origin', origin).expect(200)).body.data)
      .toEqual({ settings });
    expect(await settingsRepo.countBy({ user_id: studentId })).toBe(1);
    await request(server()).put('/api/plans/settings').set('Origin', origin).send({ settings: 'x' }).expect(400);
  });

  it('persists the current scenario and rejects stale saves through the authenticated API', async () => {
    const url = '/api/plans/settings';
    const settings = { scenario: { solver: 'greedy', wanted: ['MA102'], summers: ['263'], maxCredits: 20, targetCredits: 16 }, plans: [] };
    const save = (revision?: string) => request(server()).put(url).set('Origin', origin).send({settings, revision});
    const {revision} = (await save().expect(200)).body.data;
    expect(revision).toBeTruthy();
    const response = (await request(server()).get(url).set('Origin', origin).expect(200)).body.data;
    expect(response).toMatchObject({revision, settings});
    await save(revision).expect(200);
    await save(revision).expect(409);
  });

  it('reads the English standard from ENG_GC status', () => {
    const c = (code: string) => ({ id: code, code, name: code, credits: 0 });
    expect(englishFlag([])).toEqual({});
    expect(englishFlag([{ course: c('ENG_GC_600'), status: 'not-started' }])).toEqual({ english_grad_reading: false });
    expect(englishFlag([{ course: c('ENG_GC_600'), status: 'completed' }])).toEqual({ english_grad_reading: true });
  });

  it('sends the block a student picks for a course by group name', () => {
    const G = '11111111-1111-4111-8111-111111111111';
    const F = '22222222-2222-4222-8222-222222222222';
    const c = (code: string, credits: number) => ({ id: code, code, name: code, credits });
    const group = (id: string, name: string, pool_scope: string) => ({ id, name, kind: 'elective', required_count: null,
      required_credits: 6, pool_scope, pool_course_credits: 3, specialization_id: null, parent_group_id: null, member_course_ids: [] });
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: [c('CO1005', 3)].map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [group(G, 'Tự chọn A', 'listed'), group(F, 'Tự do', 'any')],
      relations: [], categories: [], specializations: [], policy, openedSemesters: [],
      profile: { admission_year: 2023, target_specialization_id: null },
      studentCourses: [
        { course: c('XX101', 3), status: 'in-progress', counted_block: G },
        { course: c('CO1005', 3), status: 'not-started', counted_block: 'missing' },
      ],
    }, {}, new Date('2026-11-20T00:00:00Z'));
    // Khối không còn trong chương trình ('missing') thì bỏ qua.
    expect(input.student.block_overrides).toEqual({ XX101: 'Tự chọn A' });
  });

  it('uses the current semester declared in the profile, else the date', () => {
    const c = (code: string, credits: number) => ({ id: code, code, name: code, credits });
    const src = {
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: [c('CO1005', 3)].map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], categories: [], specializations: [], policy, openedSemesters: [],
      profile: { admission_year: 2023, target_specialization_id: null }, studentCourses: [],
    };
    const date = new Date('2026-11-20T00:00:00Z');
    expect(buildPlannerInput(src, {}, date).student.current_semester).toBe('261');
    expect(buildPlannerInput({ ...src, profile: { ...src.profile, current_semester: '253' } }, {}, date)
      .student.current_semester).toBe('253');
  });

  it('treats an in-progress course passed before as an improvement: passed even if it fails', () => {
    const c = (code: string, credits: number) => ({ id: code, code, name: code, credits });
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: [c('XX101', 4), c('XX102', 3)].map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], categories: [], specializations: [], policy, openedSemesters: [],
      profile: { admission_year: 2023, target_specialization_id: null },
      studentCourses: [
        { course: c('XX101', 4), status: 'in-progress', passed_before: true, score: '6.5', letter_grade: 'C+' },
        { course: c('XX102', 3), status: 'in-progress', passed_before: false },
      ],
    }, { in_progress_results: { XX101: 'fail', XX102: 'fail' } }, new Date('2026-11-20T00:00:00Z'));
    // XX101 đã từng đạt: học cải thiện, gửi là đã đạt, không cần giả định đậu/rớt. XX102 chưa đạt: rớt thì học lại.
    expect(input.student.student_courses).toEqual([
      { course_code: 'XX101', status: 'completed' }, { course_code: 'XX102', status: 'in-progress' }]);
    expect(input.scenario.in_progress_results).toEqual({ XX102: 'fail' });
    expect(input.student.scores).toEqual([{ code: 'XX101', score: '6.5', letter: 'C+' }]);
  });

  it('keeps ungrouped graduation conditions out of the schedule', () => {
    const c = (code: string, credits: number) => ({ id: code, code, name: code, credits });
    const input = buildPlannerInput({
      curriculum: { code: 'X', name: 'X', cohort: 2023, duration_years: 4, min_semester_credits: 14, max_semester_credits: 21 },
      items: [c('CO1005', 3), c('PE1003', 0), c('PE1005', 0)].map((course) => ({ course, recommended_year: 1, recommended_term: 1 })),
      groups: [], relations: [], categories: [{ name: 'Điều kiện', kind: 'graduation_condition', member_course_ids: ['PE1003', 'PE1005'] }], specializations: [], policy, openedSemesters: [],
      profile: { admission_year: 2023, target_specialization_id: null }, studentCourses: [],
    }, {}, new Date('2026-11-20T00:00:00Z'));
    expect(input.conditions).toEqual(['PE1003', 'PE1005']);
  });

  it('rejects a malformed skip_semesters entry', async () => {
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ skip_semesters: ['26'] }).expect(400);
  });

  it.each(['greedy', 'cpsat', 'clingo'])('forwards %s to Pods', async solver => {
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ solver, status: 'OPTIMAL', semesters: [] });
    try {
      await request(server()).post('/api/plans/solve').set('Origin', origin).send({ solver }).expect(200);
      expect(spy).toHaveBeenCalledWith(expect.any(Object), solver);
    } finally {
      spy.mockRestore();
    }
  });

  it('adds course names and the curriculum code to the solve result', async () => {
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL', semesters: [
      { semester_code: '262', courses: [{ code: 'CS201', credits: 4 }, { code: 'ZZ999', credits: 3 }] },
    ] });
    const res = await request(server()).post('/api/plans/solve').set('Origin', origin).send({}).expect(200);
    spy.mockRestore();
    const body = (res.body as { data?: Record<string, unknown> }).data ?? res.body as Record<string, unknown>;
    expect(body.curriculum_code).toBe('TOY-2025');
    expect((body.semesters as { courses: unknown[] }[])[0].courses).toEqual([
      { code: 'CS201', credits: 4, name: 'Mon CS201' }, { code: 'ZZ999', credits: 3 },
    ]);
  });

  it('passes what-if fields of phase 12 to the solver (assumed_fail, offered, disabled priorities)', async () => {
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL' });
    const assumed = [{ course_code: 'CS301', semester_code: '262' }];
    const offered = [{ course_code: 'CS302', semester_code: '263' }];
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ assumed_fail: assumed, offered, preferences: { order: ['S8', 'S1'], disabled: ['S2'] } }).expect(200);
    const [input] = spy.mock.calls[0] as [{ scenario: Record<string, unknown> }, string];
    spy.mockRestore();
    expect(input.scenario.assumed_fail).toEqual(assumed);
    expect(input.scenario.offered).toEqual(offered);
    expect(input.scenario.preferences).toEqual({ order: ['S8', 'S1'], disabled: ['S2'] });
  });

  it('looks up a course typed into the free elective slot and pins it', async () => {
    await app.get<Repository<Course>>(getRepositoryToken(Course)).save({ code: 'XX777', name: 'Mon ngoai chuong trinh', credits: 3 });
    const spy = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL' });
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ free_choices: [{ course_code: 'xx777 ', semester_code: '271' }] }).expect(200);
    const [input] = spy.mock.calls[0] as [{ scenario: Record<string, unknown>; courses: { code: string }[];
      student: { free_choices: string[] } }, string];
    spy.mockRestore();
    expect(input.courses.map((c) => c.code)).toContain('XX777');
    expect(input.student.free_choices).toEqual(['XX777']);
    expect(input.scenario.locked).toEqual([{ course_code: 'XX777', semester_code: '271' }]);
    // Môn tự chọn trong chương trình cũng tính vào ô tự do.
    const spy2 = jest.spyOn(runner, 'run').mockResolvedValue({ status: 'OPTIMAL' });
    await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ free_choices: [{ course_code: 'EL301', semester_code: '271' }] }).expect(200);
    const [inside] = spy2.mock.calls[0] as unknown as [{ student: { free_choices: string[] } }];
    spy2.mockRestore();
    expect(inside.student.free_choices).toEqual(['EL301']);
    const bad = await request(server()).post('/api/plans/solve').set('Origin', origin)
      .send({ free_choices: [{ course_code: 'NOPE01', semester_code: '271' }] }).expect(400);
    expect(JSON.stringify(bad.body)).toContain('NOPE01');
  });

  it('returns E5 when the internal solver is busy', async () => {
    const old = process.env;
    process.env = { ...old, SOLVER_URL: 'http://localhost:8010', SOLVER_TOKEN: 'test' };
    const post = jest.spyOn(global, 'fetch').mockResolvedValue(new Response(null, { status: 503 }));
    try {
      const result = await request(server()).post('/api/plans/solve').set('Origin', origin).send({}).expect(503);
      expect(result.body).toMatchObject({ error: true, code: 'E5' });
    } finally {
      post.mockRestore();
      process.env = old;
    }
  });

  describe('with prepared solver responses', () => {
    const old = process.env;
    beforeEach(() => {
      process.env = { ...old, SOLVER_URL: 'http://localhost:8010', SOLVER_TOKEN: 'test', SOLVER_API_STYLE: 'versioned' };
    });
    afterEach(() => {
      jest.restoreAllMocks();
      process.env = old;
    });
    const solve = () => request(server()).post('/api/plans/solve').set('Origin', origin).send({ solver: 'cpsat' });

    it('passes a time-limit result to the student unchanged', async () => {
      jest.spyOn(global, 'fetch').mockResolvedValue(Response.json({ status: 'TIMEOUT', solver: 'cpsat', semesters: [] }));
      const res = await solve().expect(200);
      expect(res.body).toMatchObject({ error: false, data: { status: 'TIMEOUT', solver: 'cpsat', semesters: [] } });
    });

    it('keeps a proven conflict apart from a service failure', async () => {
      jest.spyOn(global, 'fetch').mockResolvedValue(Response.json({ status: 'UNSAT', solver: 'cpsat', semesters: [] }));
      const res = await solve().expect(200);
      expect(res.body).toMatchObject({ error: false, data: { status: 'UNSAT' } });
    });

    it('reports an unreachable solver as a temporary failure the student can retry', async () => {
      jest.spyOn(global, 'fetch').mockRejectedValue(new TypeError('fetch failed'));
      const res = await solve().expect(503);
      expect(res.body).toMatchObject({ error: true, code: 'E5' });
    });

    it('reports an empty or unreadable solver response as an error, not a result', async () => {
      // Node's fetch raises the JSON SyntaxError from its own realm, which Jest's sandbox does not see as
      // `SyntaxError`; rethrow the same failure from the test realm, as plain Node does at runtime.
      const unreadable = (body: string) => {
        const response = new Response(body, { status: 200 });
        const json = response.json.bind(response);
        response.json = () => json().catch((error: Error) => { throw new SyntaxError(error.message); });
        return response;
      };
      const fetch = jest.spyOn(global, 'fetch');
      fetch.mockResolvedValueOnce(unreadable(''));
      const empty = await solve().expect(502);
      expect(empty.body).toMatchObject({ error: true });
      fetch.mockResolvedValueOnce(unreadable('<html>proxy error</html>'));
      await solve().expect(502);
      fetch.mockResolvedValueOnce(Response.json({}));
      await solve().expect(502);
      fetch.mockResolvedValueOnce(Response.json({ status: 'OPTIMAL' }));
      await solve().expect(502);
    });
  });

  it('rejects unknown request fields', async () => {
    await request(server()).post('/api/plans/solve').set('Origin', origin).send({ hack: 1 }).expect(400);
  });

  it('generates enough semesters around the current one', () => {
    const sems = semestersFor(2023, '261');
    expect(sems.slice(0, 3)).toEqual(['231', '232', '233']);
    expect(sems.filter((s) => !s.endsWith('3')).length).toBeGreaterThanOrEqual(12);
    expect(sems.indexOf('261')).toBeGreaterThan(0);
  });
});
