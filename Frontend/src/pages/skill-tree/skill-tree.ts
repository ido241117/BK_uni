import type { CourseGroup, CourseRelation, CourseRelationType, CurriculumCourse, StudentCourseStatus } from '@/types';

/*
 * Cây môn học (03/12): logic thuần (không React) để dựng và xếp đồ thị điều kiện của cả chương trình.
 *
 * Số liệu KHMT 2023 trên DB local 03/12: 96 môn, 37 quan hệ (21 khuyến nghị, 11 tiên quyết, 3 song hành,
 * 2 học trước), 40 môn có quan hệ, 9 cụm rời, sâu tối đa 5 bậc, 2 vòng (CO3335 ⇄ CO4029 song hành;
 * SP1037 ⇄ SP1039 khuyến nghị hai chiều). Vì thưa nên tự xếp là đủ, không cần thư viện đồ thị.
 *
 * Quy ước để cây không rối:
 *  - cột = kỳ khuyến nghị (HK1…); môn không có kỳ đặt sau môn điều kiện muộn nhất của nó,
 *    không có môn điều kiện thì lấy năm theo cấp độ trong mã môn (`levelColumn`);
 *  - mỗi cụm liên thông một dải ngang riêng, cụm lớn trên cùng;
 *  - môn không có quan hệ nào (sau khi lọc) không vẽ, liệt kê riêng;
 *  - cạnh thừa (A→C khi đã có A→B→C cùng loại chặn) ẩn được;
 *  - quan hệ hai chiều không phải song hành: giữ chiều theo kỳ khuyến nghị, đánh dấu để báo dữ liệu lạ.
 */

export const TYPE_ORDER: CourseRelationType[] = ['prerequisite', 'prior', 'corequisite', 'recommended'];

export type TreeStatus = StudentCourseStatus;
/** Trạng thái hiển thị: thêm "có thể học" / "chưa mở khóa" cho môn chưa học. */
export type TreeState = 'completed' | 'in-progress' | 'failed' | 'available' | 'locked';

export interface TreeNode {
    id: string;
    code: string;
    name: string;
    credits: number;
    /** Chỉ số kỳ khuyến nghị 1…n (năm, kỳ chính); null = chương trình không xếp kỳ. */
    semester: number | null;
    block: string;
    status: TreeStatus;
    state: TreeState;
    /** Môn điều kiện còn thiếu (đang khóa môn này), theo mã. */
    missing: string[];
}

export interface TreeEdge {
    /** Môn cần học trước. */
    from: string;
    /** Môn cần `from`. */
    to: string;
    type: CourseRelationType;
    /** Dữ liệu có chiều ngược lại cùng loại (không phải song hành): giữ một chiều, báo lạ. */
    conflict?: boolean;
    /**
     * Do `layoutTree` gán: cạnh nhảy qua nhiều cột đi qua các "điểm ảo" ở từng cột giữa
     * (đoạn ngang từ x1 tới x2 tại y), để không cắt ngang card và được tính khi giảm chỗ cắt.
     */
    waypoints?: { x1: number; x2: number; y: number }[];
}

/* ------------------------------------ Dựng đồ thị ------------------------------------ */

/** Kỳ khuyến nghị dạng chỉ số liên tục: năm 1 kỳ 1 = 1, năm 1 kỳ 2 = 2, năm 2 kỳ 1 = 3… (bỏ kỳ hè). */
export const semesterIndex = (year: number | null, term: number | null) =>
    (year && term && term <= 2 ? (year - 1) * 2 + term : null);

/**
 * Cột cho môn gốc không xếp kỳ: kỳ 1 của năm bằng cấp độ L trong mã `MMLXXX` (QĐ 285 PL1, tr.27), ví dụ CO3061 → năm 3
 * → HK5. Cấp 5 (sau đại học) coi như năm 4. Mã không khớp mẫu thì cột 1 như trước.
 */
const levelColumn = (code: string) => {
    const m = /^[A-Z]{2}(\d)\d{3}$/.exec(code);
    const level = m ? Number(m[1]) : 0;
    return level >= 1 ? (Math.min(level, 4) - 1) * 2 + 1 : 1;
};

/** Khối của môn: khối gốc liệt kê đầu tiên chứa môn (như trang Môn học), không thì "Bắt buộc". */
const blockOf = (groups: CourseGroup[]) => {
    const map = new Map<string, string>();
    for (const g of groups.filter(g => g.specialization_id === null)) {
        for (const m of g.members) if (!map.has(m.course_id)) map.set(m.course_id, g.name);
    }
    return (courseId: string) => map.get(courseId) ?? 'Bắt buộc';
};

