import type { ReactNode } from 'react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

interface PageHeaderProps {
    title: ReactNode;
    subtitle?: ReactNode;
    extra?: ReactNode;
    /** Dòng chữ nhỏ in hoa phía trên tiêu đề (Pods `.eyebrow`). */
    eyebrow?: ReactNode;
}

/**
 * Tiêu đề trang dùng chung theo kiểu Pods (tiêu đề lớn, dấu chấm tím ở cuối).
 * Nếu `title` là chuỗi thì tự đặt `document.title`.
 */
export const PageHeader = ({ title, subtitle, extra, eyebrow }: PageHeaderProps) => {
    useDocumentTitle(typeof title === 'string' ? title : undefined);

    return (
        <header className="page-header">
            <div>
                {eyebrow && <p className="eyebrow">{eyebrow}</p>}
                <h1 className="page-header-title">
                    {title}
                    {typeof title === 'string' && <span className="heading-dot" aria-hidden="true">.</span>}
                </h1>
                {subtitle && <p className="page-header-subtitle">{subtitle}</p>}
            </div>
            {extra && <div className="page-header-extra">{extra}</div>}
        </header>
    );
};

export default PageHeader;
