import { type ReactNode, useMemo, useRef, useState } from 'react';
import { Alert, Button, Card, Collapse, Descriptions, Input, Modal, Select, Space, Switch, Table, Tabs, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router';
import { LuCircleCheck, LuClipboardPaste, LuFileText, LuListChecks, LuPencil, LuUndo2, LuUpload, LuX } from 'react-icons/lu';
import { EmptyState, IOutLinedBtn, ISolidBtn } from '@/components';
import { listCourses } from '@/apis/course';
import { adjustMybk, getMybkProgress, importMybk, reviewMybk } from '@/apis/planner';
import { getCurriculum, listCourseGroups, listCurriculumCourses } from '@/apis/curriculum';
import { getMyProfile, listMyCourses } from '@/apis/student';
import { useApiMutation, useApiQuery, useDebounce } from '@/hooks';
import { semesterLabel } from '@/utils/semester';
import {
    STUDENT_COURSE_STATUS,
    STUDENT_COURSE_STATUS_COLOR,
    STUDENT_COURSE_STATUS_LABEL,
    type CourseSummary,
    type MybkAdjustPayload,
    type MybkImportResult,
    type MybkProgress,
    type MybkProgressBlock,
    type MybkProgressCourse,
    type MybkProgressData,
    type MybkReview,
    type StudentCourseStatus,
} from '@/types';
import { toastMessage } from '@/utils/toast';
import { curriculumProgressData, recommendedSemesterOf } from './curriculum-progress';

const { Text } = Typography;

const MYBK_PROGRESS_KEY = ['mybk-progress'];

const KIND_LABEL: Record<string, string> = { BB: 'Bắt buộc', TC: 'Tự chọn', NGOAICTDT: 'Ngoài chương trình' };
const STATUS_LABEL: Record<string, string> = {
    'completed': 'Đã hoàn thành', 'not-started': 'Chưa học', 'in-progress': 'Đang học', 'failed': 'Rớt',
};
const LEVEL_TYPE = { error: 'error', warning: 'warning', info: 'info' } as const;

/** yyyy-mm-dd -> dd/mm/yyyy như myBK ghi. */
const viDate = (iso: string | null) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '—');
const dash = (v: string | null | undefined) => v ?? '—';

/* ------------------------------ Hiện nội dung file ------------------------------ */

/**
 * Trạng thái trên web của từng mã môn (bảng `student_courses`) và phần đang sửa ở chế độ Hiệu chỉnh.
 * `ids`: các môn web đổi cùng lúc (dòng CCGDTC của file = PE1003 + PE1005).
 */
export type WebStatusView = {
    /** `false`: chưa nhập file myBK, bảng dựng từ chương trình đã chọn (30/11); ẩn cột và nhãn chỉ có nghĩa với file. */
    fromFile: boolean;
    byCode: Map<string, { course_id: string; ids: string[]; status: StudentCourseStatus }>;
    editing: boolean;
    draft: Map<string, StudentCourseStatus>; // course_id -> trạng thái mới
    setStatus: (courseIds: string[], status: StudentCourseStatus) => void;
    remove: (courseId: string) => void;
    /** Ghi chú riêng của sinh viên theo id môn (đã lưu ở student_courses + đang sửa). */
    notes: Map<string, string>;
    setNote: (courseId: string, note: string) => void;
    /** T46: khối của chương trình để chọn, khối sinh viên đã chọn theo mã môn, và hàm chọn (null = mặc định). */
    blocks: BlockPicker;
};

type BlockPicker = {
    fromFile: boolean;
    groups: { id: string; name: string }[];
    /** id môn -> id khối ("required" = khối Bắt buộc). */
    choices: Map<string, string>;
    choose: (courseId: string, groupId: string | null) => void;
};

const DEFAULT_BLOCK = '__default__';
/** Khối Bắt buộc do backend suy ra (không có dòng trong course_groups), id cố định như backend `REQUIRED_BLOCK`. */
const REQUIRED_BLOCK = { id: 'required', name: 'Bắt buộc' };

/**
 * Ô "Tính vào khối" (T46, 22/11). Người duyệt: thông tin là của sinh viên nên sinh viên sửa được khối của mọi môn
 * (đã học, đang học, chưa học, trong hay ngoài CTĐT); web chỉ nhắc là có thể khác cách tính của myBK.
 */
const BlockCell = ({ code, courseId, defaultLabel, editing, picker }: {
    code: string; courseId: string; defaultLabel: string; editing: boolean; picker: BlockPicker;
}) => {
    const groups = [REQUIRED_BLOCK, ...picker.groups];
    const nameOf = (id: string) => groups.find(g => g.id === id)?.name ?? 'Khối không còn trong chương trình';
    const chosen = picker.choices.get(courseId);
    // Tên khối myBK (vd "Toán") khác tên khối database, nên mọi lựa chọn riêng đều nhắc (thay nhãn "Bạn chọn" cũ).
    const source = picker.fromFile ? 'myBK' : 'chương trình';
    const note = chosen === undefined ? null
        : picker.fromFile ? <Tag color="warning">Có thể khác cách tính của myBK</Tag> : <Tag>Bạn chọn</Tag>;
    if (!editing) return <Space size={4} wrap><Text>{chosen ? nameOf(chosen) : defaultLabel}</Text>{note}</Space>;
    return (
        <Space orientation="vertical" size={2} style={{ width: '100%' }}>
            <Select
                size="small" style={{ width: '100%' }} value={chosen ?? DEFAULT_BLOCK} showSearch optionFilterProp="label"
                aria-label={`Khối của ${code}`}
                options={[{ value: DEFAULT_BLOCK, label: `Theo ${source}: ${defaultLabel}` }, ...groups.map(g => ({ value: g.id, label: g.name }))]}
                onChange={(value: string) => picker.choose(courseId, value === DEFAULT_BLOCK ? null : value)}
            />
            {note}
        </Space>
    );
};

const STATUS_OPTIONS = Object.values(STUDENT_COURSE_STATUS).map(value => ({ value, label: STUDENT_COURSE_STATUS_LABEL[value] }));
const fileStatus = (passed: boolean): StudentCourseStatus => (passed ? 'completed' : 'not-started');

/** GDTC: người duyệt 21/11 không hiện mã (CCGDTC, PE1003, PE1005), chỉ nói Giáo dục thể chất đạt hay chưa. */
const GDTC_FILE_CODE = 'CCGDTC';
const GDTC_WEB_CODES = ['PE1003', 'PE1005'];

/**
 * Hộp xác nhận cho thao tác ảnh hưởng nhiều môn (điền theo kế hoạch, cả khối), lúc Lưu và lúc bỏ thay đổi.
 * 30/11: thao tác từng môn không hỏi nữa; mọi thay đổi hiện ở "Thay đổi chưa lưu" và lưu cùng lúc.
 */
const confirmThen = (title: string, action: () => void) => {
    Modal.confirm({ title, okText: 'OK', cancelText: 'Hủy', onOk: action });
};
/** Mã môn là thẻ `<a>` tới trang chi tiết `/courses/:code` (bỏ tab Chương trình 28/11). */
const courseLink = (code: string) => <Link to={`/courses/${encodeURIComponent(code)}`}>{code}</Link>;
const rowLabel = (row: MybkProgressCourse) => (row.code === GDTC_FILE_CODE ? 'Giáo dục thể chất' : row.code);

/**
 * Ô ghi chú ở chế độ Hiệu chỉnh: gõ xong (rời ô hoặc Enter) thì vào danh sách "Thay đổi chưa lưu".
 * Ghi chú là của riêng sinh viên, chỉ ghi vào database khi bấm Lưu.
 */