/** Điều kiện có thỏa với trạng thái môn được yêu cầu không (QĐ 285: TQ phải đạt, HT đã học, SHT học cùng kỳ được). */
const satisfies = (type: CourseRelationType, status: TreeStatus | undefined) => {
    if (type === 'prerequisite') return status === 'completed';
    if (type === 'prior') return status === 'completed' || status === 'failed';
    return true; // song hành: học cùng kỳ được; khuyến nghị: không chặn
};

export interface BuildInput {
    courses: CurriculumCourse[];
    groups: CourseGroup[];
    relations: CourseRelation[];
    statuses: Map<string, TreeStatus>;
}

/** Toàn bộ môn và mọi cạnh (chưa lọc loại), kèm trạng thái mở khóa tính theo các quan hệ chặn. */
export const buildGraph = ({ courses, groups, relations, statuses }: BuildInput) => {
    const block = blockOf(groups);
    const byId = new Map(courses.map(c => [c.course_id, c]));
    const sem = new Map(courses.map(c => [c.course.code, semesterIndex(c.recommended_year, c.recommended_term)]));

    // Cạnh theo mã, bỏ trùng; quan hệ ngoài chương trình bỏ qua.
    const seen = new Set<string>();
    const edges: TreeEdge[] = [];
    for (const r of relations) {
        if (!byId.has(r.course_id) || !byId.has(r.related_course_id)) continue;
        const key = `${r.related_course_code}>${r.course_code}>${r.type}`;
        if (seen.has(key)) continue;
        seen.add(key);
        edges.push({ from: r.related_course_code, to: r.course_code, type: r.type });
    }
    // Hai chiều cùng loại (không phải song hành): giữ chiều đi từ kỳ sớm sang kỳ muộn, bỏ chiều kia.
    const reverse = (e: TreeEdge) => edges.find(o => o !== e && o.type === e.type && o.from === e.to && o.to === e.from);
    const dropped = new Set<TreeEdge>();
    for (const e of edges) {
        if (e.type === 'corequisite' || dropped.has(e)) continue;
        const back = reverse(e);
        if (!back || dropped.has(back)) continue;
        const forward = (sem.get(e.from) ?? 99) <= (sem.get(e.to) ?? 99) ? e : back;
        const other = forward === e ? back : e;
        forward.conflict = true;
        dropped.add(other);
    }
    // Song hành hai chiều: một cạnh là đủ, giữ chiều từ kỳ sớm sang kỳ muộn (để không vẽ lùi).
    for (const e of edges) {
        if (e.type !== 'corequisite' || dropped.has(e)) continue;
        const back = reverse(e);
        if (!back || dropped.has(back)) continue;
        dropped.add((sem.get(e.from) ?? 99) <= (sem.get(e.to) ?? 99) ? back : e);
    }
    const kept = edges.filter(e => !dropped.has(e));

    const statusOfCode = new Map(courses.map(c => [c.course.code, statuses.get(c.course_id) ?? 'not-started' as TreeStatus]));
    const nodes: TreeNode[] = courses.map(c => {
        const status = statusOfCode.get(c.course.code)!;
        const missing = kept.filter(e => e.to === c.course.code && !satisfies(e.type, statusOfCode.get(e.from)))
            .map(e => e.from);
        const state: TreeState = status === 'not-started' ? (missing.length ? 'locked' : 'available') : status;
        return {
            id: c.course_id, code: c.course.code, name: c.course.name, credits: c.course.credits,
            semester: semesterIndex(c.recommended_year, c.recommended_term), block: block(c.course_id),
            status, state, missing: [...new Set(missing)].sort(),
        };
    });
    return { nodes, edges: kept };
};

/* ------------------------------------ Lọc ------------------------------------ */

/** Thứ tự xét ẩn: cạnh yếu trước, để khi phải chọn thì giữ cạnh mạnh. */
const HIDE_ORDER: CourseRelationType[] = ['recommended', 'corequisite', 'prior', 'prerequisite'];

