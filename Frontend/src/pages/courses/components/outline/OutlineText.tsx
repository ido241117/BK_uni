import { useMemo } from 'react';
import { parseOutlineText } from './outline-blocks';
import { RichText } from './RichText';

const BULLETS = ['•', '◦', '▪'];

/**
 * Văn bản đề cương trình bày theo khối: tiêu đề nhỏ, đoạn, danh sách có thụt lề treo (cấp theo ký tự gạch gốc,
 * số giữ nguyên). `firstLineTitle`: dòng đầu là tên mục (dùng cho từng buổi ở tab Nội dung).
 */
export const OutlineText = ({ text, firstLineTitle = false }: { text: string; firstLineTitle?: boolean }) => {
    const blocks = useMemo(() => parseOutlineText(text, { firstLineTitle }), [text, firstLineTitle]);
    return (
        <div className="ot">
            {blocks.map((block, index) => {
                switch (block.kind) {
                    case 'title':
                        return <div key={index} className="ot-title"><RichText text={block.text} /></div>;
                    case 'heading':
                        return <div key={index} className="ot-heading"><RichText text={block.text} /></div>;
                    case 'para':
                        return (
                            <p key={index} className="ot-para">
                                {block.lines.map((line, lineIndex) => (
                                    <span key={lineIndex}>{lineIndex > 0 && <br />}<RichText text={line} /></span>
                                ))}
                            </p>
                        );
                    case 'item':
                        return (
                            <div key={index} className={`ot-item level-${block.level}${block.marker ? ' is-numbered' : ''}`}>
                                <span className="ot-marker">{block.marker ?? BULLETS[block.level]}</span>
                                <span><RichText text={block.text} /></span>
                            </div>
                        );
                }
            })}
        </div>
    );
};
