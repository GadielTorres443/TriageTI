/**
 * Bandeja de Tickets del Panel Admin (/admin) con tira de métricas colorida,
 * filtros por estado, búsqueda debounced y vista dividida Maestro-Detalle.
 */
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Grid,
    IconButton,
    InputAdornment,
    TextField,
    Tooltip,
    Typography,
} from '@mui/material';
import { Clear, FiberManualRecord, Refresh, Search } from '@mui/icons-material';
import { useDebounce } from 'use-debounce';
import { useAppStore } from '@/hooks/useAppStore';
import type { TicketFilterTab } from '~types';
import { filterTickets } from '../helpers/ticketHelpers';
import { useSuspenseTicketsList } from '../hooks/useSuspenseTickets';
import { useResolveMassIncident } from '../hooks/useTicketMutations';
import { supportInboxStyles } from './SupportInboxView.styles';
import { TicketDetailPanel } from './TicketDetailPanel';
import { TicketQueueRow } from './TicketQueueRow';

const FILTER_TABS: Array<{ key: TicketFilterTab; label: string }> = [
    { key: 'pendientes', label: 'Pendientes' },
    { key: 'abierto', label: 'Abiertos' },
    { key: 'en curso', label: 'En curso' },
    { key: 'resuelto', label: 'Resueltos' },
    { key: 'todos', label: 'Todos' },
];

interface KpiPillProps {
    label: string;
    value: number;
    bg: string;
    color: string;
    border: string;
}

const KpiPill: React.FC<KpiPillProps> = ({ label, value, bg, color, border }) => (
    <Box
        sx={{
            px: 1.5,
            py: 0.55,
            borderRadius: '999px',
            border: '1px solid',
            borderColor: border,
            backgroundColor: bg,
            color,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 0.85,
            fontSize: '0.78rem',
            fontWeight: 600,
        }}
    >
        <span>{label}</span>
        <Box component='strong' sx={{ fontSize: '0.86rem', fontWeight: 800 }}>
            {value}
        </Box>
    </Box>
);

interface SupportInboxViewProps {
    /** ID opcional de ticket preseleccionado */
    initialTicketId?: string;
    /** Filtro inicial */
    initialFilter?: TicketFilterTab;
}

