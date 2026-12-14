/**
 * ErrorBoundary con auto-reconexión automática ante microcortes de red o arranques en frío de Lambda.
 */
import React, { useCallback, useEffect } from 'react';
import { Box, Button, Paper, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { ErrorOutline, Refresh, SettingsEthernet } from '@mui/icons-material';
import { QueryErrorResetBoundary } from '@tanstack/react-query';
import { ErrorBoundary } from 'react-error-boundary';
import type { FallbackProps } from 'react-error-boundary';
import { useAppStore } from '@/hooks/useAppStore';
import apiClient from '@/lib/apiClient';

interface AppErrorBoundaryProps {
    /** Contenido protegido por el límite de error */
    children: React.ReactNode;
}

const boundaryStyles: Record<string, SxProps<Theme>> = {
    outer: {
        maxWidth: 540,
        mx: 'auto',
        my: 6,
        px: 2,
    },
    card: {
        p: 3.5,
        display: 'flex',
        flexDirection: 'column',
        gap: 1.5,
    },
    titleRow: {
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        color: 'error.dark',
    },
    actions: {
        display: 'flex',
        gap: 1.5,
        mt: 1,
        flexWrap: 'wrap',
    },
};

const ErrorFallbackView: React.FC<FallbackProps> = ({
    error,
    resetErrorBoundary,
}) => {
    const setApiDialogOpen = useAppStore((state) => state.setApiDialogOpen);

    useEffect(() => {
        const handleOnline = (): void => {
            resetErrorBoundary();
        };
        window.addEventListener('online', handleOnline);

        const intervalId = window.setInterval(() => {
            apiClient
                .get('/health')
                .then(() => {
                    resetErrorBoundary();
                })
                .catch(() => {
                    // Sigue reintentando en segundo plano cada 4s
                });
        }, 4000);

        return (): void => {
            window.removeEventListener('online', handleOnline);
            window.clearInterval(intervalId);
        };
    }, [resetErrorBoundary]);

    const handleOpenApiSettings = useCallback((): void => {
        setApiDialogOpen(true);
    }, [setApiDialogOpen]);

    const errorMessage =
        error instanceof Error
            ? error.message
            : 'Reconectando automáticamente con el servicio...';

    return (
        <Box sx={boundaryStyles.outer}>
            <Paper sx={boundaryStyles.card}>
                <Box sx={boundaryStyles.titleRow}>
                    <ErrorOutline fontSize='small' />
                    <Typography variant='h6'>
                        Reconectando con el servicio...
                    </Typography>
                </Box>
                <Typography variant='body2' color='text.secondary'>
                    {errorMessage}
                </Typography>
                <Box sx={boundaryStyles.actions}>
                    <Button
                        variant='contained'
                        size='small'
                        startIcon={<Refresh fontSize='small' />}
                        onClick={resetErrorBoundary}
                    >
                        Reintentar ahora
                    </Button>
                    <Button
                        variant='outlined'
                        size='small'
                        startIcon={<SettingsEthernet fontSize='small' />}
                        onClick={handleOpenApiSettings}
                    >
                        Configurar URL de API Gateway
                    </Button>
                </Box>
            </Paper>
        </Box>
    );
};

export const AppErrorBoundary: React.FC<AppErrorBoundaryProps> = ({ children }) => {
    return (
        <QueryErrorResetBoundary>
            {({ reset }) => (
                <ErrorBoundary
                    onReset={reset}
                    FallbackComponent={ErrorFallbackView}
                >
                    {children}
                </ErrorBoundary>
            )}
        </QueryErrorResetBoundary>
    );
};

export default AppErrorBoundary;