const NoteInput = ({ label, value, onCommit }: { label: string; value: string; onCommit: (note: string) => void }) => {
    const [text, setText] = useState(value);
    const commit = () => {
        if (text.trim() !== value.trim()) onCommit(text.trim());
    };
    return (
        <Input.TextArea
            size="small" autoSize={{ minRows: 1, maxRows: 4 }} maxLength={500} placeholder="Ghi chú của bạn"
            aria-label={`Ghi chú ${label}`} value={text} onChange={e => setText(e.target.value)}
            onBlur={commit} onPressEnter={e => { e.preventDefault(); commit(); }}
        />
    );
};

/**
 * Cột bảng môn. Người duyệt 21/11: frontend **không hiện điểm** (điểm số, điểm chữ vẫn lưu trong JSON).
 * Có `web` thì thêm cột "Trên web": trạng thái đang lưu, nhãn "Khác file" khi khác ✓/-- của file; chế độ sửa là ô chọn.
 */
const courseColumns = (web?: WebStatusView, withCredits = true, blockLabel?: string): ColumnsType<MybkProgressCourse> => [
    {
        title: 'Mã môn học', dataIndex: 'code', key: 'code', width: 120,
        render: (code: string) => (code === GDTC_FILE_CODE ? '' : courseLink(code)),
    },
    {
        // Tên môn dài: cột rộng cố định, bảng cuộn ngang (scroll max-content) thay vì bóp tên xuống nhiều dòng.
        title: 'Tên môn học', dataIndex: 'name', key: 'name', width: 360,
        render: (name: string | null, row) => (row.code === GDTC_FILE_CODE ? 'Giáo dục thể chất' : dash(name)),
    },
    ...(withCredits ? [{ title: 'Tín chỉ', dataIndex: 'credits', key: 'credits', width: 72, align: 'center' as const }] : []),
    ...(web && !web.fromFile ? [] : [{
        title: 'Đạt (file)',
        dataIndex: 'passed',
        key: 'passed',
        width: 84,
        align: 'center',
        render: (passed: boolean, row) => {
            if (row.outside_file) return <Text type="secondary">—</Text>;
            return passed ? <LuCircleCheck color="#52c41a" aria-label="Đạt" /> : <Text type="secondary">--</Text>;
        },
    } as ColumnsType<MybkProgressCourse>[number]]),
    ...(web ? [{
        title: web.fromFile ? 'Trên web' : 'Trạng thái',
        key: 'web',
        width: 200,
        render: (_v: unknown, row: MybkProgressCourse) => {
            const entry = web.byCode.get(row.code);
            if (!entry) return <Text type="secondary">—</Text>;
            const shown = web.draft.get(entry.course_id) ?? entry.status;
            const differs = web.fromFile && !row.outside_file && shown !== fileStatus(row.passed);
            return (
                <Space size={4} wrap>
                    {web.editing
                        ? (
                            <Select<StudentCourseStatus>
                                size="small" style={{ width: 130 }} value={shown} options={STATUS_OPTIONS}
                                aria-label={`Trạng thái ${rowLabel(row)}`}
                                onChange={value => web.setStatus(entry.ids, value)}
                            />
                        )
                        : <Tag color={STUDENT_COURSE_STATUS_COLOR[shown]}>{STUDENT_COURSE_STATUS_LABEL[shown]}</Tag>}
                    {web.editing && shown !== entry.status && <Tag color="processing">Chưa lưu</Tag>}
                    {differs && <Tag color="warning">Khác file tiến độ</Tag>}
                    {web.editing && row.outside_file && (
                        <IOutLinedBtn size="small" danger onClick={() => web.remove(entry.course_id)}>
                            Xóa
                        </IOutLinedBtn>
                    )}
                </Space>
            );
        },
    }] : []),
    // T46: khối môn được tính; GDTC không tính tín chỉ nên không có ô.
    ...(web && blockLabel ? [{
        title: 'Tính vào khối',
        key: 'block',
        width: 260,
        render: (_v: unknown, row: MybkProgressCourse) => {
            const entry = web.byCode.get(row.code);
            // GDTC không tính tín chỉ; mã không có trong danh mục môn thì không có dòng để lưu.
            if (row.code === GDTC_FILE_CODE || !entry) return <Text type="secondary">—</Text>;
            return <BlockCell code={row.code} courseId={entry.course_id} defaultLabel={blockLabel} editing={web.editing} picker={web.blocks} />;
        },
    }] : []),
    {
        // Ghi chú riêng của sinh viên (22/11); ghi chú trong file myBK (nếu có) hiện chữ xám bên dưới.
        title: 'Ghi chú', key: 'note', width: web ? 240 : undefined,
        render: (_v: unknown, row: MybkProgressCourse) => {
            // Ghi chú lưu theo môn trên web (dòng Giáo dục thể chất = PE1003); mã ngoài danh mục thì không ghi được.
            const entry = web?.byCode.get(row.code);
            const own = (entry && web?.notes.get(entry.course_id)) ?? '';
            return (
                <Space orientation="vertical" size={2} style={{ width: '100%' }}>
                    {web?.editing && entry
                        ? <NoteInput key={own} label={rowLabel(row)} value={own} onCommit={note => web.setNote(entry.course_id, note)} />
                        : own && <Text style={{ whiteSpace: 'pre-wrap' }}>{own}</Text>}
                    {row.note && <Text type="secondary" style={{ fontSize: 12 }}>myBK: {row.note}</Text>}
                </Space>
            );
        },
    },
];

const blockLabel = (block: MybkProgressBlock) => {
    const done = block.earned_credits >= block.required_credits;
    return (
        <Space wrap>
            <Text strong>{block.name}</Text>
            <Text type={done ? 'success' : 'secondary'}>{block.earned_credits}/{block.required_credits}</Text>
            {done && <LuCircleCheck color="#52c41a" aria-label="Hoàn thành khối" />}
            <Tag>{KIND_LABEL[block.kind] ?? block.kind}</Tag>
        </Space>
    );
};

/**
 * Nội dung file (trừ điểm): thông tin sinh viên, từng khối, từng môn, điều kiện tốt nghiệp. Có `web` thì thêm cột
 * "Trên web" và (`extra`) khối "Môn trên web ngoài file"; `onlyUnpassed` lọc môn chưa đạt theo file.
 */