/**
 * "Ẩn cạnh thừa" (người dùng chốt 03/12): có chuỗi A → B → … → C thì ẩn cạnh tắt A → C, **bất kể loại quan hệ**
 * của cạnh tắt hay của các mắt xích; cây chỉ vẽ chuỗi. Chỉ ảnh hưởng hình vẽ: ngăn chi tiết vẫn liệt kê mọi điều
 * kiện, trạng thái khóa / mở khóa tính trên toàn bộ quan hệ (`buildGraph`).
 * - Chuỗi phải đi qua ít nhất một môn khác: hai cạnh song song cùng cặp môn (khác loại) không thay nhau.
 * - Ẩn lần lượt từng cạnh, chỉ dựa trên các cạnh còn lại, để hai cạnh không dựa vào nhau rồi cùng biến mất.
 */
export const withoutRedundant = (edges: TreeEdge[]) => {
    const hidden = new Set<TreeEdge>();
    const out = new Map<string, TreeEdge[]>();
    for (const e of edges) out.set(e.from, [...(out.get(e.from) ?? []), e]);
    const live = (code: string) => (out.get(code) ?? []).filter(e => !hidden.has(e));
    /** Đi được from → … → to qua ít nhất một môn trung gian, không dùng cạnh `skip`. */
    const viaOther = (from: string, to: string, skip: TreeEdge) => {
        const stack = live(from).filter(e => e !== skip && e.to !== to).map(e => e.to);
        const seen = new Set<string>([from]);
        while (stack.length) {
            const x = stack.pop()!;
            if (x === to) return true;
            if (seen.has(x)) continue;
            seen.add(x);
            stack.push(...live(x).map(e => e.to));
        }
        return false;
    };
    const order = [...edges].sort((a, b) => HIDE_ORDER.indexOf(a.type) - HIDE_ORDER.indexOf(b.type));
    for (const e of order) if (viaOther(e.from, e.to, e)) hidden.add(e);
    return edges.filter(e => !hidden.has(e));
};

/* ------------------------------------ Bố cục ------------------------------------ */

export const CARD_W = 184;
export const CARD_H = 74;
/** Khe tối thiểu giữa hai cột (khe thưa giữ đúng mức này). */
export const COL_GAP = 64;
/** Khe tối đa khi nới rộng. */
export const COL_GAP_MAX = 220;
/** Từ bao nhiêu cạnh đi qua một khe thì bắt đầu nới. */
export const GAP_EDGE_THRESHOLD = 4;
/** Mỗi cạnh vượt ngưỡng nới thêm bấy nhiêu px. */
export const GAP_PER_EDGE = 6;
/** Khe ít nhất bằng (độ lệch dọc lớn nhất của một cạnh trong khe) × hệ số này, để đường không quá dốc. */
export const GAP_PER_DY = 0.25;
export const ROW_GAP = 12;
/** Khoảng dọc giữa hai môn song hành nằm kề nhau (đoạn nối trên – dưới). */
export const COREQ_GAP = 28;
export const BAND_GAP = 36;
export const HEADER_H = 32;
/** Chiều cao chỗ dành cho một điểm ảo trong cột (cạnh đi ngang qua). */
export const DUMMY_H = 14;
/** Số lượt quét xuôi/ngược khi giảm chỗ cắt (giữ lượt tốt nhất). */
const SWEEPS = 24;
/** Số vòng tối đa đổi chỗ hai mục kề nhau. */
const TRANSPOSE_ROUNDS = 8;

export interface PlacedNode extends TreeNode {
    column: number;
    /** Cột không lấy từ kỳ khuyến nghị mà suy ra từ môn điều kiện. */
    inferred: boolean;
    x: number;
    y: number;
    band: number;
}

export interface TreeLayout {
    nodes: PlacedNode[];
    edges: TreeEdge[];
    /** Nhãn từng cột (HK1…, hoặc "Sau HKn" với cột suy ra). */
    columns: { index: number; label: string; x: number }[];
    bands: { index: number; y: number; height: number; size: number }[];
    width: number;
    height: number;
    isolated: TreeNode[];
}

/**
 * Chế độ chuỗi điều kiện (03/12, theo góp ý người dùng): môn gốc (không cần môn nào trước) mặc định dồn về bậc 1,
 * nên môn gốc chỉ mở khóa một môn ở bậc 3 phải kéo cạnh băng qua cột giữa. Đẩy môn gốc sang phải, sát trước
 * môn sớm nhất nó mở khóa (cột = min(cột môn sau) − 1).
 * Chỉ đẩy môn gốc: không có cạnh vào nên chỉ làm cạnh ngắn lại. Môn giữa chuỗi đẩy đi thì cạnh dài chỉ đổi phía.
 * Bỏ qua môn có quan hệ song hành (phải cùng cột với môn kia).
 */
