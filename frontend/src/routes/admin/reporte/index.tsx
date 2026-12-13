/**
 * Página de Reporte Operativo del Panel Admin (/admin/reporte).
 */
import React, { lazy } from 'react';
import { createFileRoute } from '@tanstack/react-router';
import { SuspenseLoader } from '~components/SuspenseLoader';

const AdminReportView = lazy(() =>
    import('~features/rules/components/AdminReportView').then((module) => ({
        default: module.AdminReportView,
    })),
);

function AdminReportPage(): React.ReactElement {
    return (
        <SuspenseLoader minHeight={480}>
            <AdminReportView />
        </SuspenseLoader>
    );
}

export const Route = createFileRoute('/admin/reporte/')({
    component: AdminReportPage,
});

export default AdminReportPage;
