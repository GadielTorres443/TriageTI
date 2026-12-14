/**
 * Panel derecho de trabajo del técnico con botones de estado con color semántico,
 * auditoría de reglas deterministas, pasos técnicos y comandos copiables.
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Collapse,
    Grid,
    IconButton,
    Paper,
    TextField,
    Tooltip,
    Typography,
} from '@mui/material';
import {
    ArrowBack,
    ContentCopy,
    ExpandLess,
    ExpandMore,
    OpenInNew,
    SaveOutlined,
} from '@mui/icons-material';
import { useNavigate } from '@tanstack/react-router';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';
import { formatFullDateTime } from '@/lib/formatters';
import type { Ticket, TicketStatus } from '~types';
import { calculateSlaStatus, PRIORITY_LABELS, STATUS_LABELS } from '../helpers/ticketHelpers';
import {
    useUpdateTicketNotes,
    useUpdateTicketStatus,
} from '../hooks/useTicketMutations';
import { CategoryBadge, PriorityBadge, RuleCodeTag } from './PriorityBadge';
import { detailPanelStyles } from './TicketDetailPanel.styles';
import { SimilarSolutionsCard } from './SimilarSolutionsCard';

const STATUS_OPTIONS: TicketStatus[] = ['abierto', 'en curso', 'resuelto'];

const STATUS_ACTIVE_COLOR: Record<TicketStatus, string> = {
    abierto: '#e11d48',
    'en curso': '#0284c7',
    resuelto: '#059669',
};

interface TicketDetailPanelProps {
    /** Ticket seleccionado */
    ticket: Ticket;
    /** Muestra botón de regreso */
    showBackButton?: boolean;
    /** Acción al regresar */
    onBack?: () => void;
    /** Oculta enlace directo */
    hidePermalinkButton?: boolean;
}