export const SupportInboxView: React.FC<SupportInboxViewProps> = ({
    initialTicketId,
    initialFilter = 'pendientes',
}) => {
    const { data, refetch, isFetching } = useSuspenseTicketsList();
    const resolveIncidentMutation = useResolveMassIncident();
    const liveRefreshEnabled = useAppStore((state) => state.liveRefreshEnabled);
    const toggleLiveRefresh = useAppStore((state) => state.toggleLiveRefresh);
    const [activeFilter, setActiveFilter] = useState<TicketFilterTab>(initialFilter);
    const [searchTerm, setSearchTerm] = useState<string>('');
    const [debouncedSearch] = useDebounce(searchTerm, 300);
    const [selectedTicketId, setSelectedTicketId] = useState<string | null>(
        initialTicketId ?? null,
    );
    const [mobileDetailOpen, setMobileDetailOpen] = useState<boolean>(
        Boolean(initialTicketId),
    );

    useEffect(() => {
        if (initialTicketId) {
            setSelectedTicketId(initialTicketId);
            setMobileDetailOpen(true);
        }
    }, [initialTicketId]);

    useEffect(() => {
        if (initialFilter) {
            setActiveFilter(initialFilter);
        }
    }, [initialFilter]);

    const visibleTickets = useMemo(() => {
        return filterTickets(data.tickets, activeFilter, debouncedSearch);
    }, [activeFilter, data.tickets, debouncedSearch]);

    const effectiveSelectedTicket = useMemo(() => {
        if (visibleTickets.length === 0) {
            return null;
        }
        if (selectedTicketId) {
            const found = visibleTickets.find((item) => item.id === selectedTicketId);
            if (found) {
                return found;
            }
        }
        return visibleTickets[0];
    }, [selectedTicketId, visibleTickets]);

    const handleSelectTicket = useCallback((ticketId: string): void => {
        setSelectedTicketId(ticketId);
        setMobileDetailOpen(true);
    }, []);

    const handleChangeFilter = useCallback((tab: TicketFilterTab): void => {
        setActiveFilter(tab);
    }, []);

    const handleClearSearch = useCallback((): void => {
        setSearchTerm('');
    }, []);

    const handleRefresh = useCallback((): void => {
        void refetch();
    }, [refetch]);

    const handleBackToMobileList = useCallback((): void => {
        setMobileDetailOpen(false);
    }, []);

    const handleJumpToIncident = useCallback((ticketId: string): void => {
        setActiveFilter('pendientes');
        setSearchTerm('');
        setSelectedTicketId(ticketId);
        setMobileDetailOpen(true);
    }, []);

    const handleResolveIncident = useCallback(
        (incidenteId: string): void => {
            resolveIncidentMutation.mutate({ incidenteId });
        },
        [resolveIncidentMutation],
    );

    const activeMassIncidentTicket = useMemo(() => {
        return data.tickets.find(
            (t) => t.estado !== 'resuelto' && Boolean(t.incidente_masivo),
        );
    }, [data.tickets]);

    const resumen = data.resumen;

    return (
        <Box sx={supportInboxStyles.pageWrap}>
            {/* Tira superior de indicadores en vivo */}
            <Box sx={supportInboxStyles.kpiStrip}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
                    <Typography variant='h6' sx={{ fontSize: '1.02rem' }}>
                        Bandeja de Tickets
                    </Typography>
                    <Tooltip
                        title={
                            liveRefreshEnabled
                                ? 'Sincronización en tiempo real activa (4s + instantánea entre pestañas)'
                                : 'Sincronización en vivo pausada (clic para activar)'
                        }
                    >
                        <Button
                            size='small'
                            onClick={toggleLiveRefresh}
                            startIcon={
                                <FiberManualRecord
                                    sx={{
                                        fontSize: '9px !important',
                                        color: liveRefreshEnabled ? '#10b981' : '#94a3b8',
                                    }}
                                />
                            }
                            sx={{
                                px: 1.1,
                                py: 0.25,
                                borderRadius: '999px',
                                fontSize: '0.72rem',
                                color: liveRefreshEnabled ? '#047857' : 'text.secondary',
                                backgroundColor: liveRefreshEnabled ? '#ecfdf5' : '#f1f5f9',
                                border: '1px solid',
                                borderColor: liveRefreshEnabled ? '#a7f3d0' : 'divider',
                            }}
                        >
                            {liveRefreshEnabled ? 'En vivo' : 'Pausado'}
                        </Button>
                    </Tooltip>
                </Box>

                <Box sx={supportInboxStyles.kpiPillsGroup}>
                    <KpiPill
                        label='Críticos activos'
                        value={resumen?.criticos_activos ?? 0}
                        bg='#fff1f2'
                        border='#fecdd3'
                        color='#be123c'
                    />
                    <KpiPill
                        label='Abiertos'
                        value={resumen?.abiertos ?? 0}
                        bg='#fff7ed'
                        border='#fed7aa'
                        color='#c2410c'
                    />
                    <KpiPill
                        label='En curso'
                        value={resumen?.en_curso ?? 0}
                        bg='#f0f9ff'
                        border='#bae6fd'
                        color='#0369a1'
                    />
                    <KpiPill
                        label='Resueltos'
                        value={resumen?.resueltos ?? 0}
                        bg='#ecfdf5'
                        border='#a7f3d0'
                        color='#047857'
                    />
                </Box>
            </Box>

            {activeMassIncidentTicket?.incidente_masivo && (
                <Alert
                    severity='error'
                    variant='filled'
                    sx={{ borderRadius: 0, py: 0.5, px: { xs: 2, md: 3 } }}
                    action={
                        <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
                            <Button
                                color='inherit'
                                size='small'
                                onClick={() =>
                                    handleJumpToIncident(activeMassIncidentTicket.id)
                                }
                                sx={{ fontWeight: 700 }}
                            >
                                Ver incidente
                            </Button>
                            <Button
                                color='inherit'
                                variant='outlined'
                                size='small'
                                disabled={resolveIncidentMutation.isPending}
                                onClick={() => {
                                    if (activeMassIncidentTicket.incidente_masivo) {
                                        handleResolveIncident(
                                            activeMassIncidentTicket.incidente_masivo.id,
                                        );
                                    }
                                }}
                                sx={{
                                    fontWeight: 700,
                                    borderColor: 'rgba(255,255,255,0.6)',
                                    '&:hover': {
                                        borderColor: '#ffffff',
                                        backgroundColor: 'rgba(255,255,255,0.14)',
                                    },
                                }}
                            >
                                {resolveIncidentMutation.isPending
                                    ? 'Cerrando...'
                                    : 'Resolver todos'}
                            </Button>
                        </Box>
                    }
                >
                    <strong>
                        Incidente masivo activo ({activeMassIncidentTicket.incidente_masivo.id}):
                    </strong>{' '}
                    {activeMassIncidentTicket.incidente_masivo.usuarios} usuarios reportaron un
                    problema similar (
                    {activeMassIncidentTicket.incidente_masivo.tickets.length} tickets agrupados).
                </Alert>
            )}

            <Grid container sx={supportInboxStyles.deskGrid}>
                <Grid
                    size={{ xs: 12, md: 4.5, lg: 4.2 }}
                    sx={{
                        ...supportInboxStyles.leftColumn,
                        display: {
                            xs: mobileDetailOpen ? 'none' : 'flex',
                            md: 'flex',
                        },
                    }}
                >
                    <Box sx={supportInboxStyles.toolbar}>
                        <Box sx={supportInboxStyles.tabsRow}>
                            <Box
                                role='tablist'
                                aria-label='Filtrar tickets por estado'
                                sx={supportInboxStyles.filterButtonsGroup}
                            >
                                {FILTER_TABS.map((tab) => {
                                    const isSelected = activeFilter === tab.key;
                                    return (
                                        <Button
                                            key={tab.key}
                                            size='small'
                                            onClick={() => handleChangeFilter(tab.key)}
                                            sx={{
                                                minWidth: 'auto',
                                                px: 0.9,
                                                py: 0.35,
                                                borderRadius: '999px',
                                                fontSize: '0.73rem',
                                                whiteSpace: 'nowrap',
                                                fontWeight: isSelected ? 700 : 500,
                                                color: isSelected
                                                    ? '#ffffff'
                                                    : 'text.secondary',
                                                backgroundColor: isSelected
                                                    ? 'primary.main'
                                                    : 'transparent',
                                                '&:hover': {
                                                    backgroundColor: isSelected
                                                        ? 'primary.dark'
                                                        : '#f1f5f9',
                                                },
                                            }}
                                        >
                                            {tab.label}
                                        </Button>
                                    );
                                })}
                            </Box>

                            <Tooltip title='Actualizar bandeja'>
                                <IconButton
                                    size='small'
                                    onClick={handleRefresh}
                                    disabled={isFetching}
                                    aria-label='Actualizar bandeja'
                                >
                                    <Refresh sx={{ fontSize: 18 }} />
                                </IconButton>
                            </Tooltip>
                        </Box>

                        <TextField
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            placeholder='Buscar ticket, usuario o regla...'
                            size='small'
                            fullWidth
                            slotProps={{
                                input: {
                                    startAdornment: (
                                        <InputAdornment position='start'>
                                            <Search
                                                sx={{ fontSize: 17, color: 'text.secondary' }}
                                            />
                                        </InputAdornment>
                                    ),
                                    endAdornment: searchTerm ? (
                                        <InputAdornment position='end'>
                                            <IconButton
                                                size='small'
                                                onClick={handleClearSearch}
                                                aria-label='Limpiar búsqueda'
                                            >
                                                <Clear sx={{ fontSize: 15 }} />
                                            </IconButton>
                                        </InputAdornment>
                                    ) : undefined,
                                    sx: { fontSize: '0.82rem' },
                                },
                            }}
                        />
                    </Box>

                    <Box sx={supportInboxStyles.scrollableQueue}>
                        {visibleTickets.length === 0 ? (
                            <Box sx={supportInboxStyles.emptyBox}>
                                <Typography variant='body2'>
                                    No hay tickets en este filtro.
                                </Typography>
                            </Box>
                        ) : (
                            visibleTickets.map((item) => (
                                <TicketQueueRow
                                    key={item.id}
                                    ticket={item}
                                    selected={effectiveSelectedTicket?.id === item.id}
                                    onSelect={handleSelectTicket}
                                />
                            ))
                        )}
                    </Box>
                </Grid>

                <Grid
                    size={{ xs: 12, md: 7.5, lg: 7.8 }}
                    sx={{
                        ...supportInboxStyles.rightColumn,
                        display: {
                            xs: mobileDetailOpen ? 'block' : 'none',
                            md: 'block',
                        },
                    }}
                >
                    {effectiveSelectedTicket ? (
                        <TicketDetailPanel
                            ticket={effectiveSelectedTicket}
                            showBackButton={mobileDetailOpen}
                            onBack={handleBackToMobileList}
                        />
                    ) : (
                        <Box sx={supportInboxStyles.detailEmptyBox}>
                            <Typography variant='body2'>
                                Selecciona un ticket de la lista para ver el diagnóstico.
                            </Typography>
                        </Box>
                    )}
                </Grid>
            </Grid>
        </Box>
    );
};

export default SupportInboxView;
