import { Card, Collapse, Space, Tag, Typography } from 'antd';
import type { EngineReport } from '@/types';

const { Text } = Typography;

/** Tên các mục tiêu của bộ giải ASP (Planner/asp/README.md). */
const OBJECTIVE_LABEL: Record<string, string> = {
    ST: 'Lệch số TC bạn muốn',
    S11: 'Lệch mức TC tham khảo của kỳ',
    R1: 'Thay đổi so với lộ trình trước',
    S1: 'Số kỳ (kể cả hè) đến kỳ cuối',
    S6: 'Khuyến nghị bị phá',
    S4: 'Số môn muốn học chưa xếp được',
    S7: 'Kỳ hè lệch 6–9 TC',
    S2: 'TC học thừa',
    S8: 'Kỳ chính lệch 15–18 TC',
    S5: 'Kỳ nặng nhất (TC)',
    S10: 'TC học ở kỳ hè',
    OH: 'Môn xếp vào loại kỳ chưa từng mở',
    RT: 'Học lại môn rớt (càng nhỏ càng sớm)',
    FEE: 'Học phí',
    LO: 'Môn cấp 1–2 (càng nhỏ càng sớm)',
};

interface EngineReportCardProps {
    report: EngineReport;
}

/** Thông tin thêm chỉ bộ giải Clingo (ASP) trả về: GPA, điều kiện tốt nghiệp, chuyên ngành, giá trị mục tiêu. */
const EngineReportCard = ({ report }: EngineReportCardProps) => {
    const gpa10 = report.gpa.score_10;
    const gpa4 = report.gpa.gpa_4;

    return (
        <Card title="Thông tin thêm từ bộ giải Clingo (ASP)">
            <Space orientation="vertical" size={16} style={{ width: '100%' }}>
                <Space orientation="vertical" size={4}>
                    <Text strong>GPA (từ điểm trong file tiến độ myBK)</Text>
                    {gpa10 === undefined && gpa4 === undefined ? (
                        <Text type="secondary">Chưa có điểm: tải file PDF tiến độ myBK ở trang Môn học (file Excel không có điểm).</Text>
                    ) : (
                        <Space wrap>
                            {gpa10 !== undefined && <Tag>Hệ 10: {gpa10.toFixed(2)}</Tag>}
                            {gpa4 !== undefined && <Tag>Hệ 4: {gpa4.toFixed(2)}</Tag>}
                            {report.gpa_required_avg !== undefined && !report.gpa_already_satisfied && (
                                <Tag color="blue">Trung bình cần đạt ở các môn còn lại (hệ 4): {report.gpa_required_avg.toFixed(2)}</Tag>
                            )}
                            {report.gpa_already_satisfied && <Tag color="green">Đã đủ GPA tốt nghiệp</Tag>}
                            {report.gpa_requirement_impossible && <Tag color="red">Không thể đạt GPA tốt nghiệp với các môn còn lại</Tag>}
                        </Space>
                    )}
                </Space>

                <Space orientation="vertical" size={4}>
                    <Text strong>Điều kiện tốt nghiệp ngoài môn học</Text>
                    {report.graduation_blocked.length === 0 && report.external_pending.length === 0
                        && report.external_missed.length === 0 ? (
                            <Text type="secondary">Không có điều kiện nào đang thiếu theo dữ liệu hiện có.</Text>
                        ) : (
                            <Space wrap>
                                {report.graduation_blocked.map(r => <Tag key={r} color="red">Chưa đạt: {r}</Tag>)}
                                {report.external_missed.map(m => (
                                    <Tag key={`${m.requirement}-${m.year}`} color="red">
                                        Trễ hạn năm {m.year}: {m.requirement}
                                    </Tag>
                                ))}
                                {report.external_pending.map(m => (
                                    <Tag key={`${m.requirement}-${m.year}`} color="orange">
                                        Cần thêm {m.missing} trước hết năm {m.year}: {m.requirement}
                                    </Tag>
                                ))}
                            </Space>
                        )}
                </Space>

                {report.majors.length > 0 && (
                    <Space orientation="vertical" size={4}>
                        <Text strong>Chuyên ngành (số TC của chuyên ngành có trong bảng điểm và lộ trình)</Text>
                        <Space wrap>
                            {report.majors.map(m => (
                                <Tag key={m.code} color={m.earned ? 'green' : undefined}>{m.code}: {m.credits} TC{m.earned ? ' · đủ' : ''}</Tag>
                            ))}
                        </Space>
                    </Space>
                )}

                <Collapse
                    items={[{
                        key: 'objective',
                        label: 'Giá trị các mục tiêu (theo thứ tự ưu tiên)',
                        children: (
                            <Space orientation="vertical" size={2}>
                                {report.objective.filter(item => item.level !== 'taste').map(o => (
                                    <Text key={o.level}>@{o.priority} {OBJECTIVE_LABEL[o.level] ?? o.level}: {o.value}</Text>
                                ))}
                                {report.ground_and_solve_ms !== undefined && (
                                    <Text type="secondary">Grounding và giải: {report.ground_and_solve_ms} ms</Text>
                                )}
                            </Space>
                        ),
                    }]}
                />
            </Space>
        </Card>
    );
};

export default EngineReportCard;