const pullRootsRight = (nodes: TreeNode[], edges: TreeEdge[], column: Map<string, number>) => {
    for (const n of nodes) {
        const touching = edges.filter(e => e.from === n.code || e.to === n.code);
        if (touching.some(e => e.type === 'corequisite' || e.to === n.code)) continue;
        const next = touching.map(e => column.get(e.to)!);
        if (!next.length) continue;
        const target = Math.min(...next) - 1;
        if (target > column.get(n.code)!) column.set(n.code, target);
    }
};

export interface LayoutOptions {
    /**
     * true (mặc định): cột = kỳ khuyến nghị, trả lời "học kỳ nào".
     * false: bỏ ghim kỳ, cột = bậc trong chuỗi điều kiện (môn không có điều kiện ở bậc 1). Đo trên 132 chương trình
     * (03/12): hẹp gần một nửa, cạnh dài qua > 1 cột giảm ~70%, nhưng số chỗ cắt nhau không giảm (+12…21%).
     */
    pinSemester?: boolean;
}

/**
 * Xếp cây: chỉ môn có ít nhất một cạnh trong `edges`. Cột = kỳ khuyến nghị (hoặc bậc, xem `LayoutOptions`);
 * môn không kỳ = sau môn điều kiện muộn nhất (song hành: cùng cột). Mỗi cụm liên thông một dải; trong dải,
 * thứ tự theo Sugiyama: điểm ảo cho cạnh dài, trung bình vị trí y của láng giềng qua nhiều lượt quét (giữ lượt ít
 * chỗ cắt nhất), rồi đổi chỗ hai mục kề nhau nếu giảm chỗ cắt.
 */