const MybkFileDetails = ({ data, importedAt, web, extra = [], onlyUnpassed = false, header, summary, blockExtra }: {
    data: MybkProgressData; importedAt?: string | null; web?: WebStatusView;
    extra?: MybkProgressCourse[]; onlyUnpassed?: boolean; header?: ReactNode;
    /** Thay phần thông tin sinh viên của file (chế độ theo chương trình). */
    summary?: ReactNode;
    /** Nút ở đầu từng khối (vd đánh dấu cả khối khi Hiệu chỉnh theo chương trình). */
    blockExtra?: (block: MybkProgressBlock) => ReactNode;
}) => {
    const s = data.student;
    const keep = (rows: MybkProgressCourse[]) => (onlyUnpassed ? rows.filter(r => !r.passed) : rows);
    const conditions = keep(data.graduation_conditions ?? []);
    const blocks = data.blocks.map(block => ({ ...block, courses: keep(block.courses) }))
        .filter(block => !onlyUnpassed || block.courses.length);
    return (
        <Space orientation="vertical" style={{ width: '100%' }} size="middle">
            {summary ?? <Descriptions size="small" column={{ xs: 1, md: 2 }} bordered>
                <Descriptions.Item label="Họ và tên">{dash(s?.full_name)}</Descriptions.Item>
                <Descriptions.Item label="Mã sinh viên">{dash(s?.student_number)}</Descriptions.Item>
                <Descriptions.Item label="Mã lớp">{dash(s?.class_code)}</Descriptions.Item>
                <Descriptions.Item label="Khoa">{dash(s?.faculty)}</Descriptions.Item>
                <Descriptions.Item label="Ngành">
                    {[data.specialization, data.official_program_code].filter(Boolean).join(' - ') || '—'}
                </Descriptions.Item>
                <Descriptions.Item label="Áp dụng từ năm">{dash(s?.applied_from_year)}</Descriptions.Item>
                <Descriptions.Item label="Số tín chỉ tích lũy">{data.total_earned}/{data.total_required}</Descriptions.Item>
                <Descriptions.Item label="Cập nhật cuối (myBK)">{viDate(data.updated_at)}</Descriptions.Item>
                {importedAt !== undefined && <Descriptions.Item label="Nhập vào web">{viDate(importedAt)}</Descriptions.Item>}
            </Descriptions>}
            {header}
            <Collapse
                size="small"
                items={[
                    ...blocks.map((block, index) => ({
                        key: `block-${index}`,
                        label: blockLabel(block),
                        extra: blockExtra?.(block),
                        children: (
                            <Table<MybkProgressCourse>
                                size="small" rowKey="code" pagination={false} scroll={{ x: 'max-content' }}
                                columns={courseColumns(web, true, block.name)} dataSource={block.courses}
                                locale={{ emptyText: 'Khối chọn môn bất kỳ: môn ngoài chương trình bạn học được tính vào đây.' }}
                            />
                        ),
                    })),
                    ...(conditions.length ? [{
                        key: 'conditions',
                        label: <Text strong>Điều kiện tốt nghiệp</Text>,
                        children: (
                            <Table<MybkProgressCourse>
                                size="small" rowKey="code" pagination={false} scroll={{ x: 'max-content' }}
                                columns={courseColumns(web, false)} dataSource={conditions}
                            />
                        ),
                    }] : []),
                    ...(extra.length ? [{
                        key: 'extra',
                        label: <Text strong>Môn ngoài chương trình đào tạo</Text>,
                        children: (
                            <Table<MybkProgressCourse>
                                size="small" rowKey="code" pagination={false} scroll={{ x: 'max-content' }}
                                columns={courseColumns(web, true, OUTSIDE_DEFAULT)} dataSource={extra}
                            />
                        ),
                    }] : []),
                ]}
            />
        </Space>
    );
};

/* ------------------------------ Hộp xác nhận (T32) ------------------------------ */

/**
 * Mã CTĐT myBK trong file là gốc: tài khoản luôn theo chương trình của file (người duyệt 21/11), không có ô chọn.
 * Mã nội bộ của web (vd CS-2023-KHMT) không hiện cho người dùng.
 */
const MybkReviewContent = ({ review }: { review: MybkReview }) => {
    const { program, conflicts, equivalents, status_changes: changes } = review;
    const matched = program.matched;
    const problems = conflicts.filter(c => c.level !== 'info');
    return (
        <Space orientation="vertical" style={{ width: '100%' }} size="middle">
            <Descriptions size="small" column={1} bordered title="Chương trình đào tạo">
                <Descriptions.Item label="Mã CTĐT (myBK)">{dash(program.official_program_code)}</Descriptions.Item>
                <Descriptions.Item label="Chương trình trên web">
                    {matched
                        ? `${matched.name} (khóa ${matched.cohort}, ${matched.total_credits ?? '?'} TC, ${matched.course_count} môn; phiên bản ${dash(matched.source_version)})`
                        : 'Không tìm thấy chương trình mang mã này'}
                </Descriptions.Item>
                <Descriptions.Item label="Tài khoản đang theo">
                    {program.profile ? dash(program.profile.source_code ?? program.profile.name) : 'Chưa có'}
                    {program.same_as_profile && <Tag color="success" style={{ marginLeft: 8 }}>Khớp file</Tag>}
                </Descriptions.Item>
            </Descriptions>

            {problems.length === 0 && <Alert type="success" showIcon title="Không thấy mâu thuẫn giữa file và chương trình trên web." />}
            {conflicts.map(c => (
                <Alert
                    key={c.id}
                    type={LEVEL_TYPE[c.level]}
                    showIcon
                    title={c.title}
                    description={c.codes?.length ? <Space wrap size={4}>{c.codes.map(code => <Tag key={code}>{code}</Tag>)}</Space> : undefined}
                />
            ))}

            {equivalents.map(eq => (
                <Alert
                    key={eq.file_code}
                    type="info"
                    showIcon
                    title={`Giáo dục thể chất: ${eq.passed ? 'Đạt' : 'Chưa đạt'}`}
                />
            ))}

            {review.has_previous_import ? (
                <Card size="small" title={`Trạng thái môn sẽ đổi khi xác nhận (${changes.length})`}>
                    {changes.length ? (
                        <Table
                            size="small" rowKey="code" pagination={false} dataSource={changes}
                            columns={[
                                { title: 'Mã', dataIndex: 'code', width: 110 },
                                { title: 'Tên môn', dataIndex: 'name' },
                                { title: 'Web đang ghi', dataIndex: 'web', width: 130, render: (v: string | null) => (v ? STATUS_LABEL[v] ?? v : 'Chưa khai') },
                                {
                                    title: 'Theo file', dataIndex: 'file', width: 170,
                                    render: (v: string | null) => (v === null
                                        ? <Text type="warning">Chưa học (file không có)</Text>
                                        : STATUS_LABEL[v] ?? v),
                                },
                            ]}
                        />
                    ) : <Text type="secondary">Không môn nào đổi trạng thái.</Text>}
                </Card>
            ) : (
                <Text>Lần đầu tải file: sẽ ghi trạng thái {changes.length} môn đúng như file.</Text>
            )}

            <Collapse
                size="small"
                items={[{ key: 'file', label: <Text strong>Toàn bộ thông tin đọc được từ file</Text>, children: <MybkFileDetails data={review.file} /> }]}
            />
        </Space>
    );
};

/** Hướng dẫn hai cách nhập (người duyệt 21/11): PDF phải lưu bằng "Lưu dưới dạng PDF", hoặc dán cả trang. */
const PdfGuide = () => (
    <ol style={{ paddingInlineStart: 20, margin: 0 }}>
        <li>Trên myBK mở <Text strong>Tiến độ hoàn thành chương trình đào tạo</Text>, bấm <Text strong>Cập nhật</Text> để lấy số mới nhất.</li>
        <li>Bấm <Text strong>In</Text>. Ở ô <Text strong>Máy in đích</Text> chọn <Text strong>Lưu dưới dạng PDF</Text>.</li>
        <li>Lưu file rồi chọn file đó ở đây.</li>
    </ol>
);

const PasteGuide = () => (
    <ol style={{ paddingInlineStart: 20, margin: 0 }}>
        <li>Trên máy tính, mở myBK trang <Text strong>Tiến độ hoàn thành chương trình đào tạo</Text>, bấm <Text strong>Cập nhật</Text>.</li>
        <li>Bấm <Text keyboard>Ctrl</Text>+<Text keyboard>A</Text> rồi <Text keyboard>Ctrl</Text>+<Text keyboard>C</Text>.</li>
        <li>Dán vào ô dưới (<Text keyboard>Ctrl</Text>+<Text keyboard>V</Text>) rồi bấm <Text strong>Đọc nội dung</Text>.</li>
        <li>
            <Text type="secondary">
                Dấu ✓ của myBK không copy được, nên web suy "đạt" từ điểm: 4–10, 12 (miễn) và 21 (đạt) là đạt; "--" là chưa đạt.
            </Text>
        </li>
    </ol>
);

