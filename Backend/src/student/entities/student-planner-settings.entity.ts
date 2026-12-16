import { Column, Entity, JoinColumn, OneToOne } from 'typeorm';
import { BaseEntityCustom } from '../../common/entities/base-custom.entity';
import { User } from '../../user/entities/user.entity';

/** UI metadata and legacy settings. Relational plans and scenarios live in planner/roadmap.entities.ts. */
@Entity('student_planner_settings')
export class StudentPlannerSettings extends BaseEntityCustom {
  @Column({ type: 'uuid', unique: true })
  user_id!: string;

  @OneToOne(() => User, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'user_id', foreignKeyConstraintName: 'FK_student_planner_settings_user' })
  user!: User;

  @Column({ type: 'jsonb' })
  settings!: Record<string, unknown>;
}