export const layoutTree = (all: TreeNode[], edges: TreeEdge[], { pinSemester = true }: LayoutOptions = {}): TreeLayout => {
    const touched = new Set(edges.flatMap(e => [e.from, e.to]));
    const nodes = all.filter(n => touched.has(n.code));
    const isolated = all.filter(n => !touched.has(n.code));
    const byCode = new Map(nodes.map(n => [n.code, n]));

    // Cột.
    const column = new Map<string, number>();
    const inferred = new Set<string>();
    const incoming = (code: string) => edges.filter(e => e.to === code);
    const colOf = (code: string, path: Set<string>): number => {
        if (column.has(code)) return column.get(code)!;
        const n = byCode.get(code)!;
        if (pinSemester && n.semester) { column.set(code, n.semester); return n.semester; }
        if (path.has(code)) return 1;
        path.add(code);
        const preds = incoming(code);
        // Môn không kỳ, không môn điều kiện: không có mốc, nên lấy kỳ 1 của năm theo cấp độ trong mã (chỉ khi ghim kỳ).
        let col = pinSemester && !preds.length ? levelColumn(code) : 1;
        for (const e of preds) {
            const c = colOf(e.from, path);
            col = Math.max(col, e.type === 'corequisite' ? c : c + 1);
        }
        path.delete(code);
        column.set(code, col);
        if (pinSemester) inferred.add(code); // bỏ ghim thì mọi cột đều suy ra, không đánh dấu riêng
        return col;
    };
    nodes.forEach(n => colOf(n.code, new Set()));
    if (!pinSemester) pullRootsRight(nodes, edges, column);

    // Cụm liên thông, lớn trước.
    const adj = new Map<string, string[]>();
    for (const e of edges) {
        adj.set(e.from, [...(adj.get(e.from) ?? []), e.to]);
        adj.set(e.to, [...(adj.get(e.to) ?? []), e.from]);
    }
    const bandOf = new Map<string, number>();
    const comps: string[][] = [];
    for (const n of [...nodes].sort((a, b) => a.code.localeCompare(b.code))) {
        if (bandOf.has(n.code)) continue;
        const stack = [n.code];
        const members: string[] = [];
        bandOf.set(n.code, -1);
        while (stack.length) {
            const x = stack.pop()!;
            members.push(x);
            for (const y of adj.get(x) ?? []) if (!bandOf.has(y)) { bandOf.set(y, -1); stack.push(y); }
        }
        comps.push(members);
    }
    comps.sort((a, b) => b.length - a.length || Math.min(...a.map(c => column.get(c)!)) - Math.min(...b.map(c => column.get(c)!)));
    comps.forEach((members, i) => members.forEach(c => bandOf.set(c, i)));

    // Cột hiển thị: nén các cột trống.
    const usedCols = [...new Set(column.values())].sort((a, b) => a - b);
    const colPos = new Map(usedCols.map((c, i) => [c, i]));

    // ---- Thứ tự trong cột: Sugiyama (03/12) ----
    // Mỗi cạnh tiến nhảy > 1 cột được chia bằng điểm ảo ở từng cột giữa, nên mọi "đoạn" chỉ nối hai cột kề nhau.
    // Song hành (cùng cột) và cạnh lùi không tạo đoạn: không tham gia sắp thứ tự, vẽ riêng.
    const ci = (code: string) => colPos.get(column.get(code)!)!;
    const itemBand = new Map<string, number>();
    const itemCol = new Map<string, number>();
    const height = (id: string) => (id.startsWith('~') ? DUMMY_H : CARD_H);
    const segments: { from: string; to: string }[] = [];
    const routes = new Map<TreeEdge, string[]>();
    for (const n of nodes) { itemBand.set(n.code, bandOf.get(n.code)!); itemCol.set(n.code, ci(n.code)); }
    for (const e of edges) {
        const a = ci(e.from);
        const b = ci(e.to);
        if (e.type === 'corequisite' || b <= a) continue;
        let prev = e.from;
        const dummies: string[] = [];
        for (let k = a + 1; k < b; k += 1) {
            const id = `~${e.from}>${e.to}>${e.type}#${k}`;
            itemBand.set(id, bandOf.get(e.from)!);
            itemCol.set(id, k);
            segments.push({ from: prev, to: id });
            dummies.push(id);
            prev = id;
        }
        segments.push({ from: prev, to: e.to });
        if (dummies.length) routes.set(e, dummies);
    }
    const left = new Map<string, string[]>();
    const right = new Map<string, string[]>();
    for (const sg of segments) {
        right.set(sg.from, [...(right.get(sg.from) ?? []), sg.to]);
        left.set(sg.to, [...(left.get(sg.to) ?? []), sg.from]);
    }

    // Song hành cùng cột (03/12, góp ý người dùng): gom thành một khối luôn nằm sát nhau, nối trên – dưới.
    // Mọi bước sắp thứ tự (quét, đổi chỗ) di chuyển nguyên khối; trong khối, môn cũng được sắp theo láng giềng.
    const unitOf = new Map<string, string>();
    const find = (x: string): string => { const p = unitOf.get(x) ?? x; return p === x ? x : find(p); };
    for (const e of edges) {
        if (e.type !== 'corequisite' || !itemCol.has(e.from) || !itemCol.has(e.to)) continue;
        if (itemCol.get(e.from) !== itemCol.get(e.to) || itemBand.get(e.from) !== itemBand.get(e.to)) continue;
        const a = find(e.from);
        const b = find(e.to);
        if (a !== b) unitOf.set(a < b ? b : a, a < b ? a : b);
    }
    const unit = (id: string) => (id.startsWith('~') ? id : find(id));
    /** Khoảng dọc giữa hai mục liền nhau: hai môn cùng khối song hành cách xa hơn để đoạn nối dễ nhìn. */
    const gapBetween = (a: string, b: string) => (unit(a) === unit(b) ? COREQ_GAP : ROW_GAP);
    const stack = (list: string[]) => list.reduce((s2, id, i) => s2 + height(id) + (i ? gapBetween(list[i - 1], id) : 0), 0);
    /** Danh sách thành các khối liền nhau (mỗi khối là một môn, một điểm ảo, hoặc một nhóm song hành). */
    const units = (list: string[]) => {
        const out: string[][] = [];
        for (const id of list) {
            const last = out[out.length - 1];
            if (last && unit(last[0]) === unit(id)) last.push(id); else out.push([id]);
        }
        return out;
    };
    /** Đưa các thành viên cùng khối về sát nhau (tại vị trí thành viên đầu tiên), giữ thứ tự mã trong khối. */
    const gather = (list: string[]) => {
        const groups = new Map<string, string[]>();
        for (const id of list) groups.set(unit(id), [...(groups.get(unit(id)) ?? []), id]);
        const done = new Set<string>();
        return list.flatMap(id => {
            const u = unit(id);
            if (done.has(u)) return [];
            done.add(u);
            return [...groups.get(u)!].sort();
        });
    };

    /** cells[band][col] = danh sách mục (môn + điểm ảo) theo thứ tự từ trên xuống. */
    const cells: string[][][] = comps.map(() => usedCols.map(() => []));
    const items = [...itemBand.keys()].sort((a, b) => Number(a.startsWith('~')) - Number(b.startsWith('~')) || a.localeCompare(b));
    for (const id of items) cells[itemBand.get(id)!][itemCol.get(id)!].push(id);
    cells.forEach(cols => cols.forEach((list, k) => { cols[k] = gather(list); }));

    /** Tâm y (tương đối, cột căn giữa dải) của từng mục trong một cột. */
    const centers = (list: string[]) => {
        const out = new Map<string, number>();
        let y = -stack(list) / 2;
        list.forEach((id, i) => {
            if (i) y += gapBetween(list[i - 1], id);
            out.set(id, y + height(id) / 2);
            y += height(id);
        });
        return out;
    };
    /** Số chỗ cắt giữa cột k và k+1 của một dải (đoạn thẳng giữa hai cột kề cắt nhau khi thứ tự đảo). */
    const crossPair = (cols: string[][], k: number) => {
        if (k < 0 || k + 1 >= cols.length) return 0;
        const pa = new Map(cols[k].map((id, i) => [id, i]));
        const pb = new Map(cols[k + 1].map((id, i) => [id, i]));
        const segs = segments.filter(sg => pa.has(sg.from) && pb.has(sg.to)).map(sg => [pa.get(sg.from)!, pb.get(sg.to)!]);
        let count = 0;
        for (let i = 0; i < segs.length; i += 1) {
            for (let j = i + 1; j < segs.length; j += 1) {
                if ((segs[i][0] - segs[j][0]) * (segs[i][1] - segs[j][1]) < 0) count += 1;
            }
        }
        return count;
    };
    const crossBand = (cols: string[][]) => cols.reduce((s2, _, k) => s2 + crossPair(cols, k), 0);

    for (const cols of cells) {
        let best = cols.map(list => [...list]);
        let bestCross = crossBand(cols);
        for (let sweep = 0; sweep < SWEEPS && bestCross > 0; sweep += 1) {
            const down = sweep % 2 === 0;
            const order = down ? cols.map((_, k) => k).slice(1) : cols.map((_, k) => k).slice(0, -1).reverse();
            for (const k of order) {
                const ref = centers(cols[down ? k - 1 : k + 1]);
                const own = centers(cols[k]);
                const score = (id: string) => {
                    const ys = ((down ? left : right).get(id) ?? []).map(nb => ref.get(nb)).filter((v): v is number => v !== undefined);
                    return ys.length ? ys.reduce((s2, v) => s2 + v, 0) / ys.length : own.get(id)!;
                };
                // Điểm của khối = trung bình điểm các thành viên; sắp theo khối, trong khối cũng sắp theo điểm
                // (môn nối lên trên đứng trên) để khối không làm tăng chỗ cắt vô ích.
                const scored = units(cols[k]).map((members, i) => ({
                    members: members.map((id, j) => ({ id, j, s: score(id) })).sort((a, b) => a.s - b.s || a.j - b.j).map(x => x.id),
                    i, s: members.reduce((s2, id) => s2 + score(id), 0) / members.length,
                }));
                scored.sort((a, b) => a.s - b.s || a.i - b.i);
                cols[k] = scored.flatMap(x => x.members);
            }
            const c = crossBand(cols);
            if (c < bestCross) { bestCross = c; best = cols.map(list => [...list]); }
        }
        best.forEach((list, k) => { cols[k] = list; });
        // Đổi chỗ hai khối kề nhau, và hai môn kề nhau trong cùng khối, nếu giảm chỗ cắt với hai cột hai bên.
        for (let round = 0; round < TRANSPOSE_ROUNDS; round += 1) {
            let improved = false;
            for (let k = 0; k < cols.length; k += 1) {
                for (let i = 0; i + 1 < cols[k].length; i += 1) {
                    if (unit(cols[k][i]) !== unit(cols[k][i + 1])) continue;
                    const before = crossPair(cols, k - 1) + crossPair(cols, k);
                    [cols[k][i], cols[k][i + 1]] = [cols[k][i + 1], cols[k][i]];
                    if (crossPair(cols, k - 1) + crossPair(cols, k) < before) improved = true;
                    else [cols[k][i], cols[k][i + 1]] = [cols[k][i + 1], cols[k][i]];
                }
                const us = units(cols[k]);
                for (let i = 0; i + 1 < us.length; i += 1) {
                    const before = crossPair(cols, k - 1) + crossPair(cols, k);
                    [us[i], us[i + 1]] = [us[i + 1], us[i]];
                    cols[k] = us.flat();
                    if (crossPair(cols, k - 1) + crossPair(cols, k) < before) improved = true;
                    else { [us[i], us[i + 1]] = [us[i + 1], us[i]]; cols[k] = us.flat(); }
                }
            }
            if (!improved) break;
        }
    }

    // ---- Toạ độ ----
    const bands: TreeLayout['bands'] = [];
    let y = HEADER_H;
    comps.forEach((members, band) => {
        const h = Math.max(CARD_H, ...cells[band].map(stack));
        bands.push({ index: band, y, height: h, size: members.length });
        y += h + BAND_GAP;
    });
    const top = new Map<string, number>();
    cells.forEach((cols, band) => cols.forEach(list => {
        let cy = bands[band].y + (bands[band].height - stack(list)) / 2;
        list.forEach((id, i) => {
            if (i) cy += gapBetween(list[i - 1], id);
            top.set(id, cy);
            cy += height(id);
        });
    }));
    // Khe giữa hai cột co giãn theo độ dày (03/12): nhiều cạnh đi qua hoặc cạnh dốc xa thì nới rộng,
    // để đường cong có chỗ uốn và mũi tên vào card theo chiều ngang thay vì cắm dốc.
    const centerY = (id: string) => top.get(id)! + height(id) / 2;
    const gaps = usedCols.slice(0, -1).map((_, k) => {
        const inGap = segments.filter(sg => itemCol.get(sg.from) === k && itemCol.get(sg.to) === k + 1);
        const steepest = Math.max(0, ...inGap.map(sg => Math.abs(centerY(sg.to) - centerY(sg.from))));
        const wanted = Math.max(
            COL_GAP,
            COL_GAP + GAP_PER_EDGE * (inGap.length - GAP_EDGE_THRESHOLD),
            steepest * GAP_PER_DY,
        );
        return Math.round(Math.min(COL_GAP_MAX, wanted));
    });
    const xs = usedCols.map((_, k) => k * CARD_W + gaps.slice(0, k).reduce((s2, g) => s2 + g, 0));
    const colX = (k: number) => xs[k];
    const placed: PlacedNode[] = nodes.map(n => ({
        ...n, column: column.get(n.code)!, inferred: inferred.has(n.code), band: bandOf.get(n.code)!,
        x: colX(ci(n.code)), y: top.get(n.code)!,
    }));
    const routed: TreeEdge[] = edges.map(e => {
        const dummies = routes.get(e);
        if (!dummies) return e;
        return { ...e, waypoints: dummies.map(id => ({ x1: colX(itemCol.get(id)!), x2: colX(itemCol.get(id)!) + CARD_W, y: top.get(id)! + DUMMY_H / 2 })) };
    });
    const knownCols = new Set(nodes.filter(n => n.semester).map(n => n.semester!));
    const columns = usedCols.map((c, i) => ({
        index: c, x: colX(i),
        label: !pinSemester ? `Bậc ${i + 1}` : knownCols.has(c) ? `HK${c}` : `Sau HK${c - 1}`,
    }));
    return {
        nodes: placed, edges: routed, columns, bands, isolated,
        width: usedCols.length ? colX(usedCols.length - 1) + CARD_W : 0,
        height: Math.max(HEADER_H, y - BAND_GAP),
    };
};

