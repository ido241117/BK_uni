import { Column, Entity, PrimaryColumn, PrimaryGeneratedColumn, Unique } from 'typeorm';

// src/database/baseline/01-schema.sql owns the FKs, partial indexes and semester_code domain.
// node-postgres returns arrays of a custom domain as PostgreSQL array literals.
const semesters = {
  to: (values: number[]) => values,
  from: (values: number[] | string) =>
    Array.isArray(values) ? values.map(Number) : values.slice(1, -1).split(',').filter(Boolean).map(Number),
};

@Entity('plans')
@Unique(['user_id', 'name'])
export class Plan {
  @PrimaryGeneratedColumn('uuid') id!: string;
  @Column('uuid') user_id!: string;
  @Column('varchar', { length: 120 }) name!: string;
  @Column('boolean', { default: false }) is_baseline!: boolean;
  @Column('timestamptz', { default: () => 'now()' }) created_at!: Date;
}

@Entity('plan_courses')
export class PlanCourse {
  @PrimaryColumn('uuid') plan_id!: string;
  @PrimaryColumn('uuid') course_id!: string;
  @Column('smallint') semester!: number;
}

@Entity('scenarios')
export class Scenario {
  @PrimaryGeneratedColumn('uuid') id!: string;
  @Column('uuid') user_id!: string;
  @Column('uuid', { nullable: true, unique: true }) plan_id!: string | null;
  @Column('smallint', { nullable: true }) max_semester_credits!: number | null;
  @Column('smallint', { nullable: true }) target_semester_credits!: number | null;
  @Column('smallint', { nullable: true }) graduation_deadline!: number | null;
  @Column('smallint', { array: true, transformer: semesters }) summer_semesters!: number[];
  @Column('smallint', { array: true, transformer: semesters }) off_semesters!: number[];
  @Column('text', { array: true }) priorities!: string[];
}

@Entity('scenario_assumptions')
export class ScenarioAssumption {
  @PrimaryGeneratedColumn('uuid') id!: string;
  @Column('uuid') scenario_id!: string;
  @Column('uuid') course_id!: string;
  @Column('varchar') kind!: 'will_pass' | 'will_fail' | 'offered' | 'not_offered';
  @Column('smallint', { nullable: true }) semester!: number | null;
}

@Entity('scenario_pins')
export class ScenarioPin {
  @PrimaryColumn('uuid') scenario_id!: string;
  @PrimaryColumn('uuid') course_id!: string;
  @Column('smallint') semester!: number;
}

@Entity('scenario_wanted_courses')
export class ScenarioWantedCourse {
  @PrimaryColumn('uuid') scenario_id!: string;
  @PrimaryColumn('uuid') course_id!: string;
}

export const roadmapEntities = [Plan, PlanCourse, Scenario, ScenarioAssumption, ScenarioPin, ScenarioWantedCourse];
