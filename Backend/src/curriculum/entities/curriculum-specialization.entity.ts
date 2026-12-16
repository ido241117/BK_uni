import { Column, Entity, PrimaryGeneratedColumn, JoinColumn, ManyToOne, Unique } from 'typeorm';
import { Curriculum } from './curriculum.entity';

/**
 * Chuyên ngành **không bắt buộc** của một chương trình.
 *
 * Chuyên ngành không thêm tín chỉ vào chuẩn tốt nghiệp: nó chỉ thu hẹp một số khối tự chọn
 * gốc (ví dụ "chọn 5 trong 44 môn nhóm C" thành "chọn 5 trong 9 môn nhóm C của CNPM").
 * Mỗi phần thu hẹp là một `course_groups` có `specialization_id` và `parent_group_id`.
 * Sinh viên đạt chuyên ngành khi thỏa mọi khối con của chuyên ngành đó.
 */
@Entity('specializations')
@Unique('UQ_curriculum_specialization_id_curriculum', ['id', 'curriculum_id'])
export class CurriculumSpecialization {
  @PrimaryGeneratedColumn('uuid')
  id!: string;

  @Column({ type: 'uuid' })
  curriculum_id!: string;

  @ManyToOne(() => Curriculum, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'curriculum_id', foreignKeyConstraintName: 'FK_curriculum_specialization_curriculum' })
  curriculum!: Curriculum;

  @Column({ type: 'varchar', length: 40 })
  code!: string;

  @Column({ type: 'varchar', length: 255 })
  name!: string;

  description!: string | null;
}
