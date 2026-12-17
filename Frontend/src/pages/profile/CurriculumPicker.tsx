import { memo, useCallback, useDeferredValue, useMemo, useState } from 'react';
import { Dropdown, Empty, Input, Modal, Table, Tooltip, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { LuGraduationCap, LuSearch } from 'react-icons/lu';
import { IOutLinedBtn, ISolidBtn } from '@/components';
import { saveMyProfile } from '@/apis/student';
import { useApiMutation } from '@/hooks';
import type { Curriculum, StudentProfile } from '@/types';
import { cohortsOfLabel, SCHOOL_PROGRAMS, type SchoolProgramRow } from './school-programs';

const { Text } = Typography;

/** `CS-2024-KHMT` (hoặc biến thể `MSE-2023-KTVL-VKH`) → khoá `CS/KHMT` + khóa 2024. */
const parseCode = (code: string) => {
    const [prefix, cohort, suffix] = code.split('-');
    return suffix ? { key: `${prefix}/${suffix}`, cohort: Number(cohort) } : null;
};

interface PickerRow extends SchoolProgramRow {
    index: number;
    /** Số dòng khoa này chiếm (chỉ dòng đầu của khoa > 0), để gộp ô "Khoa". */
    facultySpan: number;
}

const normalize = (text: string) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase();

/** Chuỗi tìm kiếm (khoa + ngành, bỏ dấu) của từng dòng, tính một lần. */
const SEARCH_KEYS = SCHOOL_PROGRAMS.map(row => normalize(`${row.faculty} ${row.major}`));

interface ChipProps {
    label: string;
    matches: Curriculum[];
    selectedId: string | null | undefined;
    onPick: (curriculum: Curriculum) => void;
}

/** Một khóa trong bảng: có dữ liệu thì bấm chọn được (nhiều bản thì mở danh sách), chưa có thì xám. */
const ProgramChip = memo(({ label, matches, selectedId, onPick }: ChipProps) => {
    if (!matches.length) {
        return (
            <Tooltip title="Sẽ hỗ trợ sau">
                <span className="program-chip" data-state="unavailable" tabIndex={0} aria-disabled="true" aria-label={`${label}: sẽ hỗ trợ sau`}>
                    {label}
                </span>
            </Tooltip>
        );
    }
    const selected = matches.some(item => item.id === selectedId);
    const state = selected ? 'selected' : 'available';
    if (matches.length === 1) {
        const [curriculum] = matches;
        return (
            <Tooltip title={`${curriculum.code} · ${curriculum.name}`}>
                <button type="button" className="program-chip" data-state={state} onClick={() => onPick(curriculum)}>
                    {label}
                </button>
            </Tooltip>
        );
    }
    return (
        <Dropdown
            trigger={['click']}
            menu={{
                selectedKeys: selectedId ? [selectedId] : [],
                items: matches.map(item => ({ key: item.id, label: `${item.code} · ${item.name}` })),
                onClick: ({ key }) => onPick(matches.find(item => item.id === key)!),
            }}
        >
            <button type="button" className="program-chip" data-state={state} aria-haspopup="menu">
                {label} ({matches.length})
            </button>
        </Dropdown>
    );
});
ProgramChip.displayName = 'ProgramChip';

/** Danh sách rỗng dùng chung, để chip "chưa có dữ liệu" nhận cùng một tham chiếu (memo không render lại). */
const NO_MATCHES: Curriculum[] = [];

interface CurriculumPickerProps {
    /** Chương trình đang lưu trong hồ sơ. */
    value: string | null;
    curricula: Curriculum[];
    loading?: boolean;
}

/**
 * Chọn chương trình đào tạo qua bảng CTĐT quen thuộc của trường: khoa → ngành → khóa.
 * Khóa đã có dữ liệu trong hệ thống thì tô màu, bấm để chọn; khóa chưa có thì xám ("Sẽ hỗ trợ sau").
 * Tự lưu: bấm chọn → nút "Lưu" trên modal → PATCH chỉ `curriculum_id`.
 * Không đi qua form Hồ sơ nên nút "Lưu thay đổi" của form không đụng tới chương trình.
 */
const CurriculumPicker = ({ value, curricula, loading }: CurriculumPickerProps) => {
    const queryClient = useQueryClient();
    const navigate = useNavigate();
    const [open, setOpen] = useState(false);
    const [search, setSearch] = useState('');
    /** Chương trình đang chọn trong modal, chưa lưu. */
    const [pending, setPending] = useState<string | null>(value);
    const selected = curricula.find(item => item.id === value) ?? null;
    const pendingCurriculum = curricula.find(item => item.id === pending) ?? null;

    const save = useApiMutation<StudentProfile, string>({
        mutationFn: curriculumId => saveMyProfile({ curriculum_id: curriculumId }),
        successMessage: 'Đã lưu chương trình đào tạo.',
        onSuccess: profile => {
            queryClient.setQueryData(['my-profile'], profile);
            setOpen(false);
            navigate('/courses#mybk-import');
        },
    });

    const openModal = () => {
        setPending(value);
        setSearch('');
        setOpen(true);
    };

    /** Chương trình trong database theo khoá `TIỀN_TỐ/HẬU_TỐ`. */
    const byProgram = useMemo(() => {
        const map = new Map<string, (Curriculum & { cohortYear: number })[]>();
        for (const item of curricula) {
            const parsed = parseCode(item.code);
            if (!parsed) continue;
            map.set(parsed.key, [...(map.get(parsed.key) ?? []), { ...item, cohortYear: parsed.cohort }]);
        }
        map.forEach(list => list.sort((a, b) => a.code.localeCompare(b.code)));
        return map;
    }, [curricula]);

    /** Chương trình khớp từng ô khóa (`dòng|nhãn`), tính sẵn một lần để mảng giữ nguyên tham chiếu giữa các lần render. */
    const matchesByCell = useMemo(() => {
        const map = new Map<string, Curriculum[]>();
        SCHOOL_PROGRAMS.forEach((row, index) => {
            if (!row.program) return;
            const list = byProgram.get(row.program) ?? [];
            for (const label of [...row.latest, ...row.previous]) {
                const cohorts = cohortsOfLabel(label);
                const found = list.filter(item => cohorts.includes(item.cohortYear));
                if (found.length) map.set(`${index}|${label}`, found);
            }
        });
        return map;
    }, [byProgram]);

    /** Chương trình có trong database nhưng bảng của trường không trỏ tới (vd khóa bảng không liệt kê). */
    const others = useMemo(() => {
        const reachable = new Set<string>();
        for (const row of SCHOOL_PROGRAMS) {
            if (!row.program) continue;
            const cohorts = [...row.latest, ...row.previous].flatMap(cohortsOfLabel);
            (byProgram.get(row.program) ?? []).forEach(item => { if (cohorts.includes(item.cohortYear)) reachable.add(item.id); });
        }
        return curricula.filter(item => !reachable.has(item.id)).sort((a, b) => a.code.localeCompare(b.code));
    }, [curricula, byProgram]);

    /**
     * Lọc bảng theo giá trị trì hoãn: ô input cập nhật ngay từng phím, còn việc render lại bảng
     * (hàng trăm chip) chạy ở độ ưu tiên thấp và bị bỏ dở nếu người dùng gõ tiếp, nên không còn giật.
     */
    const deferredSearch = useDeferredValue(search);

    const rows = useMemo<PickerRow[]>(() => {
        const needle = normalize(deferredSearch.trim());
        const filtered = SCHOOL_PROGRAMS
            .map((row, index) => ({ ...row, index }))
            .filter(row => !needle || SEARCH_KEYS[row.index].includes(needle));
        return filtered.map((row, position) => {
            const firstOfFaculty = position === 0 || filtered[position - 1].faculty !== row.faculty;
            let span = 0;
            if (firstOfFaculty) {
                span = 1;
                while (filtered[position + span]?.faculty === row.faculty) span += 1;
            }
            return { ...row, facultySpan: span };
        });
    }, [deferredSearch]);

    const pick = useCallback((curriculum: Curriculum) => setPending(curriculum.id), []);

    // Cột chỉ tạo lại khi dữ liệu hoặc lựa chọn đổi, không phải mỗi phím gõ.
    const columns = useMemo<ColumnsType<PickerRow>>(() => {
        const chips = (row: PickerRow, labels: string[]) => (labels.length ? (
            <div className="program-chip-list">
                {labels.map(label => (
                    <ProgramChip
                        key={label}
                        label={label}
                        matches={matchesByCell.get(`${row.index}|${label}`) ?? NO_MATCHES}
                        selectedId={pending}
                        onPick={pick}
                    />
                ))}
            </div>
        ) : <Text type="secondary">—</Text>);
        return [
            {
                title: 'Khoa',
                dataIndex: 'faculty',
                width: '16%',
                // Ô gộp nhiều dòng: tên khoa bám đầu ô và dính theo khi cuộn, để không lọt khỏi khung nhìn khi ô cao hơn màn hình.
                onCell: row => ({ rowSpan: row.facultySpan, className: 'program-faculty-cell' }),
                render: (faculty: string) => <Text strong className="program-faculty-label">{faculty}</Text>,
            },
            { title: 'Ngành', dataIndex: 'major', width: '24%' },
            {
                title: 'CTĐT/Kế hoạch giảng dạy mới nhất',
                key: 'latest',
                width: '17%',
                render: (_value, row) => chips(row, row.latest),
            },
            {
                title: 'Chương trình đào tạo các khóa',
                key: 'previous',
                render: (_value, row) => chips(row, row.previous),
            },
        ];
    }, [matchesByCell, pending, pick]);

    // Bảng memo theo kết quả lọc (giá trị trì hoãn) + lựa chọn: gõ phím chỉ render lại ô input.
    const table = useMemo(() => (
        <Table<PickerRow>
            rowKey="index"
            size="small"
            bordered
            pagination={false}
            columns={columns}
            dataSource={rows}
            className="table-wrap-text curriculum-picker-table"
            // Khung nhìn trừ tiêu đề + chân modal + lề (~220px) và hàng tiêu đề bảng 2 dòng (~70px).
            scroll={{ x: 820, y: 'calc(100dvh - 290px)' }}
            locale={{ emptyText: <Empty description="Không có ngành nào khớp từ khoá." /> }}
            summary={() => (others.length > 0 && !deferredSearch ? (
                <Table.Summary.Row>
                    <Table.Summary.Cell index={0} colSpan={columns.length}>
                        <Text strong>Chương trình khác đã có dữ liệu</Text>
                        <div className="program-chip-list" style={{ marginTop: 8 }}>
                            {others.map(item => (
                                <ProgramChip key={item.id} label={item.code} matches={[item]} selectedId={pending} onPick={pick} />
                            ))}
                        </div>
                    </Table.Summary.Cell>
                </Table.Summary.Row>
            ) : null)}
        />
    ), [columns, rows, others, deferredSearch, pending, pick]);

    return (
        <>
            <div className={`curriculum-picker-field${value ? '' : ' is-onboarding'}`}>
                <div style={{ minWidth: 0, flex: 1 }}>
                    {selected ? (
                        <>
                            <Text strong style={{ display: 'block' }} ellipsis>{selected.name}</Text>
                            <Text type="secondary" style={{ fontSize: 12 }}>{`${selected.code} · Khóa ${selected.cohort}`}</Text>
                        </>
                    ) : value ? (
                        <Text type="secondary">Chương trình không còn trong hệ thống</Text>
                    ) : (
                        <>
                            <Text strong>Bắt đầu bằng cách chọn ngành và khóa của bạn</Text>
                            <Text type="secondary" className="curriculum-picker-hint">
                                Sau khi lưu, bạn có thể nhập Excel myBK hoặc tự cập nhật tiến độ học tập.
                            </Text>
                        </>
                    )}
                </div>
                {/* Nút chính của trang Hồ sơ: nút đặc màu brand. */}
                <ISolidBtn icon={<LuGraduationCap />} loading={loading} onClick={openModal}>
                    {selected ? 'Đổi chương trình' : 'Chọn chương trình đào tạo'}
                </ISolidBtn>
            </div>

            <Modal
                open={open}
                onCancel={() => setOpen(false)}
                footer={(
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'flex-end' }}>
                        <Text type="secondary" style={{ marginRight: 'auto' }}>
                            {pendingCurriculum
                                ? `Đang chọn: ${pendingCurriculum.code} · ${pendingCurriculum.name}`
                                : 'Bấm một khóa có màu để chọn.'}
                        </Text>
                        <IOutLinedBtn onClick={() => setOpen(false)}>Hủy</IOutLinedBtn>
                        <ISolidBtn
                            disabled={!pending || pending === value}
                            loading={save.isPending && save.variables !== null}
                            onClick={() => pending && save.mutate(pending)}
                        >
                            Lưu và đến Môn học & kế hoạch
                        </ISolidBtn>
                    </div>
                )}
                width={1120}
                // Ô tìm kiếm + chú thích nằm chung hàng tiêu đề để dành chiều cao cho bảng (màn hình thấp / zoom lớn).
                title={(
                    <div className="curriculum-picker-title">
                        <span>Chọn chương trình đào tạo</span>
                        <Input
                            allowClear
                            autoFocus
                            prefix={<LuSearch />}
                            placeholder="Tìm theo khoa hoặc ngành (gõ không dấu được)"
                            aria-label="Tìm khoa hoặc ngành"
                            value={search}
                            onChange={event => setSearch(event.target.value)}
                            style={{ flex: '1 1 240px', maxWidth: 360, fontWeight: 'normal' }}
                        />
                        <span className="program-chip-legend" style={{ fontWeight: 'normal' }}>
                            <span className="program-chip" data-state="available">Khóa</span> đã có dữ liệu, bấm để chọn
                            <span className="program-chip" data-state="unavailable">Khóa</span> sẽ hỗ trợ sau
                        </span>
                    </div>
                )}
                destroyOnHidden
                // Luôn nằm gọn trong màn hình: căn giữa, chỉ thân bảng cuộn (một thanh cuộn duy nhất);
                // danh sách "chương trình khác" là dòng cuối bảng nên cuộn cùng các dòng.
                centered
            >
                {table}
            </Modal>
        </>
    );
};

export default CurriculumPicker;
