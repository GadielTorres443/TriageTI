/**
 * Portal del Usuario (/) — Completamente separado del panel de administración.
 */
import React, { lazy } from 'react';
import { Box } from '@mui/material';
import { createFileRoute } from '@tanstack/react-router';
import { UserPortalHeader } from '~components/CustomAppBar';
import { AppErrorBoundary } from '~components/ErrorBoundary';
import { SuspenseLoader } from '~components/SuspenseLoader';
import { SatisfactionSurveyDialog } from '~features/tickets/components/SatisfactionSurveyDialog';

const TicketReportWorkspace = lazy(() =>
    import('~features/tickets/components/TicketReportWorkspace').then((module) => ({
        default: module.TicketReportWorkspace,
    })),
);

function UserPortalPage(): React.ReactElement {
    return (
        <Box sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
            <UserPortalHeader />
            <SatisfactionSurveyDialog />
            <Box component='main' sx={{ flex: 1 }}>
                <AppErrorBoundary>
                    <SuspenseLoader minHeight={420}>
                        <TicketReportWorkspace />
                    </SuspenseLoader>
                </AppErrorBoundary>
            </Box>
        </Box>
    );
}

export const Route = createFileRoute('/')({
    component: UserPortalPage,
});

export default UserPortalPage;
