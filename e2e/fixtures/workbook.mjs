// Builds a synthetic myBK "Tiến độ học tập" workbook (.xlsx) with the columns the Backend reads.
import ExcelJS from 'exceljs';

export const MYBK_HEADERS = [
    'Stt', 'Mã sinh viên', 'Mã lớp', 'Mã học kỳ', 'Số TC CTĐT', 'Số TCTL', 'Khối kiến thức',
    'BB/TC', 'Số TC Y/c', 'Số MH Y/c', 'Số TC Đạt', 'Số MH Đạt', 'Mã môn học', 'Tên môn học',
    'Số tín chỉ', 'Điểm số', 'Điểm chữ', 'Điểm đạt', 'Xét TCTD', 'Cập nhật cuối', 'Ghi chú',
];

/** Synthetic results: two passed courses and one failed course of the E2E curriculum. */
export const RESULTS = [
    { code: 'EZ1001', name: 'Synthetic Foundations 1', credits: 3, score: '8.5', letter: 'A', passed: '1', semester: '251' },
    { code: 'EZ1002', name: 'Synthetic Foundations 2', credits: 3, score: '7', letter: 'B', passed: '1', semester: '252' },
    { code: 'EZ2001', name: 'Synthetic Core 1', credits: 3, score: '3.5', letter: 'F', passed: '0', semester: '252' },
];

export async function buildWorkbook(results = RESULTS) {
    const workbook = new ExcelJS.Workbook();
    const sheet = workbook.addWorksheet('Tiến độ học tập');
    sheet.addRow(MYBK_HEADERS);
    results.forEach((r, index) => {
        const row = {
            Stt: index + 1, 'Mã sinh viên': 'E2E0001', 'Mã lớp': 'E2E', 'Mã học kỳ': r.semester, 'Số TC CTĐT': 24,
            'Khối kiến thức': '(1) COSONGANH', 'BB/TC': 'BB', 'Mã môn học': r.code, 'Tên môn học': r.name,
            'Số tín chỉ': r.credits, 'Điểm số': r.score, 'Điểm chữ': r.letter, 'Điểm đạt': r.passed,
        };
        sheet.addRow(MYBK_HEADERS.map(header => row[header] ?? ''));
    });
    return Buffer.from(await workbook.xlsx.writeBuffer());
}