/* ------------------------------------ Tô sáng chuỗi ------------------------------------ */

/** Mọi môn phía trước (cần học trước) và phía sau (được mở khóa) của `code`, theo các cạnh đang hiện. */
export const chainOf = (code: string, edges: TreeEdge[]) => {
    const walk = (start: string, next: (c: string) => string[]) => {
        const seen = new Set<string>();
        const stack = next(start);
        while (stack.length) {
            const x = stack.pop()!;
            if (seen.has(x) || x === start) continue;
            seen.add(x);
            stack.push(...next(x));
        }
        return seen;
    };
    const before = walk(code, c => edges.filter(e => e.to === c).map(e => e.from));
    const after = walk(code, c => edges.filter(e => e.from === c).map(e => e.to));
    return { before, after };
};

export const STATE_LABEL: Record<TreeState, string> = {
    completed: 'Đã đạt',
    'in-progress': 'Đang học',
    failed: 'Rớt',
    available: 'Có thể học',
    locked: 'Chưa đủ điều kiện',
};

/* ------------------------------------ Tự chọn loại quan hệ ------------------------------------ */

type Pt = { x: number; y: number };
const segmentsCross = (a: Pt, b: Pt, c: Pt, d: Pt) => {
    const side = (p: Pt, q: Pt, r: Pt) => Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
    return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
};

