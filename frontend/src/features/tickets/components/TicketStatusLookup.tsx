/**
 * Seguimiento público en vivo de solicitudes en el Portal del Usuario (/).
 * Permite ingresar correo electrónico (muestra todos los tickets del usuario) o folio TI-XXXX,
 * con barra visual de progreso (Abierto -> En curso -> Resuelto) que se actualiza en tiempo real.
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Collapse,
    Paper,
    TextField,
    Typography,
} from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import {
    CheckCircleRounded,
    ExpandLess,
    ExpandMore,
    MailOutlineRounded,
    RefreshRounded,
    SearchRounded,
} from '@mui/icons-material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { formatFullDateTime } from '@/lib/formatters';
import { subscribeToTicketsUpdates } from '@/lib/realtimeSync';
import type { PublicTicketStatus, TicketStatus } from '~types';
import { ticketsApi } from '../api/ticketsApi';
import { CategoryBadge, PriorityBadge, StatusIndicator } from './PriorityBadge';

const PROGRESS_STEPS: Array<{ key: TicketStatus; label: string }> = [
    { key: 'abierto', label: 'Abierto' },
    { key: 'en curso', label: 'En curso' },
    { key: 'resuelto', label: 'Resuelto' },
];

function getStepIndex(status: TicketStatus): number {
    if (status === 'resuelto') {
        return 2;
    }
    if (status === 'en curso') {
        return 1;
    }
    return 0;
}

const lookupStyles: Record<string, SxProps<Theme>> = {
    card: {
        mt: 3,
        p: { xs: 2.25, md: 3 },
        borderRadius: 3,
    },
    headerRow: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1,
        flexWrap: 'wrap',
    },
    formRow: {
        display: 'flex',
        gap: 1,
        mt: 1.5,
        flexDirection: { xs: 'column', sm: 'row' },
    },
    listStack: {
        mt: 2.25,
        display: 'flex',
        flexDirection: 'column',
        gap: 1.75,
    },
    ticketBox: {
        p: 2,
        borderRadius: 2.5,
        backgroundColor: '#f8fafc',
        border: '1px solid',
        borderColor: 'divider',
    },
    badgesRow: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1,
        flexWrap: 'wrap',
        mb: 1,
    },
};

const StatusProgressBar: React.FC<{ status: TicketStatus }> = ({ status }) => {
    const activeIdx = getStepIndex(status);

    return (
        <Box sx={{ display: 'flex', alignItems: 'center', mt: 1.75, mb: 0.5 }}>
            {PROGRESS_STEPS.map((step, idx) => {
                const completed = idx <= activeIdx;
                const isLast = idx === PROGRESS_STEPS.length - 1;
                const dotColor =
                    activeIdx === 2
                        ? '#059669'
                        : idx === 1 && completed
                          ? '#0284c7'
                          : completed
                            ? '#4f46e5'
                            : '#cbd5e1';

                return (
                    <React.Fragment key={step.key}>
                        <Box
                            sx={{
                                display: 'flex',
                                alignItems: 'center',
                                gap: 0.65,
                                flexShrink: 0,
                            }}
                        >
                            {completed ? (
                                <CheckCircleRounded sx={{ fontSize: 16, color: dotColor }} />
                            ) : (
                                <Box
                                    sx={{
                                        width: 14,
                                        height: 14,
                                        borderRadius: '50%',
                                        border: '2px solid #cbd5e1',
                                        backgroundColor: '#ffffff',
                                    }}
                                />
                            )}
                            <Typography
                                sx={{
                                    fontSize: '0.75rem',
                                    fontWeight: completed ? 700 : 500,
                                    color: completed ? 'text.primary' : 'text.secondary',
                                }}
                            >
                                {step.label}
                            </Typography>
                        </Box>

                        {!isLast && (
                            <Box
                                sx={{
                                    flex: 1,
                                    height: 3,
                                    mx: 1,
                                    borderRadius: '999px',
                                    backgroundColor: idx < activeIdx ? dotColor : '#e2e8f0',
                                    transition: 'background-color 0.25s ease',
                                }}
                            />
                        )}
                    </React.Fragment>
                );
            })}
        </Box>
    );
};

export const TicketStatusLookup: React.FC = () => {
    const [query, setQuery] = useState<string>(() => {
        try {
            return sessionStorage.getItem('TRIAGE_LAST_USER_EMAIL') ?? '';
        } catch {
            return '';
        }
    });
    const [activeSearch, setActiveSearch] = useState<string>('');
    const [loading, setLoading] = useState<boolean>(false);
    const [errorMsg, setErrorMsg] = useState<string | null>(null);
    const [tickets, setTickets] = useState<PublicTicketStatus[] | null>(null);
    const [expandedId, setExpandedId] = useState<string | null>(null);

    const runLookup = useCallback(async (rawInput: string, silent = false): Promise<void> => {
        const clean = rawInput.trim();
        if (!clean) {
            return;
        }
        if (!silent) {
            setLoading(true);
            setErrorMsg(null);
        }
        try {
            if (clean.includes('@')) {
                const list = await ticketsApi.getPublicTicketsByEmail(clean);
                setTickets(list);
                setErrorMsg(null);
            } else {
                const one = await ticketsApi.getPublicTicketStatus(clean.toUpperCase());
                setTickets([one]);
                setErrorMsg(null);
            }
        } catch (err: unknown) {
            if (!silent) {
                setTickets(null);
                setErrorMsg(
                    err instanceof Error
                        ? err.message
                        : 'No se encontraron solicitudes con ese correo o folio.',
                );
            }
        } finally {
            if (!silent) {
                setLoading(false);
            }
        }
    }, []);

    // Actualización en vivo mientras el usuario consulta su correo o folio
    useEffect(() => {
        if (!activeSearch) {
            return undefined;
        }
        const unsubscribe = subscribeToTicketsUpdates(() => {
            void runLookup(activeSearch, true);
        });
        // Cada consulta recorre la tabla: 15 s y solo con la pestaña visible,
        // para no agotar el límite de 5 peticiones/s de la API entre todos.
        const intervalId = window.setInterval(() => {
            if (document.visibilityState === 'visible') {
                void runLookup(activeSearch, true);
            }
        }, 15000);
        return (): void => {
            unsubscribe();
            window.clearInterval(intervalId);
        };
    }, [activeSearch, runLookup]);

    const handleSubmit = useCallback(
        async (event: React.FormEvent<HTMLFormElement>): Promise<void> => {
            event.preventDefault();
            const clean = query.trim();
            if (!clean) {
                return;
            }
            setActiveSearch(clean);
            await runLookup(clean, false);
        },
        [query, runLookup],
    );

    const handleManualRefresh = useCallback((): void => {
        if (activeSearch) {
            void runLookup(activeSearch, false);
        }
    }, [activeSearch, runLookup]);

    return (
        <Paper sx={lookupStyles.card}>
            <Box sx={lookupStyles.headerRow}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <MailOutlineRounded sx={{ fontSize: 19, color: 'primary.main' }} />
                    <Typography sx={{ fontWeight: 700, fontSize: '0.94rem' }}>
                        Consulta el estatus de tus tickets
                    </Typography>
                </Box>

                {activeSearch && tickets !== null && (
                    <Button
                        size='small'
                        variant='text'
                        startIcon={<RefreshRounded sx={{ fontSize: 15 }} />}
                        onClick={handleManualRefresh}
                        disabled={loading}
                        sx={{ fontSize: '0.76rem' }}
                    >
                        Actualizar
                    </Button>
                )}
            </Box>

            <Typography variant='body2' color='text.secondary' sx={{ mt: 0.4, fontSize: '0.82rem' }}>
                Ingresa tu correo electrónico o tu folio para ver el avance en tiempo real.
            </Typography>

            <Box component='form' onSubmit={handleSubmit} sx={lookupStyles.formRow}>
                <TextField
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder='tu.correo@empresa.com o TI-1234ABCD'
                    size='small'
                    fullWidth
                />
                <Button
                    type='submit'
                    variant='outlined'
                    startIcon={<SearchRounded fontSize='small' />}
                    disabled={loading || !query.trim()}
                    sx={{ whiteSpace: 'nowrap', px: 2.25 }}
                >
                    {loading ? 'Buscando...' : 'Ver estatus'}
                </Button>
            </Box>

            {errorMsg && (
                <Alert severity='warning' sx={{ mt: 1.75, borderRadius: 2 }}>
                    {errorMsg}
                </Alert>
            )}

            {tickets !== null && tickets.length === 0 && (
                <Alert severity='info' sx={{ mt: 1.75, borderRadius: 2 }}>
                    Aún no hay solicitudes registradas con el correo{' '}
                    <strong>{activeSearch}</strong>.
                </Alert>
            )}

            {tickets !== null && tickets.length > 0 && (
                <Box sx={lookupStyles.listStack}>
                    {tickets.map((item) => {
                        const isExpanded = expandedId === item.id;
                        return (
                            <Box key={item.id} sx={lookupStyles.ticketBox}>
                                <Box sx={lookupStyles.badgesRow}>
                                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.85, flexWrap: 'wrap' }}>
                                        <Typography
                                            component='span'
                                            sx={{
                                                fontFamily: MONO_FONT_FAMILY,
                                                fontSize: '0.76rem',
                                                fontWeight: 700,
                                                color: 'primary.main',
                                            }}
                                        >
                                            {item.id}
                                        </Typography>
                                        <CategoryBadge category={item.categoria} />
                                        <PriorityBadge priority={item.prioridad} />
                                    </Box>
                                    <StatusIndicator status={item.estado} />
                                </Box>

                                <Typography sx={{ fontWeight: 700, fontSize: '0.92rem' }}>
                                    {item.titulo_resumen}
                                </Typography>

                                <Typography
                                    variant='body2'
                                    color='text.secondary'
                                    sx={{ fontSize: '0.76rem', mt: 0.3 }}
                                >
                                    Actualizado: {formatFullDateTime(item.actualizado_en)} ·
                                    Estimado: <strong>{item.tiempo_estimado}</strong>
                                </Typography>

                                <StatusProgressBar status={item.estado} />

                                {item.incidente_masivo && item.estado !== 'resuelto' && (
                                    <Alert severity='error' sx={{ mt: 1.25, py: 0.25, borderRadius: 1.5 }}>
                                        Incidencia general detectada ({item.incidente_masivo.usuarios}{' '}
                                        usuarios afectados). Nuestro equipo ya está trabajando en ello.
                                    </Alert>
                                )}

                                {item.pasos_usuario.length > 0 && (
                                    <Box sx={{ mt: 1 }}>
                                        <Button
                                            size='small'
                                            variant='text'
                                            endIcon={
                                                isExpanded ? (
                                                    <ExpandLess fontSize='small' />
                                                ) : (
                                                    <ExpandMore fontSize='small' />
                                                )
                                            }
                                            onClick={() =>
                                                setExpandedId(isExpanded ? null : item.id)
                                            }
                                            sx={{ px: 0.5, py: 0.25, fontSize: '0.76rem' }}
                                        >
                                            {isExpanded
                                                ? 'Ocultar pasos recomendados'
                                                : `Ver pasos recomendados (${item.pasos_usuario.length})`}
                                        </Button>

                                        <Collapse in={isExpanded}>
                                            <Box
                                                component='ol'
                                                sx={{
                                                    m: 0,
                                                    mt: 0.75,
                                                    pl: 2.5,
                                                    display: 'flex',
                                                    flexDirection: 'column',
                                                    gap: 0.6,
                                                }}
                                            >
                                                {item.pasos_usuario.map((step, idx) => (
                                                    <Typography
                                                        key={`${item.id}-p-${idx}`}
                                                        component='li'
                                                        variant='body2'
                                                        color='text.secondary'
                                                        sx={{ fontSize: '0.8rem' }}
                                                    >
                                                        {step}
                                                    </Typography>
                                                ))}
                                            </Box>
                                        </Collapse>
                                    </Box>
                                )}
                            </Box>
                        );
                    })}
                </Box>
            )}
        </Paper>
    );
};

export default TicketStatusLookup;
