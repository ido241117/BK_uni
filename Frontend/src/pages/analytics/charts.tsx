import { Bar, Column } from '@ant-design/plots';
import { useChartTheme } from '@/pages/courses/components/chart-theme';
import type { AnalyticsResult } from '@/types';

/*
 * Biểu đồ trang Phân tích. Dùng chung theme và bảng màu với `pages/courses/components/charts.tsx`
 * (đã kiểm tra mù màu). Cặp "Đã đạt" (xanh) / "Đang học" (cam = màu phân loại thứ 2) chạy
 * validate_palette của skill dataviz ngày 03/12: qua cả sáng và tối (ΔE CVD ≥ 24).
 */

type GradeRow = AnalyticsResult['grades'][number];

/** Phân bố điểm chữ: một chuỗi, cột theo thang A+ → F (thứ tự cố định, không sắp theo số lượng). */
export const GradeColumn = ({ rows }: { rows: GradeRow[] }) => {
    const chart = useChartTheme();
    return (
        <Column
            height={240}
            data={rows}
            xField="letter"
            yField="courses"
            theme={chart.theme}
            style={{ fill: chart.seriesColor('done'), maxWidth: 32, radiusTopLeft: 4, radiusTopRight: 4 }}
            axis={{ y: { title: false, tickCount: 4, grid: true, gridLineDash: [2, 4] }, x: { title: false } }}
            label={{ text: (d: GradeRow) => (d.courses ? String(d.courses) : ''), position: 'top', dy: -4, fontSize: 12 }}
            tooltip={{ title: 'letter', items: [
                (d: GradeRow) => ({ name: 'Số môn', value: d.courses }),
                (d: GradeRow) => ({ name: 'Tín chỉ', value: d.credits }),
            ] }}
        />
    );
};

type ProgressRow = { name: string; status: string; credits: number; note: string };
const PROGRESS_STATUS = ['Đã đạt', 'Đang học', 'Chưa học'];

export interface ProgressItem {
    /** Nhãn trục (duy nhất trong biểu đồ). */
    label: string;
    completed: number;
    in_progress: number;
    /** Số TC yêu cầu; null = không rõ (chỉ vẽ phần đã/đang học). */
    required: number | null;
    /** Dòng thêm trong tooltip (vd các môn đã học). */
    note?: string;
}

/**
 * Tiến độ so với yêu cầu: mỗi dòng một thanh ngang Đã đạt / Đang học / Chưa học, dài bằng số TC yêu cầu.
 * Dùng cho kiểu môn và chuyên ngành. "Chưa học" dùng màu nền trung tính (không phải màu chuỗi dữ liệu).
 * Học vượt yêu cầu thì thanh dài quá mốc, tooltip ghi "vượt".
 */
export const ProgressStackBar = ({ rows }: { rows: ProgressItem[] }) => {
    const chart = useChartTheme();
    const data: ProgressRow[] = rows.flatMap((r) => {
        const taken = r.completed + r.in_progress;
        const over = r.required != null && taken > r.required ? ` · vượt ${taken - r.required} TC` : '';
        const note = `${taken}${r.required != null ? `/${r.required}` : ''} TC${over}${r.note ? ` · ${r.note}` : ''}`;
        return [
            { name: r.label, status: 'Đã đạt', credits: r.completed, note },
            { name: r.label, status: 'Đang học', credits: r.in_progress, note },
            { name: r.label, status: 'Chưa học', credits: Math.max(0, (r.required ?? 0) - taken), note },
        ];
    }).filter(r => r.credits > 0);
    return (
        <Bar
            height={Math.max(160, rows.length * 44 + 60)}
            data={data}
            xField="name"
            yField="credits"
            colorField="status"
            stack
            theme={chart.theme}
            scale={{
                x: { domain: rows.map(r => r.label) },
                color: { domain: PROGRESS_STATUS, range: [chart.seriesColor('done'), chart.categorical[1], chart.seriesColor('remaining')] },
            }}
            style={{ maxWidth: 22, radius: 4, inset: 1 }}
            axis={{ x: { title: false }, y: { title: false, tickCount: 4, grid: true, gridLineDash: [2, 4] } }}
            label={{
                text: (d: ProgressRow) => (d.status !== 'Chưa học' && d.credits >= 3 ? String(d.credits) : ''),
                position: 'inside', fontSize: 11, fill: '#fff',
            }}
            legend={{ color: { position: 'top', itemMarker: 'circle' } }}
            tooltip={{ title: 'name', items: [
                (d: ProgressRow) => ({ name: d.status, value: `${d.credits} TC` }),
                (d: ProgressRow) => ({ name: 'Tổng', value: d.note }),
            ] }}
        />
    );
};

/** Tín chỉ theo kiểu môn so với số TC chương trình yêu cầu cho từng kiểu. */
export const TypeProgressBar = ({ rows }: { rows: AnalyticsResult['by_type'] }) => (
    <ProgressStackBar rows={rows.map(r => ({ label: r.name, completed: r.completed, in_progress: r.in_progress, required: r.required }))} />
);

/** Tiến độ từng chuyên ngành tới số TC khối chuyên ngành yêu cầu; mục tiêu có dấu ★. */
export const SpecializationBar = ({ rows }: { rows: AnalyticsResult['specialization']['items'] }) => (
    <ProgressStackBar rows={rows.map(s => ({
        label: s.is_target ? `★ ${s.name}` : s.name,
        completed: s.completed,
        in_progress: s.in_progress,
        required: s.required_credits,
        note: s.taken.length ? s.taken.join(', ') : 'chưa học môn nào',
    }))} />
);
