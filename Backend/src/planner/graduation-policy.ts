import { BadRequestException } from '@nestjs/common';
import { Column, Entity, EntityManager, PrimaryColumn } from 'typeorm';

type Kind = 'internship' | 'specialized_project' | 'thesis';

@Entity('graduation_rules')
export class GraduationRule {
  @PrimaryColumn({ type: 'varchar', length: 32 }) kind!: Kind;
  @Column('double precision') ratio!: number;
}

@Entity('course_planning_rules')
export class CoursePlanningRule {
  @PrimaryColumn({ type: 'varchar', length: 20 }) course_code!: string;
  @Column({ type: 'varchar', length: 32, nullable: true }) graduation_kind!: Kind | null;
  @Column({ default: false }) summer_excluded!: boolean;
}

export class PlanningPolicy {
  constructor(
    readonly thresholds: Record<Kind, number>,
    private readonly kinds: Map<string, Kind>,
    readonly summerExclusions: Set<string>,
  ) {}

  graduationKind(code: string): Kind {
    const kind = this.kinds.get(code);
    if (!kind) throw new BadRequestException('Chưa cấu hình loại học phần tốt nghiệp cho mã ' + code);
    return kind;
  }

  static async load(manager: EntityManager): Promise<PlanningPolicy> {
    const [rules, courses] = await Promise.all([
      manager.find(GraduationRule),
      manager.find(CoursePlanningRule),
    ]);
    const ratios = Object.fromEntries(rules.map(r => [r.kind, r.ratio]));
    const kinds = new Map<string, Kind>();
    const excluded = new Set<string>();
    for (const row of courses) {
      if (row.graduation_kind) kinds.set(row.course_code, row.graduation_kind);
      if (row.summer_excluded) excluded.add(row.course_code);
    }
    for (const kind of ['internship', 'specialized_project', 'thesis']) {
      if (!ratios[kind]) throw new Error('Thiếu ngưỡng tốt nghiệp cho ' + kind);
    }
    return new PlanningPolicy(ratios as Record<Kind, number>, kinds, excluded);
  }
}