/**
 * Nút "Nhập tiến độ từ myBK": chọn cách nhập (PDF hoặc dán nội dung trang) -> backend đọc và đối chiếu
 * (T32, không ghi) -> hộp xác nhận -> Xác nhận thì ghi tiến độ, trạng thái môn và chương trình theo mã CTĐT.
 * Nội dung dán được gửi thành file .txt qua cùng API (`format: 'text'`).
 */
export const MybkUploadButton = () => {
    const queryClient = useQueryClient();
    const inputRef = useRef<HTMLInputElement>(null);
    const [chooserOpen, setChooserOpen] = useState(false);
    const [pasted, setPasted] = useState('');
    const [pending, setPending] = useState<{ file: File; review: MybkReview } | null>(null);

    const review = useApiMutation<MybkReview, File>({
        mutationFn: reviewMybk,
        onSuccess: (result, file) => {
            setChooserOpen(false);
            setPasted('');
            setPending({ file, review: result });
        },
    });
    const upload = useApiMutation<MybkImportResult, { file: File; applyCurriculum: boolean }>({
        mutationFn: importMybk,
        onSuccess: (result) => {
            setPending(null);
            queryClient.setQueryData(MYBK_PROGRESS_KEY, { imported_at: result.imported_at, data: result.data });
            void queryClient.invalidateQueries({ queryKey: ['my-courses'] });
            void queryClient.invalidateQueries({ queryKey: ['student-courses'] });
            if (result.curriculum) void queryClient.invalidateQueries({ queryKey: ['my-profile'] });
            const curriculum = result.curriculum
                ? ` Tài khoản theo chương trình ${result.curriculum.source_code ?? result.curriculum.name}.` : '';
            toastMessage.success(`Đã lưu tiến độ từ file myBK, cập nhật trạng thái ${result.written_courses} môn.${curriculum}`);
        },
    });

    // Chương trình của file khác chương trình tài khoản đang theo (hoặc chưa có) thì đặt theo file.
    const willApply = !!pending?.review.program.matched && !pending.review.program.same_as_profile;

    return (
        <>
            <IOutLinedBtn icon={<LuUpload />} onClick={() => setChooserOpen(true)}>
                Nhập tiến độ từ myBK
            </IOutLinedBtn>
            <input
                ref={inputRef}
                type="file"
                accept=".pdf"
                hidden
                onChange={(event) => {
                    const file = event.target.files?.[0];
                    event.target.value = '';
                    if (file) review.mutate(file);
                }}
            />
            <Modal
                open={chooserOpen}
                title="Nhập tiến độ từ myBK"
                width={720}
                footer={null}
                onCancel={() => setChooserOpen(false)}
            >
                <Tabs
                    items={[
                        {
                            key: 'pdf',
                            label: <Space size={6}><LuFileText />Tải file PDF</Space>,
                            children: (
                                <Space orientation="vertical" style={{ width: '100%' }} size="middle">
                                    <PdfGuide />
                                    <ISolidBtn icon={<LuUpload />} loading={review.isPending} onClick={() => inputRef.current?.click()}>
                                        Chọn file PDF
                                    </ISolidBtn>
                                </Space>
                            ),
                        },
                        {
                            key: 'paste',
                            label: <Space size={6}><LuClipboardPaste />Dán nội dung trang</Space>,
                            children: (
                                <Space orientation="vertical" style={{ width: '100%' }} size="middle">
                                    <PasteGuide />
                                    <Input.TextArea
                                        rows={10}
                                        value={pasted}
                                        onChange={event => setPasted(event.target.value)}
                                        placeholder="Dán toàn bộ nội dung trang Tiến độ hoàn thành CTĐT vào đây"
                                        aria-label="Nội dung trang Tiến độ hoàn thành CTĐT"
                                    />
                                    <ISolidBtn
                                        loading={review.isPending}
                                        disabled={!pasted.trim()}
                                        onClick={() => review.mutate(new File([pasted], 'mybk-tien-do.txt', { type: 'text/plain' }))}
                                    >
                                        Đọc nội dung
                                    </ISolidBtn>
                                </Space>
                            ),
                        },
                    ]}
                />
            </Modal>
            <Modal
                open={!!pending}
                title="Kiểm tra tiến độ trước khi lưu"
                width={960}
                okText="Xác nhận và lưu"
                cancelText="Hủy"
                okButtonProps={{ disabled: !pending?.review.can_confirm, loading: upload.isPending }}
                onCancel={() => setPending(null)}
                onOk={() => pending && upload.mutate({ file: pending.file, applyCurriculum: willApply })}
            >
                {pending && <MybkReviewContent review={pending.review} />}
            </Modal>
        </>
    );
};

/** Các kỳ từ năm áp dụng tới 7 năm sau (kỳ 1, 2, hè), để chọn học kỳ hiện tại. */
const semesterOptions = (fromYear: number) => Array.from({ length: 8 }, (_, i) => fromYear + i)
    .flatMap(year => [1, 2, 3].map(term => `${String(year % 100).padStart(2, '0')}${term}`))
    .map(code => ({ value: code, label: semesterLabel(code) }));

/**
 * Ô thêm môn Đang học (30/11): chọn liên tiếp nhiều môn, ô không đóng sau mỗi lần chọn. Môn của chương trình tìm ngay
 * trên trang; gõ từ 2 ký tự thì tìm thêm trong cả danh mục môn. Môn đang học hoặc đã hoàn thành không hiện.
 * Chọn là vào bản nháp (danh sách Đang học và "Thay đổi chưa lưu"), bấm Lưu mới ghi.
 */
const InProgressPicker = ({ curriculum, exclude, onPick }: {
    curriculum: CourseSummary[];
    exclude: Set<string>;
    onPick: (course: CourseSummary) => void;
}) => {
    const [search, setSearch] = useState('');
    const keyword = useDebounce(search, 300).trim();
    const remote = useApiQuery(['courses-pick', keyword], () => listCourses({ page: 1, take: 20, search: keyword }), {
        enabled: keyword.length >= 2,
    });
    const norm = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toLowerCase();
    const term = norm(search.trim());
    const local = curriculum.filter(c => !exclude.has(c.id) && (!term || norm(`${c.code} ${c.name}`).includes(term)))
        .sort((a, b) => a.code.localeCompare(b.code)).slice(0, 50);
    const inCurriculum = new Set(curriculum.map(c => c.id));
    const others = (remote.data?.items ?? []).filter(c => !inCurriculum.has(c.id) && !exclude.has(c.id));
    const byId = new Map<string, CourseSummary>([...local, ...others].map(c => [c.id, c]));
    const option = (c: CourseSummary) => ({ value: c.id, label: `${c.code} · ${c.name} (${c.credits} TC)` });
    return (
        <Select<string[]>
            mode="multiple" value={[]} showSearch searchValue={search} onSearch={setSearch} filterOption={false}
            style={{ minWidth: 380, flex: 1 }} placeholder="+ Thêm môn đang học (gõ mã hoặc tên, chọn được nhiều môn)"
            loading={remote.isFetching} aria-label="Thêm môn đang học"
            notFoundContent={term ? 'Không có môn khớp' : 'Không còn môn nào để thêm'}
            options={[
                ...(local.length ? [{ label: 'Trong chương trình', options: local.map(option) }] : []),
                ...(others.length ? [{ label: 'Môn khác trong danh mục', options: others.map(option) }] : []),
            ]}
            onSelect={(id: string) => { const course = byId.get(id); if (course) onPick(course); }}
        />
    );
};

