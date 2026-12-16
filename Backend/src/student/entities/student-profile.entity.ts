import { Column, Entity, PrimaryColumn } from 'typeorm';

@Entity('student_profiles')
export class StudentProfile {
  @PrimaryColumn({ type: 'uuid' })
  user_id!: string;

  @Column({ type: 'uuid' })
  curriculum_id!: string;

  @Column({ type: 'uuid', nullable: true })
  specialization_id!: string | null;

  @Column({
    type: 'smallint',
    nullable: true,
    transformer: {
      to: (value: string | null | undefined) => value == null ? value : Number(value),
      from: (value: number | null | undefined) => value == null ? value : String(value),
    },
  })
  current_semester!: string | null;
}
