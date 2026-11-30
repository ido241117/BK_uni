/**
 * Tách văn bản đề cương (đã qua converter của Scraper, có thể chứa `**đậm**`/`*nghiêng*`) thành khối để trình bày:
 * tiêu đề nhỏ, đoạn, mục danh sách (gạch đầu dòng hoặc đánh số). Quy tắc dựa trên quét 2.742 đề cương (30/11);
 * ưu tiên đẹp cho đa số, ca hiếm thì để là đoạn thường.
 */
export type OutlineBlock =
    | { kind: 'title'; text: string }
    | { kind: 'heading'; text: string }
    | { kind: 'para'; lines: string[] }
    | { kind: 'item'; level: number; marker: string | null; text: string };

/** Ký tự gạch đầu dòng gặp trong dữ liệu; `o` chỉ tính khi theo sau là khoảng trắng. */
const BULLET = /^([-–—●•▪◦*+·>➢➤✓✔■□◆◇❖o])\s+(\S.*)$/;
const LONE_BULLET = /^[-–—●•▪◦*+·>➢➤✓✔■□◆◇❖o]$/;
/** 1.  1.1  5.4.1.  1)  1/  (1)  (1).  a.  a)  I.  [1] */
const NUMBERED = /^((?:\d{1,2}\.){1,4}\d{0,2}|\d{1,2}[)/]|\(\d{1,2}\)\.?|[a-zđ][.)]|[IVX]{1,4}[.)]|\[\d{1,3}\])\s+(\S.*)$/;
const CHAPTER = /^(chương|chapter|phần|part|tuần|week|unit|lesson|bài|module|topic|chủ đề)\s*[\dIVX]+\b/i;
const WHOLE_BOLD = /^\*{2,3}[^*].*[^*]\*{2,3}:?$/;
const MAX_LEVEL = 2;

const isHeading = (line: string) => (
    (CHAPTER.test(line) && line.length <= 140)
    || WHOLE_BOLD.test(line)
    || (line.length <= 60 && line.endsWith(':') && !line.includes(': '))
);

/** Độ sâu của số "1.2.3" (1 = một cấp). */
const numberDepth = (marker: string) => (marker.match(/\d+/g)?.length ?? 1);

export const parseOutlineText = (text: string, options: { firstLineTitle?: boolean } = {}): OutlineBlock[] => {
    const blocks: OutlineBlock[] = [];
    const lines = text.split('\n').map(line => line.trim());
    // Cấp gạch đầu dòng theo thứ tự ký tự gặp trong danh sách đang mở (Word xuất mỗi cấp một ký tự).
    let bulletOrder: string[] = [];
    let underNumber = false;
    let pendingBullet: string | null = null;
    let para: string[] | null = null;

    const closeList = () => { bulletOrder = []; underNumber = false; };
    const pushItem = (char: string, body: string) => {
        if (!bulletOrder.includes(char)) bulletOrder.push(char);
        const level = Math.min(MAX_LEVEL, bulletOrder.indexOf(char) + (underNumber ? 1 : 0));
        blocks.push({ kind: 'item', level, marker: null, text: body });
        para = null;
    };

    const firstIndex = lines.findIndex(Boolean);
    const contentLines = lines.filter(Boolean).length;
    lines.forEach((line, index) => {
        if (!line) {
            para = null;
            return;
        }
        if (pendingBullet) {
            const char = pendingBullet;
            pendingBullet = null;
            if (!LONE_BULLET.test(line) && !BULLET.test(line) && !NUMBERED.test(line)) {
                pushItem(char, line);
                return;
            }
        }
        if (LONE_BULLET.test(line)) {
            pendingBullet = line;
            return;
        }
        if (options.firstLineTitle && index === firstIndex && contentLines > 1 && !BULLET.test(line) && !NUMBERED.test(line)) {
            blocks.push({ kind: 'title', text: line });
            return;
        }
        const bullet = BULLET.exec(line);
        if (bullet) {
            pushItem(bullet[1], bullet[2]);
            return;
        }
        const numbered = NUMBERED.exec(line);
        if (numbered) {
            const depth = /^\d/.test(numbered[1]) ? numberDepth(numbered[1]) : 1;
            blocks.push({ kind: 'item', level: Math.min(MAX_LEVEL, Math.max(0, depth - 2)), marker: numbered[1], text: numbered[2] });
            bulletOrder = [];
            underNumber = true;
            para = null;
            return;
        }
        if (isHeading(line)) {
            blocks.push({ kind: 'heading', text: line });
            closeList();
            para = null;
            return;
        }
        closeList();
        if (para) para.push(line);
        else {
            para = [line];
            blocks.push({ kind: 'para', lines: para });
        }
    });
    return blocks;
};

/** Bỏ gạch đầu dòng thừa ở đầu một dòng đơn (tên chuẩn đầu ra "- Identify ..."). */
export const stripLeadingBullet = (text: string) => text.replace(/^[-–—●•▪*+·]\s+/, '');