/**
 * Số chỗ hai cạnh cắt nhau trên hình đã xếp, theo đúng đường được vẽ (gấp khúc qua điểm ảo).
 * Không tính cạnh song hành (vẽ vòng cạnh card) và cặp cạnh chung một môn.
 */
export const countCrossings = (layout: TreeLayout) => {
    const pos = new Map(layout.nodes.map(n => [n.code, n]));
    const lines = layout.edges.flatMap(e => {
        const a = pos.get(e.from);
        const b = pos.get(e.to);
        if (!a || !b || e.type === 'corequisite' || a.x >= b.x) return [];
        const pts: Pt[] = [{ x: a.x + CARD_W, y: a.y + CARD_H / 2 }];
        for (const w of e.waypoints ?? []) pts.push({ x: w.x1, y: w.y }, { x: w.x2, y: w.y });
        pts.push({ x: b.x, y: b.y + CARD_H / 2 });
        return pts.slice(1).map((p, i) => ({ e, a: pts[i], b: p }));
    });
    let count = 0;
    for (let i = 0; i < lines.length; i += 1) {
        for (let j = i + 1; j < lines.length; j += 1) {
            const s = lines[i];
            const u = lines[j];
            if (s.e === u.e || s.e.from === u.e.from || s.e.from === u.e.to || s.e.to === u.e.from || s.e.to === u.e.to) continue;
            if (segmentsCross(s.a, s.b, u.a, u.b)) count += 1;
        }
    }
    return count;
};