/** Khối mặc định của môn ngoài CTĐT: tự chọn tự do (như myBK và `normalize.py`). */
const OUTSIDE_DEFAULT = 'Tự chọn tự do (ngoài CTĐT)';

type InProgressRow = { id: string; code: string; name: string; credits: number; outside: boolean };

/**
 * T46 (22/11): danh sách môn Đang học của kỳ này, kèm khối môn được tính vào (cùng ô chọn khối với bảng các khối).
 */
const InProgressList = ({ rows, fileBlockOf, editing, picker, isNew, onRemove }: {
    rows: InProgressRow[];
    fileBlockOf: Map<string, string>;
    editing: boolean;
    picker: BlockPicker;
    /** Môn vừa đưa vào Đang học, chưa lưu. */
    isNew: (courseId: string) => boolean;
    onRemove: (courseId: string) => void;
}) => (
    <Table<InProgressRow>
        size="small" rowKey="id" pagination={false} scroll={{ x: 'max-content' }} dataSource={rows}
        locale={{ emptyText: editing ? 'Chưa có môn đang học. Thêm ở ô phía trên.' : 'Chưa có môn đang học. Bấm Hiệu chỉnh để thêm.' }}
        columns={[
            { title: 'Mã môn', dataIndex: 'code', width: 100, render: (code: string) => courseLink(code) },
            {
                title: 'Tên môn', dataIndex: 'name', width: 360,
                render: (name: string, row) => (
                    <Space size={4} wrap>
                        {name}
                        {row.outside && <Tag>Ngoài CTĐT</Tag>}
                        {isNew(row.id) && <Tag color="processing">Mới, chưa lưu</Tag>}
                    </Space>
                ),
            },
            { title: 'TC', dataIndex: 'credits', width: 56, align: 'center' },
            {
                title: 'Tính vào khối', key: 'block', width: 300,
                render: (_v, row) => (
                    <BlockCell
                        code={row.code} courseId={row.id} editing={editing} picker={picker}
                        defaultLabel={row.outside ? OUTSIDE_DEFAULT : fileBlockOf.get(row.code) ?? 'Theo chương trình'}
                    />
                ),
            },
            ...(editing ? [{
                title: '', key: 'remove', width: 80,
                render: (_v: unknown, row: InProgressRow) => (
                    <Button size="small" type="text" danger icon={<LuX />} onClick={() => onRemove(row.id)}>Bỏ</Button>
                ),
            }] : []),
        ]}
    />
);

/**
 * Hiện lại trang "Tiến độ hoàn thành CTĐT" (T29) cạnh trạng thái đang lưu trên web, và nút **Hiệu chỉnh** (21/11):
 * sửa trạng thái mọi môn, thêm môn, khai học kỳ hiện tại (môn Đang học là môn của kỳ đó). Lưu thì ghi database
 * (`PUT mybk/adjustments`); nội dung file giữ nguyên, dòng khác file có nhãn "Khác file".
 */
