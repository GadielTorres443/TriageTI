/**
 * Respuesta inmediata y amigable para el usuario final tras enviar su solicitud.
 */
import React, { useCallback, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Checkbox,
    IconButton,
    Paper,
    Tooltip,
    Typography,
} from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import {
    AccessTimeRounded,
    AddRounded,
    CheckCircleRounded,
    ContentCopyRounded,
    TaskAltRounded,
} from '@mui/icons-material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';
import type { Ticket } from '~types';
import { useSelfServiceResolve } from '../hooks/useTicketMutations';
import {
    CategoryBadge,
    PRIORITY_PALETTE,
    PriorityBadge,
} from './PriorityBadge';

interface TicketReceiptCardProps {
    /** Ticket recién creado */
    ticket: Ticket;
    /** Volver al formulario para crear otra solicitud */
    onReportAnother: () => void;
}

const receiptStyles: Record<string, SxProps<Theme>> = {
    card: {
        overflow: 'hidden',
        borderRadius: 3,
        boxShadow: '0 10px 30px rgba(15, 23, 42, 0.07)',
    },
    body: {
        p: { xs: 2.5, md: 3.5 },
        display: 'flex',
        flexDirection: 'column',
        gap: 2.5,
    },
    stepsContainer: {
        mt: 1.25,
        display: 'flex',
        flexDirection: 'column',
        gap: 1,
    },
    footer: {
        px: { xs: 2.5, md: 3.5 },
        py: 2,
        backgroundColor: '#f8fafc',
        borderTop: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 1.5,
        flexWrap: 'wrap',
    },
};

