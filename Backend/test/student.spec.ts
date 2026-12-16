import { ExecutionContext, INestApplication, Module } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { TypeOrmModule, getRepositoryToken } from '@nestjs/typeorm';
import { randomUUID } from 'crypto';
import { Workbook } from 'exceljs';
import { DataType, newDb } from 'pg-mem';
import request from 'supertest';
import { Repository } from 'typeorm';
import { setupApp } from '../src/app.setup';
import { JwtAuthGuard } from '../src/auth/guards/jwt-auth.guard';
import { Course } from '../src/course/entities/course.entity';
import { CourseCategory } from '../src/curriculum/entities/course-category.entity';
import { CourseCategoryMember } from '../src/curriculum/entities/course-category-member.entity';
import { MYBK_HEADERS } from '../src/student/mybk-excel';
import { CourseGroupMember } from '../src/curriculum/entities/course-group-member.entity';
import { CourseGroup } from '../src/curriculum/entities/course-group.entity';
import { CourseRelation } from '../src/curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../src/curriculum/entities/curriculum-course.entity';
import { Curriculum } from '../src/curriculum/entities/curriculum.entity';
import { CurriculumSpecialization } from '../src/curriculum/entities/curriculum-specialization.entity';
import { StudentProgressService } from '../src/student/student-progress.service';
import { CourseResultStatus, StudentCourseResult } from '../src/student/entities/student-course-result.entity';
import { StudentProfile } from '../src/student/entities/student-profile.entity';
import { StudentCourseController } from '../src/student/student-course.controller';
import { StudentProfileController } from '../src/student/student-profile.controller';
import { StudentService } from '../src/student/student.service';
import { User } from '../src/user/entities/user.entity';
import { ROLE } from '../src/user/enum/role';

const origin = 'http://localhost:5173';
const studentId = randomUUID();
const entities = [
  User, Course, Curriculum, CurriculumCourse, CourseGroup, CourseGroupMember, CourseRelation,
  CurriculumSpecialization, StudentProfile, StudentCourseResult, CourseCategory, CourseCategoryMember,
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
  controllers: [
    StudentProfileController, StudentCourseController,
  ],
  providers: [StudentService, StudentProgressService],
})
class StudentTestModule {}

