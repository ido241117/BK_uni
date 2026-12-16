import { randomUUID } from 'crypto';
import { DataSource } from 'typeorm';
import { entities } from '../src/database/entities';
import { readRoadmap, writeRoadmap } from '../src/planner/roadmap.store';
import { StudentPlannerSettings } from '../src/student/entities/student-planner-settings.entity';
import {
  Plan,
  PlanCourse,
  Scenario,
  ScenarioAssumption,
  ScenarioPin,
  ScenarioWantedCourse,
} from '../src/planner/roadmap.entities';

// Use a disposable local PostgreSQL database initialized with database/{01,06} only.
const url = process.env.ROADMAP_TEST_URL;
(url ? describe : describe.skip)('ERD roadmap persistence', () => {
  it('round-trips current and saved scenarios, enforces versioning and cascades only owned snapshots', async () => {
    if (!url || !['localhost', '127.0.0.1'].includes(new URL(url).hostname)) throw Error('Local test DB required');
    const db = await new DataSource({
      type: 'postgres',
      url,
      schema: 'bk_uni',
      entities,
      synchronize: false,
      installExtensions: false,
    }).initialize();
    const runner = db.createQueryRunner();
    await runner.startTransaction();
    try {
      const m = runner.manager;
      const uid = randomUUID(),
        other = randomUUID(),
        cid = randomUUID(),
        code = uid.slice(0, 8);
      await m.query(
        "INSERT INTO bk_uni.curricula(id,code,name,cohort,duration_years,min_semester_credits,max_semester_credits) VALUES ($1,$2,'Test',2025,4,12,21)",
        [cid, code],
      );
      await m.query("INSERT INTO bk_uni.courses(code,name,credits) VALUES ($1,'Test',3)", [code]);
      for (const id of [uid, other]) {
        await m.query("INSERT INTO bk_uni.users(id,email,password_hash) VALUES ($1,$2,'fixture')", [
          id,
          id + '@example.test',
        ]);
        await m.query('INSERT INTO bk_uni.student_profiles(user_id,curriculum_id) VALUES ($1,$2)', [id, cid]);
      }
      const at = { course_code: code, semester_code: '262' };
      const scenario = {
        locked: [at],
        offered: [at],
        notOffered: [],
        results: { [code]: 'pass' },
        wanted: [code],
        summers: ['263'],
        skipped: ['271'],
        graduateBy: '272',
        priorities: [
          { id: 'S8', on: false },
          { id: 'S1', on: true },
        ],
        targets: { 262: 14 },
        assumedFail: [],
        freeChoices: [],
      };
      const plan = {
        id: 'legacy-local-id',
        name: 'A',
        starred: true,
        checked: true,
        savedAt: new Date().toISOString(),
        scenario,
        result: {
          status: 'OPTIMAL',
          semesters: [{ semester_code: '262', credits: 3, courses: [{ code, credits: 3 }] }],
        },
      };
      const state = { scenario, plans: [plan], notes: ['test'] };
      await m.insert(StudentPlannerSettings, { user_id: uid, settings: state as never });
      expect((await readRoadmap(m, uid)).settings).toEqual(state);
      const { revision } = await writeRoadmap(m, uid, state);
      expect((await readRoadmap(m, uid)).settings).toEqual(state);
      const original = await m.findOneByOrFail(Plan, { user_id: uid });
      expect(await m.countBy(PlanCourse, { plan_id: original.id })).toBe(1);
      const snapshot = await m.findOneByOrFail(Scenario, { plan_id: original.id });
      for (const entity of [ScenarioAssumption, ScenarioPin, ScenarioWantedCourse])
        expect(await m.countBy(entity, { scenario_id: snapshot.id })).toBeGreaterThan(0);
      await writeRoadmap(m, other, state);
      await expect(writeRoadmap(m, uid, state)).rejects.toThrow(/Tải lại/);
      await expect(writeRoadmap(m, uid, { scenario, plans: [plan, plan] }, revision)).rejects.toThrow();
      await expect(
        writeRoadmap(m, uid, { scenario: { wanted: ['UNKNOWN-COURSE'] }, plans: [] }, revision),
      ).rejects.toThrow();
      const originalAssumption = await m.findOneByOrFail(ScenarioAssumption, { scenario_id: snapshot.id });
      const changed = {
        scenario: { ...scenario, wanted: [], locked: [] },
        plans: [
          { ...plan, name: 'B', starred: false },
          { ...plan, name: 'A', id: 'next' },
        ],
      };
      const next = await writeRoadmap(m, uid, changed, revision);
      expect((await readRoadmap(m, uid)).settings).toEqual(changed);
      expect(await m.countBy(ScenarioAssumption, { id: originalAssumption.id })).toBe(1);
      await writeRoadmap(m, uid, { scenario, plans: [] }, next.revision);
      expect(await m.countBy(Plan, { user_id: uid })).toBe(0);
      expect(await m.countBy(Scenario, { user_id: uid })).toBe(1);
      expect(await m.countBy(ScenarioPin, { scenario_id: snapshot.id })).toBe(0);
      expect((await readRoadmap(m, other)).settings).toEqual(state);
    } finally {
      await runner.rollbackTransaction();
      await runner.release();
      await db.destroy();
    }
  }, 20000);
});