export const MybkProgressCard = () => {
    const queryClient = useQueryClient();
    const query = useApiQuery(MYBK_PROGRESS_KEY, getMybkProgress);
    const statusesQuery = useApiQuery(['student-courses'], listMyCourses);
    const profileQuery = useApiQuery(['my-profile'], getMyProfile);
    const curriculumId = profileQuery.data?.curriculum_id ?? undefined;
    const groupsQuery = useApiQuery(['curriculum-groups', curriculumId], () => listCourseGroups(curriculumId!), {
        enabled: Boolean(curriculumId),
    });
    // Chưa nhập file myBK: dựng bảng từ chương trình đã chọn ở Hồ sơ (30/11).
    const needCurriculum = Boolean(curriculumId) && query.isFetched && !query.data?.data;
    const curriculumQuery = useApiQuery(['curriculum', curriculumId], () => getCurriculum(curriculumId!), { enabled: needCurriculum });
    const [editing, setEditing] = useState(false);
    const curriculumCoursesQuery = useApiQuery(['curriculum', curriculumId, 'courses'], () => listCurriculumCourses(curriculumId!), {
        enabled: needCurriculum || (editing && Boolean(curriculumId)),
    });
    const fileData = query.data?.data ?? null;
    const fromFile = Boolean(fileData);
    const curriculumData = useMemo(() => (fileData || !curriculumQuery.data || !curriculumCoursesQuery.data || !groupsQuery.data
        ? null
        : curriculumProgressData(curriculumQuery.data, curriculumCoursesQuery.data, groupsQuery.data, statusesQuery.data ?? [])),
    [fileData, curriculumQuery.data, curriculumCoursesQuery.data, groupsQuery.data, statusesQuery.data]);
    const data = fileData ?? curriculumData;
    /** Môn của chương trình (chế độ theo chương trình), để môn chưa khai cũng sửa được trạng thái. */
    const curriculumCourses = useMemo(() => (fromFile ? [] : curriculumCoursesQuery.data ?? []), [fromFile, curriculumCoursesQuery.data]);

    const [draft, setDraft] = useState<Map<string, StudentCourseStatus>>(new Map());
    const [added, setAdded] = useState<CourseSummary[]>([]);
    const [semester, setSemester] = useState<string>();
    const [onlyUnpassed, setOnlyUnpassed] = useState(false);

    const [removed, setRemoved] = useState<Set<string>>(new Set()); // course_id sẽ xóa khi Lưu
    const [noteDraft, setNoteDraft] = useState<Map<string, string>>(new Map()); // id môn -> ghi chú mới ('' = xóa)
    const [blockDraft, setBlockDraft] = useState<Map<string, string | null>>(new Map()); // id môn -> id khối (null = mặc định)
    // Ghi chú và khối chọn đọc từ student_courses (nguồn duy nhất), cộng phần đang sửa.
    const blockChoices = useMemo(() => {
        const map = new Map<string, string>();
        for (const sc of statusesQuery.data ?? []) {
            const chosen = sc.counted_as_required ? 'required' : sc.counted_group_id;
            if (chosen) map.set(sc.course_id, chosen);
        }
        blockDraft.forEach((id, courseId) => (id ? map.set(courseId, id) : map.delete(courseId)));
        return map;
    }, [statusesQuery.data, blockDraft]);
    const notes = useMemo(() => {
        const map = new Map<string, string>();
        for (const sc of statusesQuery.data ?? []) if (sc.note) map.set(sc.course_id, sc.note);
        noteDraft.forEach((note, courseId) => (note ? map.set(courseId, note) : map.delete(courseId)));
        return map;
    }, [statusesQuery.data, noteDraft]);

    const saved = useMemo(() => (statusesQuery.data ?? []).filter(sc => !removed.has(sc.course_id)), [statusesQuery.data, removed]);
    const byCode = useMemo(() => {
        const map = new Map(saved.map(sc => [sc.course.code, { course_id: sc.course_id, ids: [sc.course_id], status: sc.status }]));
        // Môn vừa thêm (chưa lưu) mặc định Đang học.
        added.forEach(c => { if (!map.has(c.code)) map.set(c.code, { course_id: c.id, ids: [c.id], status: 'in-progress' }); });
        // Theo chương trình: môn chưa khai là Chưa học, vẫn chọn trạng thái được.
        curriculumCourses.forEach(it => {
            if (!map.has(it.course.code) && !removed.has(it.course_id)) {
                map.set(it.course.code, { course_id: it.course_id, ids: [it.course_id], status: 'not-started' });
            }
        });
        // Dòng CCGDTC của file = PE1003 + PE1005 trên web (đổi cùng lúc, không hiện mã).
        const pe = GDTC_WEB_CODES.map(code => map.get(code)).filter((e): e is NonNullable<typeof e> => !!e);
        if (pe.length) map.set(GDTC_FILE_CODE, { course_id: pe[0].course_id, ids: pe.map(e => e.course_id), status: pe[0].status });
        return map;
    }, [saved, added, curriculumCourses, removed]);

    const fileCodes = useMemo(() => new Set([
        ...(data?.blocks ?? []).flatMap(b => b.courses.map(c => c.code)),
        ...(data?.graduation_conditions ?? []).map(c => c.code),
    ]), [data]);
    /** Môn có trên web nhưng file không có (thêm tay), trừ PE1003/PE1005 (đã hiện ở dòng Giáo dục thể chất). */
    const extra = useMemo<MybkProgressCourse[]>(() => {
        const courses = new Map(saved.map(sc => [sc.course.code, sc.course] as const));
        added.forEach(c => courses.set(c.code, c));
        return [...courses.values()].filter(c => !fileCodes.has(c.code) && !GDTC_WEB_CODES.includes(c.code))
            .sort((a, b) => a.code.localeCompare(b.code))
            .map(c => ({ code: c.code, name: c.name, credits: c.credits, passed: false, outside_file: true }));
    }, [saved, added, fileCodes]);

    // Đếm Đang học trên các môn thật (không tính dòng gộp GDTC).
    // Môn của chương trình chưa có dòng trên web cũng có thể nằm trong bản nháp (vd vừa đưa vào Đang học).
    const programRows = curriculumCoursesQuery.data ?? [];
    const credits = new Map(programRows.map(it => [it.course_id, it.course.credits]));
    saved.forEach(sc => credits.set(sc.course_id, sc.course.credits));
    added.forEach(c => credits.set(c.id, c.credits));
    const courseIds = new Set([...saved.map(sc => sc.course_id), ...added.map(c => c.id), ...draft.keys()]);
    const statusById = new Map<string, StudentCourseStatus>(saved.map(sc => [sc.course_id, sc.status]));
    added.forEach(c => { if (!statusById.has(c.id)) statusById.set(c.id, 'in-progress'); });
    const inProgress = [...courseIds].filter(id => (draft.get(id) ?? statusById.get(id)) === 'in-progress');
    const inProgressCredits = inProgress.reduce((sum, id) => sum + (credits.get(id) ?? 0), 0);
    // T46: danh sách môn Đang học (mã, tên, TC, khối) để sinh viên nhìn lại kỳ này đã chọn những môn nào.
    const courseById = new Map<string, CourseSummary>(programRows.map(it => [it.course_id, it.course]));
    saved.forEach(sc => courseById.set(sc.course_id, sc.course));
    added.forEach(c => courseById.set(c.id, c));
    const fileBlockOf = new Map((data?.blocks ?? []).flatMap(b => b.courses.map(c => [c.code, b.name] as const)));
    const inProgressRows: InProgressRow[] = inProgress
        .map(id => courseById.get(id))
        .filter((c): c is CourseSummary => !!c)
        .map(c => ({ id: c.id, code: c.code, name: c.name, credits: c.credits, outside: !fileCodes.has(c.code) && !GDTC_WEB_CODES.includes(c.code) }))
        .sort((a, b) => a.code.localeCompare(b.code));
    // Chỉ khối gốc (khối chuyên ngành thu hẹp khối gốc, không cộng tín chỉ riêng).
    const blockGroups = (groupsQuery.data ?? []).filter(g => !g.parent_group_id).map(g => ({ id: g.id, name: g.name }));
    const currentSemester = semester ?? query.data?.current_semester ?? '';
    const isSummer = currentSemester.endsWith('3');
    const loadWarning = inProgressCredits > (isSummer ? 12 : 25)
        ? `nhiều hơn mức tối đa ${isSummer ? 12 : 25} TC`
        : !isSummer && inProgressCredits > 0 && inProgressCredits < 11 ? 'ít hơn mức tối thiểu 11 TC' : null;

    const reset = () => {
        setEditing(false); setDraft(new Map()); setAdded([]); setRemoved(new Set()); setSemester(undefined); setOnlyUnpassed(false);
        setNoteDraft(new Map()); setBlockDraft(new Map());
    };
    const save = useApiMutation<MybkProgress & { written_courses: number; removed_courses: number }, MybkAdjustPayload>({
        mutationFn: adjustMybk,
        onSuccess: (result) => {
            queryClient.setQueryData(MYBK_PROGRESS_KEY, result);
            void queryClient.invalidateQueries({ queryKey: ['student-courses'] });
            void queryClient.invalidateQueries({ queryKey: ['my-courses'] });
            reset();
            const removedText = result.removed_courses ? `, xóa ${result.removed_courses} môn` : '';
            toastMessage.success(`Đã lưu hiệu chỉnh: ${result.written_courses} môn${removedText}; học kỳ hiện tại ${semesterLabel(result.current_semester)}.`);
        },
    });
    const submit = () => {
        const items = [...draft].filter(([id]) => !removed.has(id)).map(([course_id, status]) => ({ course_id, status }));
        // Môn vừa thêm mà không đổi trạng thái: ghi với trạng thái mặc định Đang học.
        added.forEach(c => {
            if (!draft.has(c.id) && !removed.has(c.id) && !(statusesQuery.data ?? []).some(sc => sc.course_id === c.id)) {
                items.push({ course_id: c.id, status: 'in-progress' });
            }
        });
        const savedIds = new Set((statusesQuery.data ?? []).map(sc => sc.course_id));
        save.mutate({
            items,
            ...(semester ? { current_semester: semester } : {}),
            ...(removed.size ? { remove_course_ids: [...removed].filter(id => savedIds.has(id)) } : {}),
            ...(noteDraft.size ? { notes: [...noteDraft].map(([course_id, note]) => ({ course_id, note })) } : {}),
            ...(blockDraft.size ? { block_choices: [...blockDraft].map(([course_id, group_id]) => ({ course_id, group_id })) } : {}),
        });
    };

    /* ----------------------------- Bản nháp Hiệu chỉnh ----------------------------- */
    const savedById = new Map((statusesQuery.data ?? []).map(sc => [sc.course_id, sc]));
    const programCourses = useMemo(() => (curriculumCoursesQuery.data ?? []).map(it => it.course), [curriculumCoursesQuery.data]);
    const programById = new Map(programCourses.map(c => [c.id, c]));
    const courseOf = (id: string) => savedById.get(id)?.course ?? added.find(c => c.id === id) ?? programById.get(id);
    const nameOf = (id: string) => { const c = courseOf(id); return c ? `${c.code} · ${c.name}` : 'Môn'; };
    const isAdded = (id: string) => added.some(c => c.id === id);
    const dropDraft = (id: string) => setDraft(prev => { const next = new Map(prev); next.delete(id); return next; });
    const effectiveStatus = (id: string): StudentCourseStatus | undefined => draft.get(id) ?? statusById.get(id);

    /** Đưa một môn vào Đang học (bản nháp). Môn chưa có dòng trên web thì thêm mới. */
    const addInProgress = (course: CourseSummary) => {
        const entry = byCode.get(course.code);
        if (entry) setDraft(prev => { const next = new Map(prev); entry.ids.forEach(id => next.set(id, 'in-progress')); return next; });
        else setAdded(prev => (prev.some(c => c.id === course.id) ? prev : [...prev, course]));
        setRemoved(prev => { const next = new Set(prev); next.delete(course.id); return next; });
    };
    /** Bỏ một môn khỏi Đang học: môn vừa thêm thì bỏ hẳn; môn đã lưu Đang học thì về Chưa học; còn lại trả về như đã lưu. */
    const removeInProgress = (id: string) => {
        if (isAdded(id) && !savedById.has(id)) { setAdded(prev => prev.filter(c => c.id !== id)); dropDraft(id); return; }
        if (savedById.get(id)?.status === 'in-progress') setDraft(prev => new Map(prev).set(id, 'not-started'));
        else dropDraft(id);
    };
    const pickerExclude = new Set([...byCode.values(), ...programCourses.map(c => ({ course_id: c.id }))]
        .map(e => e.course_id)
        .filter(id => { const st = effectiveStatus(id); return st === 'in-progress' || st === 'completed'; }));

    /** Mọi thay đổi chưa lưu, mỗi dòng hoàn tác riêng được. */
    const S = STUDENT_COURSE_STATUS_LABEL;
    const blockName = (id: string | null) => (id === null ? 'theo chương trình'
        : id === 'required' ? 'Bắt buộc' : blockGroups.find(g => g.id === id)?.name ?? 'khối khác');
    const pending: { key: string; label: string; undo: () => void }[] = [];
    if (semester && semester !== query.data?.current_semester) {
        pending.push({ key: 'semester', label: `Học kỳ hiện tại → ${semesterLabel(semester)}`, undo: () => setSemester(undefined) });
    }
    for (const c of added) {
        if (draft.has(c.id) || removed.has(c.id) || savedById.has(c.id)) continue;
        pending.push({ key: `add-${c.id}`, label: `${c.code} · ${c.name}: thêm, Đang học`, undo: () => setAdded(prev => prev.filter(x => x.id !== c.id)) });
    }
    for (const [id, status] of draft) {
        if (removed.has(id)) continue;
        const before = savedById.get(id)?.status ?? (isAdded(id) ? undefined : 'not-started');
        if (before === status) continue;
        pending.push({
            key: `status-${id}`,
            label: before ? `${nameOf(id)}: ${S[before]} → ${S[status]}` : `${nameOf(id)}: thêm, ${S[status]}`,
            undo: () => { dropDraft(id); if (!savedById.has(id)) setAdded(prev => prev.filter(x => x.id !== id)); },
        });
    }
    for (const id of removed) {
        if (!savedById.has(id)) continue;
        pending.push({ key: `remove-${id}`, label: `Xóa ${nameOf(id)} khỏi tiến độ`,
            undo: () => setRemoved(prev => { const next = new Set(prev); next.delete(id); return next; }) });
    }
    for (const [id, note] of noteDraft) {
        if ((savedById.get(id)?.note ?? '').trim() === note.trim()) continue;
        pending.push({ key: `note-${id}`, label: note ? `${nameOf(id)}: ghi chú "${note.length > 40 ? `${note.slice(0, 40)}…` : note}"` : `${nameOf(id)}: xóa ghi chú`,
            undo: () => setNoteDraft(prev => { const next = new Map(prev); next.delete(id); return next; }) });
    }
    for (const [id, group] of blockDraft) {
        const sc = savedById.get(id);
        const before = sc?.counted_as_required ? 'required' : sc?.counted_group_id ?? null;
        if (before === group) continue;
        pending.push({ key: `block-${id}`, label: `${nameOf(id)}: tính vào khối ${blockName(group)}`,
            undo: () => setBlockDraft(prev => { const next = new Map(prev); next.delete(id); return next; }) });
    }
    const confirmSave = () => Modal.confirm({
        title: `Lưu ${pending.length} thay đổi?`,
        content: (
            <ul style={{ paddingInlineStart: 18, margin: 0 }}>
                {pending.slice(0, 12).map(p => <li key={p.key}>{p.label}</li>)}
                {pending.length > 12 && <li>và {pending.length - 12} thay đổi khác</li>}
            </ul>
        ),
        okText: 'Lưu', cancelText: 'Xem lại', onOk: submit,
    });
    const cancelEditing = () => (pending.length ? confirmThen(`Bỏ ${pending.length} thay đổi chưa lưu?`, reset) : reset());

    const web: WebStatusView = {
        fromFile, byCode, editing, draft,
        setStatus: (courseIds, status) => setDraft((prev) => {
            const next = new Map(prev);
            courseIds.forEach(id => next.set(id, status));
            return next;
        }),
        remove: (courseId) => {
            setRemoved(prev => new Set(prev).add(courseId));
            setAdded(prev => prev.filter(c => c.id !== courseId));
        },
        notes,
        setNote: (courseId, note) => setNoteDraft(prev => new Map(prev).set(courseId, note)),
        blocks: {
            fromFile,
            groups: blockGroups,
            choices: blockChoices,
            choose: (courseId, groupId) => setBlockDraft(prev => new Map(prev).set(courseId, groupId)),
        },
    };
    const fromYear = Number(data?.student?.applied_from_year) || curriculumQuery.data?.cohort || new Date().getFullYear() - 4;

    /**
     * Theo chương trình: điền nhanh trạng thái các môn chưa khai theo kỳ khuyến nghị của chương trình
     * (trước học kỳ hiện tại = Đã hoàn thành, đúng kỳ hiện tại = Đang học). Chỉ vào bản nháp, bấm Lưu mới ghi.
     */
    const fillByPlan = () => {
        const cohort = curriculumQuery.data?.cohort ?? 0;
        const savedIds = new Set(saved.map(sc => sc.course_id));
        // Thứ tự kỳ: kỳ hè (xx3) nằm sau kỳ 2 cùng năm học.
        const order = (code: string) => Number(code.slice(0, 2)) * 3 + Number(code.slice(2));
        const now = currentSemester ? order(currentSemester) : Infinity;
        const done: string[] = [];
        const doing: string[] = [];
        for (const it of curriculumCourses) {
            if (savedIds.has(it.course_id) || draft.has(it.course_id)) continue;
            const sem = recommendedSemesterOf(cohort, it.recommended_year, it.recommended_term);
            if (!sem) continue;
            if (order(sem) < now) done.push(it.course_id);
            else if (order(sem) === now) doing.push(it.course_id);
        }
        if (!done.length && !doing.length) {
            toastMessage.info('Không còn môn chưa khai nào có kỳ khuyến nghị trước hoặc đúng học kỳ hiện tại.');
            return;
        }
        confirmThen(
            `Điền theo kế hoạch đào tạo: ${done.length} môn Đã hoàn thành, ${doing.length} môn Đang học? (vào danh sách chưa lưu)`,
            () => setDraft(prev => {
                const next = new Map(prev);
                done.forEach(id => next.set(id, 'completed'));
                doing.forEach(id => next.set(id, 'in-progress'));
                return next;
            }),
        );
    };
    const markBlock = (block: MybkProgressBlock) => {
        const ids = block.courses.map(c => byCode.get(c.code)?.course_id).filter((id): id is string => !!id);
        if (!ids.length) return null;
        return (
            <Button size="small" onClick={(e) => {
                e.stopPropagation();
                confirmThen(`Đánh dấu cả ${ids.length} môn của khối "${block.name}" là Đã hoàn thành?`, () => web.setStatus(ids, 'completed'));
            }}>
                Cả khối đã hoàn thành
            </Button>
        );
    };

    const loadingCurriculum = needCurriculum && (curriculumQuery.isLoading || curriculumCoursesQuery.isLoading || groupsQuery.isLoading);
    if (!query.isLoading && !data && !loadingCurriculum) {
        return (
            <Card>
                <EmptyState
                    title="Chưa có tiến độ học tập"
                    description={'Chọn chương trình đào tạo ở trang Hồ sơ để web hiện các môn của chương trình rồi tự khai trạng thái, '
                        + 'hoặc lấy từ trang "Tiến độ hoàn thành CTĐT" của myBK (lưu thành PDF, hoặc copy cả trang rồi dán vào).'}
                    action={(
                        <Space wrap>
                            <Link to="/profile"><ISolidBtn>Chọn chương trình ở Hồ sơ</ISolidBtn></Link>
                            <MybkUploadButton />
                        </Space>
                    )}
                />
            </Card>
        );
    }

    const pendingCard = editing && (
        <Card
            size="small" type="inner" title={`Thay đổi chưa lưu (${pending.length})`}
            extra={pending.length > 1 && <Button size="small" type="link" onClick={() => confirmThen(`Bỏ ${pending.length} thay đổi chưa lưu?`, () => {
                setDraft(new Map()); setAdded([]); setRemoved(new Set()); setSemester(undefined); setNoteDraft(new Map()); setBlockDraft(new Map());
            })}>Bỏ hết</Button>}
        >
            {pending.length === 0
                ? <Text type="secondary">Chưa có thay đổi. Thêm môn đang học ở ô trên, hoặc đổi trạng thái, khối, ghi chú trong các bảng bên dưới.</Text>
                : (
                    <div style={{ maxHeight: 240, overflowY: 'auto' }}>
                        {pending.map(p => (
                            <div key={p.key} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '3px 0', borderBottom: '1px dashed var(--border-soft)' }}>
                                <Text style={{ flex: 1, fontSize: 13 }}>{p.label}</Text>
                                <Button size="small" type="text" icon={<LuUndo2 />} aria-label={`Hoàn tác: ${p.label}`} onClick={p.undo} />
                            </div>
                        ))}
                    </div>
                )}
        </Card>
    );

    const header = (
        <Card size="small" style={{ background: editing ? 'var(--brand-soft)' : undefined }}>
            <Space orientation="vertical" size="middle" style={{ width: '100%' }}>
                <Space wrap size="middle" style={{ width: '100%', justifyContent: 'space-between' }}>
                    <Space wrap size="middle">
                        <Space size={6}>
                            <Text>Học kỳ hiện tại:</Text>
                            {editing
                                ? (
                                    <Select
                                        size="small" style={{ width: 220 }} value={currentSemester}
                                        options={semesterOptions(fromYear)} aria-label="Học kỳ hiện tại"
                                        onChange={value => setSemester(value)}
                                    />
                                )
                                : <Text strong>{currentSemester ? semesterLabel(currentSemester) : '—'}</Text>}
                            {!editing && query.data?.current_semester_source === 'auto' && <Tag>tự tính theo ngày</Tag>}
                        </Space>
                        <Space size={6}>
                            <Text>Đang học:</Text>
                            <Text strong>{inProgress.length} môn, {inProgressCredits} TC</Text>
                            {loadWarning && <Tag color="warning">{loadWarning}</Tag>}
                        </Space>
                    </Space>
                    {editing
                        ? (
                            <Space wrap>
                                <IOutLinedBtn onClick={cancelEditing}>Hủy</IOutLinedBtn>
                                <ISolidBtn loading={save.isPending} disabled={pending.length === 0} onClick={confirmSave}>
                                    {pending.length ? `Lưu ${pending.length} thay đổi` : 'Lưu'}
                                </ISolidBtn>
                            </Space>
                        )
                        : <IOutLinedBtn icon={<LuPencil />} onClick={() => setEditing(true)}>Hiệu chỉnh</IOutLinedBtn>}
                </Space>

                {editing && (
                    <Space wrap style={{ width: '100%' }}>
                        <InProgressPicker curriculum={programCourses} exclude={pickerExclude} onPick={addInProgress} />
                        {!fromFile && (
                            <IOutLinedBtn icon={<LuListChecks />} onClick={fillByPlan}>Điền theo kế hoạch đào tạo</IOutLinedBtn>
                        )}
                        <Space size={6}><Switch size="small" checked={onlyUnpassed} onChange={setOnlyUnpassed} />Chỉ môn chưa đạt</Space>
                    </Space>
                )}

                <div>
                    <Text strong>Môn đang học kỳ này ({inProgressRows.length} môn, {inProgressCredits} TC) và khối được tính</Text>
                    <div style={{ marginTop: 8 }}>
                        <InProgressList
                            rows={inProgressRows} fileBlockOf={fileBlockOf} editing={editing} picker={web.blocks}
                            isNew={id => savedById.get(id)?.status !== 'in-progress'} onRemove={removeInProgress}
                        />
                    </div>
                </div>

                {pendingCard}
                {editing && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        Thay đổi nằm ở bản nháp cho tới khi bấm Lưu. Trong các bảng bên dưới còn đổi được trạng thái, khối được tính
                        và ghi chú của mọi môn; khối bạn chọn riêng được bộ giải dùng khi xếp lộ trình.
                    </Text>
                )}
            </Space>
        </Card>
    );

    const curriculum = curriculumQuery.data;
    const summary = !fromFile && data ? (
        <Space orientation="vertical" style={{ width: '100%' }}>
            <Alert
                type="info"
                showIcon
                title="Bảng dựng từ chương trình đào tạo bạn chọn ở Hồ sơ (chưa nhập myBK)"
                description={'Bấm Hiệu chỉnh để khai môn đã học, đang học (có nút "Điền theo kế hoạch đào tạo" để điền nhanh). '
                    + 'Nhập tiến độ từ myBK bất cứ lúc nào để lấy trạng thái chính xác.'}
            />
            <Descriptions size="small" column={{ xs: 1, md: 2 }} bordered>
                <Descriptions.Item label="Chương trình">
                    {curriculum ? `${curriculum.source_code ?? curriculum.code} · ${curriculum.name}` : '—'}
                </Descriptions.Item>
                <Descriptions.Item label="Khóa">{curriculum?.cohort ?? '—'}</Descriptions.Item>
                <Descriptions.Item label="Số tín chỉ tích lũy">{data.total_earned}/{data.total_required}</Descriptions.Item>
                <Descriptions.Item label="Đổi chương trình"><Link to="/profile">Ở trang Hồ sơ</Link></Descriptions.Item>
            </Descriptions>
        </Space>
    ) : undefined;

    return (
        <Card
            title={fromFile ? 'Tiến độ hoàn thành CTĐT (theo myBK)' : 'Tiến độ theo chương trình đào tạo'}
            loading={query.isLoading || statusesQuery.isLoading || loadingCurriculum}
        >
            {data && (
                <MybkFileDetails
                    data={data} importedAt={fromFile ? query.data?.imported_at ?? null : undefined} web={web} extra={extra}
                    onlyUnpassed={editing && onlyUnpassed} header={header} summary={summary}
                    blockExtra={!fromFile && editing ? markBlock : undefined}
                />
            )}
        </Card>
    );
};