describe('Student API', () => {
  let app: INestApplication;
  let course: Course;
  let extraCourse: Course;
  let curriculum: Curriculum;
  const server = () => app.getHttpServer();

  beforeAll(async () => {
    const module = await Test.createTestingModule({ imports: [StudentTestModule] })
      .overrideGuard(JwtAuthGuard).useValue({
        canActivate: (context: ExecutionContext) => {
          context.switchToHttp().getRequest().user = {
            id: studentId,
            email: 'minh.anh@hcmut.edu.vn',
            role: ROLE.STUDENT,
            sessionId: randomUUID(),
          };
          return true;
        },
      })
      .compile();
    app = module.createNestApplication();
    setupApp(app, [origin]);
    await app.init();

    const users = module.get<Repository<User>>(getRepositoryToken(User));
    await users.save(users.create({ id: studentId, email: 'minh.anh@hcmut.edu.vn', password: 'hash', role: ROLE.STUDENT }));

    const courses = module.get<Repository<Course>>(getRepositoryToken(Course));
    course = await courses.save(courses.create({ code: 'CO2003', name: 'Cấu trúc dữ liệu', credits: 4 }));
    // Môn không thuộc chương trình, dùng cho tự chọn tự do.
    extraCourse = await courses.save(courses.create({ code: 'CO9999', name: 'Tự chọn tự do', credits: 3 }));

    const curricula = module.get<Repository<Curriculum>>(getRepositoryToken(Curriculum));
    curriculum = await curricula.save(curricula.create({
      code: 'CS-2023', name: 'Khoa học máy tính', major: 'CNTT', faculty: 'CNTT',
      cohort: 2023, duration_years: 4, min_semester_credits: 1, max_semester_credits: 18,
    }));

    const assignments = module.get<Repository<CurriculumCourse>>(getRepositoryToken(CurriculumCourse));
    await assignments.save(assignments.create({
      curriculum_id: curriculum.id, course_id: course.id, recommended_year: 2, recommended_term: 1,
    }));

  });

  afterAll(async () => {
    await app.close();
  });

  it('returns an empty profile, then creates and updates it', async () => {
    const empty = await request(server()).get('/api/student-profiles/me').expect(200);
    expect(empty.body.data).toBeNull();

    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ current_semester: '261' }).expect(400);
    const created = await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ curriculum_id: curriculum.id, current_semester: '261' }).expect(200);
    expect(created.body.data).toEqual({
      user_id: expect.any(String), curriculum_id: curriculum.id,
      current_semester: '261', specialization_id: null,
    });

    const cleared = await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ current_semester: null }).expect(200);
    expect(cleared.body.data.current_semester).toBeNull();

    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ current_semester: '264' }).expect(400);
    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ curriculum_id: randomUUID() }).expect(400);
  });

  it('lets the student target a specialization of their own curriculum', async () => {
    const specializations = app.get<Repository<CurriculumSpecialization>>(getRepositoryToken(CurriculumSpecialization));
    const target = await specializations.save(specializations.create({
      curriculum_id: curriculum.id, code: 'CNPM', name: 'Công nghệ Phần mềm',
    }));

    const chosen = await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ specialization_id: target.id }).expect(200);
    expect(chosen.body.data.specialization_id).toBe(target.id);

    // Chuyên ngành phải thuộc chương trình của hồ sơ.
    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ specialization_id: randomUUID() }).expect(400);

    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ curriculum_id: null }).expect(400);
    const dropped = await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ specialization_id: null }).expect(200);
    expect(dropped.body.data.specialization_id).toBeNull();
    await request(server()).patch('/api/student-profiles/me').set('Origin', origin)
      .send({ curriculum_id: curriculum.id }).expect(200);
  });

  it('declares course status', async () => {
    const save = (items: { course_id: string; status: string }[]) =>
      request(server()).put('/api/student-courses/me').set('Origin', origin).send({ items });

    const declared = await save([{ course_id: course.id, status: 'in-progress' }]).expect(200);
    expect(declared.body.data).toHaveLength(1);
    expect(declared.body.data[0]).toMatchObject({ course_id: course.id, status: 'in-progress' });
    expect(declared.body.data[0].course.code).toBe('CO2003');

    // "Đã học nhưng rớt": cần cho quy tắc học trước (HT).
    const failed = await save([{ course_id: course.id, status: 'failed' }]).expect(200);
    expect(failed.body.data[0].status).toBe('failed');

    const updated = await save([{ course_id: course.id, status: 'completed' }]).expect(200);
    expect(updated.body.data[0].status).toBe('completed');

    const list = await request(server()).get('/api/student-courses/me').expect(200);
    expect(list.body.data).toHaveLength(1);
    expect(list.body.data[0].course.code).toBe('CO2003');

    await save([{ course_id: course.id, status: 'official' }]).expect(400);
    await save([{ course_id: randomUUID(), status: 'completed' }]).expect(400);

    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [], remove_course_ids: [course.id] }).expect(200);
    const empty = await request(server()).get('/api/student-courses/me').expect(200);
    expect(empty.body.data).toHaveLength(0);
  });

  it('keeps the grade only while the status stays the same', async () => {
    const results = app.get<Repository<StudentCourseResult>>(getRepositoryToken(StudentCourseResult));
    await results.save({ user_id: studentId, course_id: course.id, status: CourseResultStatus.PASSED, score: '8.5', letter_grade: 'A' });
    const save = (status: string) => request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [{ course_id: course.id, status }] }).expect(200);

    expect((await save('completed')).body.data[0]).toMatchObject({ status: 'completed', score: '8.5', letter_grade: 'A' });
    expect((await save('failed')).body.data[0]).toMatchObject({ status: 'failed', score: null, letter_grade: null });

    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [], remove_course_ids: [course.id] }).expect(200);
  });

  it('declares many course statuses at once and keeps the others', async () => {
    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [{ course_id: course.id, status: 'in-progress' }] }).expect(200);

    // Một môn đã khai được cập nhật, một môn mới được tạo.
    const saved = await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [
        { course_id: course.id, status: 'completed' },
        { course_id: extraCourse.id, status: 'failed' },
      ],
    }).expect(200);
    const statusOf = (rows: { course_id: string; status: string }[], id: string) =>
      rows.find(row => row.course_id === id)?.status;
    expect(saved.body.data).toHaveLength(2);
    expect(statusOf(saved.body.data, course.id)).toBe('completed');
    expect(statusOf(saved.body.data, extraCourse.id)).toBe('failed');

    // Môn không tồn tại, trùng môn hoặc trạng thái sai: từ chối cả lô, không ghi gì.
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'not-started' }, { course_id: randomUUID(), status: 'completed' }],
    }).expect(400);
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'not-started' }, { course_id: course.id, status: 'completed' }],
    }).expect(400);
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'official' }],
    }).expect(400);
    const unchanged = await request(server()).get('/api/student-courses/me').expect(200);
    expect(statusOf(unchanged.body.data, course.id)).toBe('completed');

    // Danh sách rỗng hợp lệ, không đổi gì.
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({ items: [] }).expect(200);

    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [], remove_course_ids: [course.id, extraCourse.id] }).expect(200);
  });

  it('saves and removes course statuses in one request', async () => {
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'completed' }, { course_id: extraCourse.id, status: 'in-progress' }],
    }).expect(200);

    const saved = await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'failed' }],
      // Môn chưa khai trong danh sách xoá thì bỏ qua.
      remove_course_ids: [extraCourse.id, randomUUID()],
    }).expect(200);
    expect(saved.body.data).toHaveLength(1);
    expect(saved.body.data[0]).toMatchObject({ course_id: course.id, status: 'failed' });

    // Cùng một môn vừa ghi vừa xoá: từ chối.
    await request(server()).put('/api/student-courses/me').set('Origin', origin).send({
      items: [{ course_id: course.id, status: 'completed' }],
      remove_course_ids: [course.id],
    }).expect(400);

    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [], remove_course_ids: [course.id] }).expect(200);
    const empty = await request(server()).get('/api/student-courses/me').expect(200);
    expect(empty.body.data).toHaveLength(0);
  });

  it('previews Excel without writes and keeps enrolled courses when applying results', async () => {
    await request(server()).put('/api/student-courses/me').set('Origin', origin)
      .send({ items: [{ course_id: course.id, status: 'in-progress' }] }).expect(200);

    const workbook = new Workbook();
    const sheet = workbook.addWorksheet('myBK');
    sheet.addRow([...MYBK_HEADERS]);
    for (const item of [course, extraCourse]) {
      const values: Partial<Record<typeof MYBK_HEADERS[number], number | string>> = {
        'Khối kiến thức': '(1) NGOAICTDT', 'Mã môn học': item.code, 'Số tín chỉ': item.credits,
        'Điểm số': 21, 'Điểm đạt': 1,
      };
      sheet.addRow(MYBK_HEADERS.map(header => values[header] ?? ''));
    }
    const file = Buffer.from(await workbook.xlsx.writeBuffer());
    const preview = await request(server()).post('/api/student-courses/me/mybk/preview').set('Origin', origin)
      .attach('file', file, 'fixture.xlsx').expect(200);
    expect(preview.body.data.changes).toMatchObject([{ code: extraCourse.code, status: 'completed', score: null }]);
    const before = await request(server()).get('/api/student-courses/me').expect(200);
    expect(before.body.data).toHaveLength(1);

    const commit = () => request(server()).post('/api/student-courses/me/mybk/import').set('Origin', origin)
      .field('curriculum_id', curriculum.id).attach('file', file, 'fixture.xlsx');
    expect((await commit().expect(200)).body.data.written_courses).toBe(1);
    expect((await commit().expect(200)).body.data.written_courses).toBe(0);
    const after = await request(server()).get('/api/student-courses/me').expect(200);
    expect(after.body.data).toEqual(expect.arrayContaining([
      expect.objectContaining({ course_id: course.id, status: 'in-progress' }),
      expect.objectContaining({ course_id: extraCourse.id, status: 'completed', score: null }),
    ]));
  });
});