export const TicketDetailPanel: React.FC<TicketDetailPanelProps> = ({
    ticket,
    showBackButton = false,
    onBack,
    hidePermalinkButton = false,
}) => {
    const navigate = useNavigate();
    const { showInfo, showError } = useMuiSnackbar();
    const updateStatusMutation = useUpdateTicketStatus();
    const updateNotesMutation = useUpdateTicketNotes();
    const [showUserSteps, setShowUserSteps] = useState<boolean>(false);
    const [notesDraft, setNotesDraft] = useState<string>(ticket.notas_tecnico ?? '');

    useEffect(() => {
        setNotesDraft(ticket.notas_tecnico ?? '');
    }, [ticket.id, ticket.notas_tecnico]);

    const handleSaveNotes = useCallback((): void => {
        updateNotesMutation.mutate({
            ticketId: ticket.id,
            notasTecnico: notesDraft.trim(),
        });
    }, [notesDraft, ticket.id, updateNotesMutation]);

    const handleStatusChange = useCallback(
        (nextStatus: TicketStatus): void => {
            if (nextStatus === ticket.estado) {
                return;
            }
            updateStatusMutation.mutate({
                ticketId: ticket.id,
                estado: nextStatus,
            });
        },
        [ticket.estado, ticket.id, updateStatusMutation],
    );

    const handleCopyCommand = useCallback(
        async (command: string): Promise<void> => {
            try {
                await navigator.clipboard.writeText(command);
                showInfo('Comando copiado');
            } catch {
                showError('No se pudo copiar el comando');
            }
        },
        [showError, showInfo],
    );

    const handleToggleUserSteps = useCallback((): void => {
        setShowUserSteps((prev) => !prev);
    }, []);

    const handleOpenPermalink = useCallback((): void => {
        void navigate({
            to: '/admin/tickets/$ticketId',
            params: { ticketId: ticket.id },
        });
    }, [navigate, ticket.id]);

    const sla = calculateSlaStatus(ticket.creado_en, ticket.prioridad, ticket.estado);
    const rule = ticket.regla_activada;
    const ruleSummary = rule
        ? rule.modifico_prioridad
            ? `IA sugirió ${PRIORITY_LABELS[rule.prioridad_ia_original] ?? rule.prioridad_ia_original} → Regla elevó a ${PRIORITY_LABELS[ticket.prioridad]}`
            : `Confirmó piso mínimo (${PRIORITY_LABELS[ticket.prioridad]})`
        : '';

    return (
        <Box sx={detailPanelStyles.root}>
            <Box sx={detailPanelStyles.stickyBar}>
                <Box sx={detailPanelStyles.barLeft}>
                    {showBackButton && onBack && (
                        <Button
                            variant='outlined'
                            size='small'
                            startIcon={<ArrowBack fontSize='small' />}
                            onClick={onBack}
                            sx={{
                                py: 0.4,
                                px: 1.1,
                                display: hidePermalinkButton
                                    ? 'inline-flex'
                                    : { xs: 'inline-flex', md: 'none' },
                            }}
                        >
                            Tickets
                        </Button>
                    )}

                    <Typography component='span' sx={detailPanelStyles.ticketIdText}>
                        {ticket.id}
                    </Typography>

                    <CategoryBadge category={ticket.categoria} />

                    <Typography variant='body2' color='text.secondary' sx={{ fontSize: '0.78rem' }}>
                        Estimado:{' '}
                        <Box component='strong' sx={{ color: 'text.primary' }}>
                            {ticket.tiempo_estimado}
                        </Box>
                    </Typography>

                    {sla.tone !== 'closed' && (
                        <Box
                            component='span'
                            sx={{
                                px: 0.9,
                                py: 0.2,
                                borderRadius: '999px',
                                fontFamily: MONO_FONT_FAMILY,
                                fontSize: '0.7rem',
                                fontWeight: 700,
                                backgroundColor:
                                    sla.tone === 'breached'
                                        ? '#fff1f2'
                                        : sla.tone === 'warn'
                                          ? '#fff7ed'
                                          : '#ecfdf5',
                                color:
                                    sla.tone === 'breached'
                                        ? '#be123c'
                                        : sla.tone === 'warn'
                                          ? '#c2410c'
                                          : '#047857',
                            }}
                        >
                            {sla.label}
                        </Box>
                    )}

                    {ticket.resuelto_por_usuario && (
                        <Box
                            component='span'
                            sx={{
                                px: 0.9,
                                py: 0.2,
                                borderRadius: '999px',
                                fontSize: '0.7rem',
                                fontWeight: 700,
                                backgroundColor: '#ecfdf5',
                                color: '#047857',
                                border: '1px solid #a7f3d0',
                            }}
                        >
                            Autoservicio
                        </Box>
                    )}

                    {!hidePermalinkButton && (
                        <Tooltip title='Abrir ficha individual'>
                            <IconButton
                                size='small'
                                onClick={handleOpenPermalink}
                                aria-label='Abrir ficha individual'
                            >
                                <OpenInNew sx={{ fontSize: 15 }} />
                            </IconButton>
                        </Tooltip>
                    )}
                </Box>

                <Box
                    role='group'
                    aria-label='Cambiar estado del ticket'
                    sx={detailPanelStyles.segmentedGroup}
                >
                    {STATUS_OPTIONS.map((statusOption, index) => {
                        const isActive = ticket.estado === statusOption;
                        const activeColor = STATUS_ACTIVE_COLOR[statusOption];
                        return (
                            <Box
                                key={statusOption}
                                component='button'
                                type='button'
                                disabled={updateStatusMutation.isPending}
                                onClick={() => handleStatusChange(statusOption)}
                                sx={{
                                    appearance: 'none',
                                    border: 'none',
                                    borderRight:
                                        index < STATUS_OPTIONS.length - 1
                                            ? '1px solid #e2e8f0'
                                            : 'none',
                                    px: 1.5,
                                    py: 0.65,
                                    cursor: 'pointer',
                                    fontFamily: 'inherit',
                                    fontSize: '0.77rem',
                                    fontWeight: isActive ? 700 : 500,
                                    backgroundColor: isActive ? activeColor : 'transparent',
                                    color: isActive ? '#ffffff' : 'text.secondary',
                                    transition: 'background-color 0.12s ease',
                                    '&:hover:not(:disabled)': {
                                        backgroundColor: isActive ? activeColor : '#f1f5f9',
                                        color: isActive ? '#ffffff' : 'text.primary',
                                    },
                                }}
                            >
                                {STATUS_LABELS[statusOption]}
                            </Box>
                        );
                    })}
                </Box>
            </Box>

            <Box sx={detailPanelStyles.contentWrap}>
                <Typography variant='h4'>{ticket.titulo_resumen}</Typography>
                <Typography sx={detailPanelStyles.subMeta}>
                    <strong>{ticket.solicitante}</strong>
                    {ticket.correo_solicitante ? ` · ${ticket.correo_solicitante}` : ''} ·{' '}
                    {formatFullDateTime(ticket.creado_en)}
                </Typography>

                <Box
                    sx={{
                        ...detailPanelStyles.userQuoteBox,
                        backgroundColor: '#f8fafc',
                        borderLeft: '3px solid #4f46e5',
                    }}
                >
                    <Typography sx={detailPanelStyles.sectionLabel}>
                        Reporte del usuario
                    </Typography>
                    <Typography variant='body1' sx={{ whiteSpace: 'pre-wrap' }}>
                        {ticket.descripcion}
                    </Typography>
                </Box>

                {ticket.incidente_masivo && (
                    <Alert severity='error' variant='outlined' sx={{ mb: 2 }}>
                        <strong>Incidente masivo {ticket.incidente_masivo.id}</strong>:{' '}
                        {ticket.incidente_masivo.usuarios} usuarios reportaron un problema
                        parecido. Tickets agrupados: {ticket.incidente_masivo.tickets.join(', ')}.
                    </Alert>
                )}
                {ticket.sla_escalado && ticket.estado !== 'resuelto' && (
                    <Alert severity='error' sx={{ mb: 2 }}>
                        <strong>SLA vencido y escalado.</strong> Seguía abierto fuera de su SLA;
                        Amazon EventBridge Scheduler avisó a guardia por SNS
                        {ticket.sla_escalado_en
                            ? ` (${formatFullDateTime(ticket.sla_escalado_en)})`
                            : ''}
                        .
                    </Alert>
                )}
                {ticket.valoracion && (
                    <Alert severity={ticket.valoracion.util ? 'success' : 'warning'} variant='outlined' sx={{ mb: 2 }}>
                        <strong>
                            Valoración del usuario: {ticket.valoracion.util ? '👍 le ayudamos' : '👎 no quedó satisfecho'}
                        </strong>
                        {ticket.valoracion.comentario ? ` — «${ticket.valoracion.comentario}»` : ''}
                    </Alert>
                )}
                {ticket.estado !== 'resuelto' && (
                    <SimilarSolutionsCard
                        ticketId={ticket.id}
                        onUseSolution={(text: string): void =>
                            setNotesDraft((prev) => (prev.trim() ? `${prev.trim()}\n\n${text}` : text).slice(0, 2000))
                        }
                    />
                )}
                {ticket.guardrail?.ataque_prompt && (
                    <Alert severity='warning' variant='outlined' sx={{ mb: 2 }}>
                        <strong>Posible inyección de prompt.</strong> El reporte intentaba dar
                        órdenes al asistente: no se envió al modelo y se clasificó con las
                        reglas fijas.
                    </Alert>
                )}
                {ticket.guardrail && ticket.guardrail.datos_ocultos.length > 0 && (
                    <Alert severity='info' variant='outlined' sx={{ mb: 2 }}>
                        <strong>
                            {ticket.guardrail.fuente === 'bedrock-guardrails'
                                ? 'Amazon Bedrock Guardrails'
                                : 'Filtro de datos sensibles'}
                        </strong>{' '}
                        ocultó antes de guardar: {ticket.guardrail.datos_ocultos.join(', ')}.
                    </Alert>
                )}

                <Grid container spacing={2}>
                    <Grid size={{ xs: 12, md: 6 }}>
                        <Paper sx={detailPanelStyles.auditCard}>
                            <Typography sx={{ ...detailPanelStyles.sectionLabel, mb: 0 }}>
                                Prioridad asignada
                            </Typography>
                            <PriorityBadge priority={ticket.prioridad} />
                            <Typography variant='body2' color='text.secondary'>
                                {ticket.explicacion_prioridad}
                            </Typography>
                            {ticket.prioridad === 'critica' && (
                                <Typography sx={detailPanelStyles.snsNotice}>
                                    {ticket.alerta_sns_enviada
                                        ? 'Aviso enviado por correo a guardia (SNS).'
                                        : 'Aviso por correo a guardia activado (SNS).'}
                                </Typography>
                            )}
                        </Paper>
                    </Grid>

                    <Grid size={{ xs: 12, md: 6 }}>
                        <Paper
                            sx={{
                                ...detailPanelStyles.auditCard,
                                backgroundColor: rule ? '#eef2ff' : 'background.paper',
                                borderColor: rule ? '#c7d2fe' : 'divider',
                            }}
                        >
                            <Typography sx={{ ...detailPanelStyles.sectionLabel, mb: 0 }}>
                                Regla determinista
                            </Typography>
                            {rule ? (
                                <>
                                    <Box
                                        sx={{
                                            display: 'flex',
                                            alignItems: 'center',
                                            gap: 0.85,
                                            flexWrap: 'wrap',
                                        }}
                                    >
                                        <RuleCodeTag ruleId={rule.id} />
                                        <Typography sx={{ fontSize: '0.84rem', fontWeight: 700 }}>
                                            {rule.nombre}
                                        </Typography>
                                    </Box>
                                    <Typography variant='body2' color='text.secondary'>
                                        {ruleSummary}. {rule.motivo}
                                    </Typography>
                                </>
                            ) : (
                                <>
                                    <Typography sx={{ fontSize: '0.84rem', fontWeight: 600 }}>
                                        Sin regla fija activada
                                    </Typography>
                                    <Typography variant='body2' color='text.secondary'>
                                        Clasificado directamente por el modelo de IA.
                                    </Typography>
                                </>
                            )}
                        </Paper>
                    </Grid>
                </Grid>

                <Box sx={detailPanelStyles.sectionBlock}>
                    <Typography sx={detailPanelStyles.sectionLabel}>
                        Pasos para el técnico
                    </Typography>
                    <Box component='ol' sx={detailPanelStyles.orderedList}>
                        {ticket.pasos_tecnico.map((step, index) => (
                            <Typography
                                component='li'
                                key={`${ticket.id}-tech-${index}`}
                                variant='body1'
                            >
                                {step}
                            </Typography>
                        ))}
                    </Box>
                </Box>

                <Box sx={detailPanelStyles.sectionBlock}>
                    <Typography sx={detailPanelStyles.sectionLabel}>
                        Comandos sugeridos
                    </Typography>
                    {ticket.comandos_sugeridos.length === 0 ? (
                        <Typography variant='body2' color='text.secondary'>
                            Sin comandos requeridos.
                        </Typography>
                    ) : (
                        ticket.comandos_sugeridos.map((cmd, idx) => (
                            <Box
                                key={`${ticket.id}-cmd-${idx}`}
                                sx={detailPanelStyles.commandCard}
                            >
                                <Box sx={detailPanelStyles.commandHeader}>
                                    <Typography sx={{ fontSize: '0.76rem', color: '#cbd5e1' }}>
                                        {cmd.descripcion}
                                    </Typography>
                                    <Button
                                        size='small'
                                        variant='outlined'
                                        startIcon={<ContentCopy sx={{ fontSize: 13 }} />}
                                        onClick={() => {
                                            void handleCopyCommand(cmd.comando);
                                        }}
                                        sx={{
                                            py: 0.2,
                                            px: 1,
                                            minWidth: 'auto',
                                            fontFamily: MONO_FONT_FAMILY,
                                            fontSize: '0.7rem',
                                            color: '#e2e8f0',
                                            borderColor: '#475569',
                                            '&:hover': {
                                                borderColor: '#94a3b8',
                                                backgroundColor: '#334155',
                                            },
                                        }}
                                    >
                                        Copiar
                                    </Button>
                                </Box>
                                <Box component='pre' sx={detailPanelStyles.commandCode}>
                                    {cmd.comando}
                                </Box>
                            </Box>
                        ))
                    )}
                </Box>

                <Box sx={detailPanelStyles.sectionBlock}>
                    <Typography sx={detailPanelStyles.sectionLabel}>
                        Notas internas del técnico
                    </Typography>
                    <TextField
                        value={notesDraft}
                        onChange={(e) => setNotesDraft(e.target.value)}
                        placeholder='Registra aquí el diagnóstico, acciones aplicadas o causa raíz...'
                        multiline
                        minRows={2}
                        maxRows={6}
                        size='small'
                        fullWidth
                        slotProps={{ htmlInput: { maxLength: 2000 } }}
                    />
                    <Box
                        sx={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            mt: 1,
                        }}
                    >
                        <Typography sx={{ fontSize: '0.73rem', color: 'text.secondary' }}>
                            Visible únicamente en el Panel Admin
                        </Typography>
                        <Button
                            size='small'
                            variant='outlined'
                            startIcon={<SaveOutlined fontSize='small' />}
                            disabled={
                                updateNotesMutation.isPending ||
                                notesDraft.trim() === (ticket.notas_tecnico ?? '').trim()
                            }
                            onClick={handleSaveNotes}
                        >
                            {updateNotesMutation.isPending ? 'Guardando...' : 'Guardar nota'}
                        </Button>
                    </Box>
                </Box>

                <Box sx={detailPanelStyles.userReplyBox}>
                    <Box
                        onClick={handleToggleUserSteps}
                        sx={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            cursor: 'pointer',
                        }}
                    >
                        <Typography sx={{ fontSize: '0.82rem', fontWeight: 700 }}>
                            Pasos enviados al usuario ({ticket.pasos_usuario.length})
                        </Typography>
                        {showUserSteps ? (
                            <ExpandLess fontSize='small' />
                        ) : (
                            <ExpandMore fontSize='small' />
                        )}
                    </Box>

                    <Collapse in={showUserSteps}>
                        <Box component='ol' sx={{ ...detailPanelStyles.orderedList, mt: 1.5 }}>
                            {ticket.pasos_usuario.map((step, idx) => (
                                <Typography
                                    component='li'
                                    key={`${ticket.id}-user-${idx}`}
                                    variant='body2'
                                    color='text.secondary'
                                >
                                    {step}
                                </Typography>
                            ))}
                        </Box>
                    </Collapse>
                </Box>
            </Box>
        </Box>
    );
};

export default TicketDetailPanel;
