import { Alert, Input, Table } from 'antd';
import { useState } from 'react';
import { Link } from 'react-router';
import { listCurricula } from '@/apis/curriculum';
import { PageHeader } from '@/components';
import { useApiQuery, useDebounce } from '@/hooks';
import CurriculumImport from './CurriculumImport';

const PAGE_SIZE = 20;

export default function AdminCurriculaPage() {
    const [search, setSearch] = useState('');
    const [page, setPage] = useState(1);
    const keyword = useDebounce(search.trim(), 250);
    const query = useApiQuery(['curricula', 'admin', keyword, page],
        () => listCurricula({ search: keyword, page, take: PAGE_SIZE }));

    return (
        <section className="stack">
            <PageHeader title="Chương trình đào tạo" extra={<CurriculumImport />} />
            <Input.Search
                allowClear
                value={search}
                placeholder="Tìm theo mã hoặc tên CTĐT"
                onChange={event => { setSearch(event.target.value); setPage(1); }}
            />
            {query.isError && <Alert type="error" title={query.error.message} />}
            <Table
                rowKey="id"
                loading={query.isFetching}
                dataSource={query.data?.items ?? []}
                pagination={{ current: page, pageSize: PAGE_SIZE, total: query.data?.pagination.itemCount, onChange: setPage }}
                columns={[
                    { title: 'Mã CTĐT', dataIndex: 'code' },
                    { title: 'Tên CTĐT', render: (_value, row) => <Link to={'/admin/curricula/' + row.id}>{row.name}</Link> },
                    { title: 'Khóa', dataIndex: 'cohort' },
                ]}
            />
        </section>
    );
}