/**
 * Các phương án thử khi tự chọn, từ nhiều đến ít: bớt khuyến nghị, rồi song hành, rồi học trước.
 * Ngành dày cuối cùng chỉ còn tiên quyết (loại duy nhất chặn đăng ký mà không có ngoại lệ).
 */
export const AUTO_TYPE_STEPS: CourseRelationType[][] = [
    ['prerequisite', 'prior', 'corequisite', 'recommended'],
    ['prerequisite', 'prior', 'corequisite'],
    ['prerequisite', 'prior'],
    ['prerequisite'],
];

/**
 * Ngưỡng "rối": tối đa bao nhiêu chỗ cắt thì vẫn bật nhiều loại hơn. Chọn từ số đo 132 chương trình (03/12, đã có
 * Sugiyama): ≤ 5 là mức nhỏ nhất mà chương trình nào cũng có phương án đạt (chỉ tiên quyết: tối đa 5 chỗ cắt);
 * đo lại trên bố cục chuỗi (mặc định mới): 97 chương trình bật đủ 4 loại, 17 bật 3 loại, 7 bật tiên quyết + học trước,
 * 11 chỉ tiên quyết, không chương trình nào vượt ngưỡng. Đổi ngưỡng ở đây.
 */
export const AUTO_MAX_CROSSINGS = 5;

/**
 * Chọn loại quan hệ mặc định theo độ dày của chương trình: phương án nhiều loại nhất mà số chỗ cắt ≤ ngưỡng.
 * Luôn đo trên bố cục chuỗi điều kiện, ẩn cạnh thừa (mặc định của trang từ 03/12) để kết quả không đổi khi người
 * dùng đổi kiểu xếp.
 */
export const autoRelationTypes = (nodes: TreeNode[], edges: TreeEdge[], maxCrossings = AUTO_MAX_CROSSINGS) => {
    const crossings = AUTO_TYPE_STEPS.map(types => countCrossings(
        layoutTree(nodes, withoutRedundant(edges.filter(e => types.includes(e.type))), { pinSemester: false }),
    ));
    const found = crossings.findIndex(c => c <= maxCrossings);
    const step = found === -1 ? AUTO_TYPE_STEPS.length - 1 : found;
    return { types: AUTO_TYPE_STEPS[step], step, crossings };
};
