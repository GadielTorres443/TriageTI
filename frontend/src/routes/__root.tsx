/**
 * Layout raíz mínimo: delega el encabezado al Portal del Usuario (/) o al Panel Admin (/admin).
 */
import React, { useCallback } from 'react';
import { createRootRoute, Outlet } from '@tanstack/react-router';
import { useAppStore } from '@/hooks/useAppStore';
import { ApiConnectionDialog } from '~components/CustomAppBar';

function RootLayout(): React.ReactElement {
    const apiDialogOpen = useAppStore((state) => state.apiDialogOpen);
    const setApiDialogOpen = useAppStore((state) => state.setApiDialogOpen);

    const handleCloseApi = useCallback((): void => {
        setApiDialogOpen(false);
    }, [setApiDialogOpen]);

    return (
        <>
            <Outlet />
            <ApiConnectionDialog open={apiDialogOpen} onClose={handleCloseApi} />
        </>
    );
}

export const Route = createRootRoute({
    component: RootLayout,
});

export default RootLayout;
