import { Column, Entity, PrimaryGeneratedColumn } from 'typeorm';

@Entity('curricula')
export class Curriculum {
  @PrimaryGeneratedColumn('uuid')
  id!: string;

  @Column({ type: 'varchar', length: 40, unique: true })
  code!: string;

  @Column({ type: 'varchar', length: 255 })
  name!: string;

  major!: string;

  faculty!: string;

  @Column({ type: 'smallint' })
  cohort!: number;

  @Column({ type: 'smallint' })
  duration_years!: number;

  @Column({ type: 'smallint' })
  min_semester_credits!: number;

  @Column({ type: 'smallint' })
  max_semester_credits!: number;

  description!: string | null;

  /** Tổng tín chỉ tốt nghiệp khai báo ở nguồn; `null` khi không rõ (tính từ các khối). */
  total_credits!: number | null;

  /**
   * `true` khi sinh viên phải đạt đúng một chuyên ngành mới đủ điều kiện tốt nghiệp (myBK: các chuyên ngành là
   * CTĐT con cộng tín chỉ, không có chuyên ngành "chung"). `false`: chuyên ngành là tùy chọn.
   */
  @Column({ type: 'boolean', default: false })
  specialization_required!: boolean;

  /** Hệ thống nguồn của dữ liệu (vd `mybk`); `null` với chương trình nhập tay. */
  source_system!: string | null;

  /** Mã CTĐT ở nguồn, vd `DH_CQ_MT_NG_KHM_2023`. */
  source_code!: string | null;

  /** Id CTĐT ở nguồn. */
  source_id!: number | null;

  /** Phiên bản CTĐT ở nguồn, vd `DH_CQ_MT_NG_KHM_2023.v01`. */
  source_version!: string | null;

  /** Tên tiếng Anh của chương trình. */
  name_en!: string | null;

  /**
   * Giới thiệu chương trình (myBK `v2/curriculums`), văn bản thuần. Không trả trong danh sách để trang nhẹ;
   * chỉ có ở `GET /curricula/{id}`.
   */
  profile?: CurriculumProfile | null;

  /** Mã CTĐT myBK cung cấp `profile`; khác `source_code` khi mượn từ khóa gần nhất cùng ngành. */
  profile_source_code!: string | null;

  /** Thời điểm myBK đồng bộ bản ghi gốc lần cuối (`lastSyncedAt`). */
  source_synced_at!: Date | null;
}

export const CURRICULUM_PROFILE_FIELDS = [
  'overview',
  'career_opportunities',
  'admission_target',
  'training_process',
  'assessment_method',
] as const;

export type CurriculumProfileField = (typeof CURRICULUM_PROFILE_FIELDS)[number];

/** Một ngôn ngữ của phần giới thiệu; trường không có nội dung thì vắng hoặc `null`. */
export type CurriculumProfileText = Partial<Record<CurriculumProfileField, string | null>>;

export interface CurriculumProfile {
  vi?: CurriculumProfileText;
  en?: CurriculumProfileText;
}
