import type { ReactNode } from 'react';
import { OUTLINE_MARK } from './outline-labels';

const renderMarks = (text: string, keyPrefix = ''): ReactNode[] => {
    const nodes: ReactNode[] = [];
    let last = 0;
    for (const match of text.matchAll(OUTLINE_MARK)) {
        const [whole, mark, inner] = match;
        const start = match.index;
        if (start > last) nodes.push(text.slice(last, start));
        const key = `${keyPrefix}${start}`;
        const children = renderMarks(inner, `${key}-`);
        if (mark.length === 3) nodes.push(<strong key={key}><em>{children}</em></strong>);
        else if (mark.length === 2) nodes.push(<strong key={key}>{children}</strong>);
        else nodes.push(<em key={key}>{children}</em>);
        last = start + whole.length;
    }
    if (last < text.length) nodes.push(text.slice(last));
    return nodes;
};

/** Văn bản đề cương có đậm/nghiêng (cú pháp ở `OUTLINE_MARK`). Không dùng HTML nên không có nguy cơ chèn mã. */
export const RichText = ({ text }: { text: string }) => <>{renderMarks(text)}</>;
