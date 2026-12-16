import { Column, Entity, JoinColumn, ManyToOne, OneToMany, PrimaryGeneratedColumn } from 'typeorm';
import { Course } from '../../course/entities/course.entity';
import { CourseOutlineRelation } from './course-outline-relation.entity';

/**
 * Một phiên bản đề cương của một môn (UC12). `content` giữ nguyên đề cương trong tệp `bkuni.course-outlines`
 * (bản có định dạng nếu tệp có). Thông tin hiển thị như tên, tín chỉ đọc từ `content`.
 */
@Entity('course_outlines')
export class CourseOutline {
  @PrimaryGeneratedColumn('uuid')
  id!: string;

  @Column({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'course_id' })
  course!: Course;

  @Column({ type: 'varchar', length: 20 })
  version!: string;

  /** Học kỳ bắt đầu áp dụng, mã 3 số (ví dụ "261"); `null` khi nguồn không ghi. */
  @Column({
    type: 'smallint',
    nullable: true,
    transformer: {
      to: (value: string | null | undefined) => value == null ? value : Number(value),
      from: (value: number | null) => value == null ? null : String(value),
    },
  })
  applies_from!: string | null;

  @Column({ type: 'jsonb', select: false })
  content!: object;

  /** md5 của `content::text`, để biết lần nhập sau có đổi nội dung không. */
  @Column({ type: 'char', length: 32 })
  content_hash!: string;

  @OneToMany(() => CourseOutlineRelation, relation => relation.outline)
  relations!: CourseOutlineRelation[];
}