export const TicketReceiptCard: React.FC<TicketReceiptCardProps> = ({
    ticket,
    onReportAnother,
}) => {
    const { showInfo } = useMuiSnackbar();
    const selfServiceMutation = useSelfServiceResolve();
    const [checkedSteps, setCheckedSteps] = useState<Record<number, boolean>>({});
    const [selfResolved, setSelfResolved] = useState<boolean>(
        ticket.estado === 'resuelto' || Boolean(ticket.resuelto_por_usuario),
    );

    const handleToggleStep = useCallback((index: number): void => {
        setCheckedSteps((prev) => ({
            ...prev,
            [index]: !prev[index],
        }));
    }, []);

    const handleCopyFolio = useCallback(async (): Promise<void> => {
        try {
            await navigator.clipboard.writeText(ticket.id);
            showInfo(`Folio ${ticket.id} copiado`);
        } catch {
            // Ignorar si el navegador bloquea el portapapeles
        }
    }, [showInfo, ticket.id]);

    const handleSelfServiceClose = useCallback((): void => {
        if (!ticket.clave_autoservicio) {
            return;
        }
        selfServiceMutation.mutate(
            { ticketId: ticket.id, claveAutoservicio: ticket.clave_autoservicio },
            {
                onSuccess: (): void => {
                    setSelfResolved(true);
                },
            },
        );
    }, [selfServiceMutation, ticket.id, ticket.clave_autoservicio]);

    // Los críticos y los de un incidente masivo los cierra Soporte TI, no el usuario.
    const canSelfResolve =
        Boolean(ticket.clave_autoservicio) &&
        ticket.prioridad !== 'critica' &&
        !ticket.incidente_masivo;

    const prioColors = PRIORITY_PALETTE[ticket.prioridad] ?? PRIORITY_PALETTE.baja;

    return (
        <Paper sx={receiptStyles.card}>
            <Box
                sx={{
                    height: 6,
                    background: `linear-gradient(90deg, ${prioColors.bar} 0%, #4f46e5 100%)`,
                }}
            />

            <Box
                sx={{
                    px: { xs: 2.5, md: 3.5 },
                    py: 2.5,
                    backgroundColor: prioColors.bg,
                    borderBottom: '1px solid',
                    borderColor: prioColors.border,
                }}
            >
                <Box
                    sx={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 1,
                        flexWrap: 'wrap',
                        mb: 1,
                    }}
                >
                    <Box
                        sx={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 0.75,
                            fontFamily: MONO_FONT_FAMILY,
                            fontSize: '0.8rem',
                            fontWeight: 600,
                            color: 'text.primary',
                        }}
                    >
                        <CheckCircleRounded sx={{ fontSize: 18, color: 'success.main' }} />
                        <span>Solicitud {ticket.id}</span>
                        <Tooltip title='Copiar folio para seguimiento'>
                            <IconButton
                                size='small'
                                onClick={() => {
                                    void handleCopyFolio();
                                }}
                                aria-label='Copiar folio'
                                sx={{ p: 0.35 }}
                            >
                                <ContentCopyRounded sx={{ fontSize: 14 }} />
                            </IconButton>
                        </Tooltip>
                    </Box>

                    <Box sx={{ display: 'flex', gap: 0.75, alignItems: 'center' }}>
                        <CategoryBadge category={ticket.categoria} />
                        <PriorityBadge priority={ticket.prioridad} prefix='Prioridad' />
                    </Box>
                </Box>

                <Typography variant='h5'>{ticket.titulo_resumen}</Typography>
            </Box>

            <Box sx={receiptStyles.body}>
                {ticket.correo_solicitante && (
                    <Alert
                        severity={ticket.correo_usuario_enviado ? 'success' : 'info'}
                        sx={{ borderRadius: 2 }}
                    >
                        {ticket.correo_usuario_enviado ? (
                            <>
                                Enviamos la confirmación y tu folio{' '}
                                <strong>{ticket.id}</strong> a{' '}
                                <strong>{ticket.correo_solicitante}</strong>.
                            </>
                        ) : (
                            <>
                                Folio <strong>{ticket.id}</strong> vinculado a{' '}
                                <strong>{ticket.correo_solicitante}</strong>. Usa ese correo para
                                seguir el estatus en vivo.
                            </>
                        )}
                    </Alert>
                )}

                {ticket.guardrail && ticket.guardrail.datos_ocultos.length > 0 && (
                    <Alert severity='info' sx={{ borderRadius: 2 }}>
                        Por tu seguridad ocultamos automáticamente datos sensibles (
                        {ticket.guardrail.datos_ocultos.join(', ')}) antes de guardar tu solicitud.
                    </Alert>
                )}

                {selfResolved && (
                    <Alert severity='success' sx={{ borderRadius: 2 }}>
                        <strong>¡Excelente!</strong> Tu solicitud quedó cerrada por autoservicio y
                        liberamos el turno de soporte.
                    </Alert>
                )}

                <Box>
                    <Typography sx={{ fontWeight: 700, fontSize: '0.92rem', mb: 0.5 }}>
                        Pasos que puedes probar ahora
                    </Typography>
                    <Typography variant='body2' color='text.secondary'>
                        {ticket.mensaje_usuario}
                    </Typography>

                    <Box sx={receiptStyles.stepsContainer}>
                        {ticket.pasos_usuario.map((step, index) => {
                            const isDone = Boolean(checkedSteps[index]);
                            return (
                                <Box
                                    key={`${ticket.id}-step-${index}`}
                                    onClick={() => handleToggleStep(index)}
                                    sx={{
                                        px: 1.75,
                                        py: 1.25,
                                        borderRadius: 2,
                                        border: '1px solid',
                                        borderColor: isDone ? '#a7f3d0' : 'divider',
                                        backgroundColor: isDone ? '#ecfdf5' : '#ffffff',
                                        display: 'flex',
                                        alignItems: 'flex-start',
                                        gap: 1.25,
                                        cursor: 'pointer',
                                        transition: 'all 0.15s ease',
                                        '&:hover': {
                                            borderColor: isDone ? '#6ee7b7' : '#a5b4fc',
                                            backgroundColor: isDone ? '#ecfdf5' : '#f8fafc',
                                        },
                                    }}
                                >
                                    <Checkbox
                                        size='small'
                                        color='success'
                                        checked={isDone}
                                        sx={{ p: 0, mt: 0.2 }}
                                    />
                                    <Typography
                                        variant='body2'
                                        sx={{
                                            textDecoration: isDone ? 'line-through' : 'none',
                                            color: isDone ? '#047857' : 'text.primary',
                                            fontWeight: isDone ? 500 : 400,
                                        }}
                                    >
                                        {step}
                                    </Typography>
                                </Box>
                            );
                        })}
                    </Box>
                </Box>

                <Box
                    sx={{
                        p: 2,
                        borderRadius: 2,
                        backgroundColor: '#f8fafc',
                        border: '1px solid',
                        borderColor: 'divider',
                    }}
                >
                    <Typography
                        sx={{
                            fontSize: '0.75rem',
                            fontWeight: 700,
                            color: 'text.secondary',
                            textTransform: 'uppercase',
                            letterSpacing: '0.04em',
                            mb: 0.5,
                        }}
                    >
                        Por qué tiene esta prioridad
                    </Typography>
                    <Typography variant='body2' color='text.secondary'>
                        {ticket.explicacion_prioridad}
                    </Typography>
                </Box>
            </Box>

            <Box sx={receiptStyles.footer}>
                <Box
                    sx={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 0.75,
                        color: 'text.secondary',
                        fontSize: '0.82rem',
                    }}
                >
                    <AccessTimeRounded sx={{ fontSize: 17, color: 'primary.main' }} />
                    <span>
                        Tiempo estimado de atención: <strong>{ticket.tiempo_estimado}</strong>
                    </span>
                </Box>

                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                    {!selfResolved && canSelfResolve && (
                        <Button
                            variant='outlined'
                            color='success'
                            startIcon={<TaskAltRounded fontSize='small' />}
                            disabled={selfServiceMutation.isPending}
                            onClick={handleSelfServiceClose}
                        >
                            {selfServiceMutation.isPending
                                ? 'Cerrando...'
                                : '¡Me funcionó! Cerrar solicitud'}
                        </Button>
                    )}

                    <Button
                        variant='contained'
                        startIcon={<AddRounded fontSize='small' />}
                        onClick={onReportAnother}
                    >
                        Nueva solicitud
                    </Button>
                </Box>
            </Box>
        </Paper>
    );
};

export default TicketReceiptCard;
