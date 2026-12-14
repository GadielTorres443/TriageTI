/**
 * Layout dedicado para el Panel de Administración (/admin y /admin/reporte).
 * Barra lateral oscura Índigo-Slate separada por completo del Portal del Usuario.
 */
import React, { Suspense, useCallback } from 'react';
import { Box, Button, CircularProgress, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import {
    BarChartRounded,
    InboxRounded,
    LogoutRounded,
    OpenInNewRounded,
    SettingsEthernetRounded,
    ShieldRounded,
} from '@mui/icons-material';
import { useQuery, useQueryClient, useSuspenseQuery } from '@tanstack/react-query';
import { Outlet, useNavigate, useRouterState } from '@tanstack/react-router';
import { ErrorBoundary } from 'react-error-boundary';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { useAppStore } from '@/hooks/useAppStore';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';
import apiClient from '@/lib/apiClient';
import type { HealthResponse, TicketsListResponse } from '~types';
import { AppErrorBoundary } from '~components/ErrorBoundary';
import { AdminAuthGate } from './AdminAuthGate';

const shellStyles: Record<string, SxProps<Theme>> = {
    root: {
        minHeight: '100vh',
        display: 'flex',
        flexDirection: { xs: 'column', md: 'row' },
        backgroundColor: 'background.default',
    },
    sidebar: {
        width: { xs: '100%', md: 236 },
        flexShrink: 0,
        background: 'linear-gradient(180deg, #0f172a 0%, #1e1b4b 100%)',
        color: '#f8fafc',
        display: 'flex',
        flexDirection: { xs: 'row', md: 'column' },
        alignItems: { xs: 'center', md: 'stretch' },
        justifyContent: 'space-between',
        px: 2,
        py: { xs: 1.25, md: 2.5 },
        gap: 1.5,
        position: { md: 'sticky' },
        top: { md: 0 },
        height: { xs: 'auto', md: '100vh' },
        zIndex: 100,
    },
    brandBox: {
        display: 'flex',
        alignItems: 'center',
        gap: 1.25,
        px: { md: 0.75 },
        mb: { md: 3 },
    },
    brandBadge: {
        width: 34,
        height: 34,
        borderRadius: '9px',
        background: 'linear-gradient(135deg, #6366f1 0%, #06b6d4 100%)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#ffffff',
        flexShrink: 0,
    },
    navStack: {
        display: 'flex',
        flexDirection: { xs: 'row', md: 'column' },
        gap: 0.75,
        flex: { md: 1 },
    },
    footerStack: {
        display: 'flex',
        flexDirection: { xs: 'row', md: 'column' },
        gap: 0.75,
        pt: { md: 2 },
        borderTop: { md: '1px solid rgba(255,255,255,0.1)' },
    },
    mainArea: {
        flex: 1,
        minWidth: 0,
        display: 'flex',
        flexDirection: 'column',
    },
};

const ActiveTicketsBadge: React.FC = () => {
    const { data } = useSuspenseQuery<TicketsListResponse, Error>({
        queryKey: ['tickets', 'list'],
        queryFn: async (): Promise<TicketsListResponse> => {
            const res = await apiClient.get<TicketsListResponse>('/tickets');
            return res.data;
        },
        staleTime: 30 * 1000,
    });

    const active = (data.resumen?.abiertos ?? 0) + (data.resumen?.en_curso ?? 0);

    return (
        <Box
            component='span'
            sx={{
                ml: 'auto',
                px: 0.9,
                py: 0.15,
                borderRadius: '999px',
                fontFamily: MONO_FONT_FAMILY,
                fontSize: '0.7rem',
                fontWeight: 700,
                backgroundColor: active > 0 ? '#6366f1' : 'rgba(255,255,255,0.14)',
                color: '#ffffff',
            }}
        >
            {active}
        </Box>
    );
};

const SidebarConnectionButton: React.FC<{ onClick: () => void }> = ({ onClick }) => {
    const { data } = useSuspenseQuery<HealthResponse, Error>({
        queryKey: ['health'],
        queryFn: async (): Promise<HealthResponse> => {
            const res = await apiClient.get<HealthResponse>('/health');
            return res.data;
        },
        staleTime: 60 * 1000,
        retry: 0,
    });

    const text =
        data.modo_almacenamiento === 'local'
            ? 'API Local'
            : `AWS (${data.region || 'us-east-1'})`;

    return (
        <Button
            size='small'
            startIcon={<SettingsEthernetRounded sx={{ fontSize: 15 }} />}
            onClick={onClick}
            sx={{
                justifyContent: 'flex-start',
                color: '#cbd5e1',
                fontSize: '0.76rem',
                fontFamily: MONO_FONT_FAMILY,
                px: 1.25,
                py: 0.7,
                backgroundColor: 'rgba(255,255,255,0.06)',
                '&:hover': {
                    backgroundColor: 'rgba(255,255,255,0.12)',
                    color: '#ffffff',
                },
            }}
        >
            <Box
                component='span'
                sx={{
                    width: 7,
                    height: 7,
                    borderRadius: '50%',
                    backgroundColor: '#34d399',
                    mr: 0.75,
                }}
            />
            {text}
        </Button>
    );
};

export const AdminShellLayout: React.FC = () => {
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const { showInfo } = useMuiSnackbar();
    const pathname = useRouterState({
        select: (state) => state.location.pathname,
    });
    const setApiDialogOpen = useAppStore((state) => state.setApiDialogOpen);
    const adminToken = useAppStore((state) => state.adminToken);
    const clearAdminToken = useAppStore((state) => state.clearAdminToken);

    const { data: healthData, isPending: isHealthPending } = useQuery<HealthResponse, Error>({
        queryKey: ['health'],
        queryFn: async (): Promise<HealthResponse> => {
            const res = await apiClient.get<HealthResponse>('/health');
            return res.data;
        },
        staleTime: 60 * 1000,
        retry: 0,
    });

    const isReportRoute = pathname.startsWith('/admin/reporte');
    const isTicketsRoute = !isReportRoute;

    const handleGoTickets = useCallback((): void => {
        void navigate({ to: '/admin' });
    }, [navigate]);

    const handleGoReport = useCallback((): void => {
        void navigate({ to: '/admin/reporte' });
    }, [navigate]);

    const handleGoUserPortal = useCallback((): void => {
        void navigate({ to: '/' });
    }, [navigate]);

    const handleOpenApi = useCallback((): void => {
        setApiDialogOpen(true);
    }, [setApiDialogOpen]);

    const handleLogoutAdmin = useCallback((): void => {
        clearAdminToken();
        queryClient.removeQueries({ queryKey: ['tickets'] });
        showInfo('Sesión de administrador cerrada');
    }, [clearAdminToken, queryClient, showInfo]);

    if (isHealthPending && !adminToken) {
        return (
            <Box
                sx={{
                    minHeight: '100vh',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%)',
                }}
            >
                <CircularProgress size={28} sx={{ color: '#818cf8' }} />
            </Box>
        );
    }

    if (healthData?.admin_protegido && !adminToken) {
        return <AdminAuthGate />;
    }

    const getNavSx = (active: boolean): SxProps<Theme> => ({
        justifyContent: 'flex-start',
        px: 1.5,
        py: 1,
        borderRadius: '8px',
        fontSize: '0.85rem',
        fontWeight: active ? 700 : 500,
        color: active ? '#ffffff' : '#cbd5e1',
        backgroundColor: active ? 'rgba(99, 102, 241, 0.28)' : 'transparent',
        border: '1px solid',
        borderColor: active ? 'rgba(129, 140, 248, 0.45)' : 'transparent',
        '&:hover': {
            backgroundColor: active
                ? 'rgba(99, 102, 241, 0.34)'
                : 'rgba(255, 255, 255, 0.08)',
            color: '#ffffff',
        },
    });

    return (
        <Box sx={shellStyles.root}>
            <Box component='aside' sx={shellStyles.sidebar}>
                <Box>
                    <Box sx={shellStyles.brandBox}>
                        <Box sx={shellStyles.brandBadge}>
                            <ShieldRounded sx={{ fontSize: 19 }} />
                        </Box>
                        <Box sx={{ display: { xs: 'none', sm: 'block' } }}>
                            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.8 }}>
                                <Typography
                                    sx={{
                                        fontWeight: 800,
                                        fontSize: '0.96rem',
                                        color: '#ffffff',
                                        lineHeight: 1.1,
                                    }}
                                >
                                    TriageTI
                                </Typography>
                                <Box
                                    component='span'
                                    sx={{
                                        px: 0.7,
                                        py: 0.1,
                                        borderRadius: '4px',
                                        fontSize: '0.62rem',
                                        fontWeight: 700,
                                        letterSpacing: '0.05em',
                                        backgroundColor: 'rgba(56, 189, 248, 0.2)',
                                        color: '#7dd3fc',
                                    }}
                                >
                                    ADMIN
                                </Box>
                            </Box>
                            <Typography sx={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                                Consola de Guardia
                            </Typography>
                        </Box>
                    </Box>

                    <Box component='nav' aria-label='Menú de administración' sx={shellStyles.navStack}>
                        <Button
                            startIcon={<InboxRounded fontSize='small' />}
                            onClick={handleGoTickets}
                            sx={getNavSx(isTicketsRoute)}
                        >
                            <span>Tickets</span>
                            <ErrorBoundary fallback={null}>
                                <Suspense fallback={null}>
                                    <ActiveTicketsBadge />
                                </Suspense>
                            </ErrorBoundary>
                        </Button>

                        <Button
                            startIcon={<BarChartRounded fontSize='small' />}
                            onClick={handleGoReport}
                            sx={getNavSx(isReportRoute)}
                        >
                            <span>Reporte</span>
                        </Button>
                    </Box>
                </Box>

                <Box sx={shellStyles.footerStack}>
                    <ErrorBoundary
                        fallback={
                            <Button
                                size='small'
                                onClick={handleOpenApi}
                                sx={{
                                    justifyContent: 'flex-start',
                                    color: '#fca5a5',
                                    fontSize: '0.75rem',
                                }}
                            >
                                Sin conexión API
                            </Button>
                        }
                    >
                        <Suspense fallback={null}>
                            <SidebarConnectionButton onClick={handleOpenApi} />
                        </Suspense>
                    </ErrorBoundary>

                    {adminToken && (
                        <Button
                            size='small'
                            startIcon={<LogoutRounded sx={{ fontSize: 15 }} />}
                            onClick={handleLogoutAdmin}
                            sx={{
                                justifyContent: 'flex-start',
                                color: '#fca5a5',
                                fontSize: '0.78rem',
                                px: 1.25,
                                py: 0.7,
                                '&:hover': {
                                    backgroundColor: 'rgba(255,255,255,0.08)',
                                    color: '#fecaca',
                                },
                            }}
                        >
                            Cerrar sesión
                        </Button>
                    )}

                    <Button
                        size='small'
                        endIcon={<OpenInNewRounded sx={{ fontSize: 14 }} />}
                        onClick={handleGoUserPortal}
                        sx={{
                            justifyContent: 'space-between',
                            color: '#cbd5e1',
                            fontSize: '0.8rem',
                            px: 1.25,
                            py: 0.75,
                            '&:hover': {
                                backgroundColor: 'rgba(255,255,255,0.08)',
                                color: '#ffffff',
                            },
                        }}
                    >
                        Portal de usuario
                    </Button>
                </Box>
            </Box>

            <Box component='main' sx={shellStyles.mainArea}>
                <AppErrorBoundary>
                    <Outlet />
                </AppErrorBoundary>
            </Box>
        </Box>
    );
};

export default AdminShellLayout;
