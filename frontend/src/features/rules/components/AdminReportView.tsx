/**
 * Reporte Operativo del Panel Admin (/admin/reporte).
 * Muestra métricas visuales por prioridad, categoría, resolución y reglas deterministas activadas.
 */
import React, { useCallback, useMemo } from 'react';
import {
    Box,
    Button,
    Grid,
    Paper,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
    Typography,
} from '@mui/material';
import {
    AlarmRounded,
    CheckCircleOutlineRounded,
    ConfirmationNumberOutlined,
    SentimentSatisfiedAltRounded,
    DownloadRounded,
    GppMaybeOutlined,
    ShieldOutlined,
} from '@mui/icons-material';
import { useSuspenseQueries } from '@tanstack/react-query';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { useAppStore } from '@/hooks/useAppStore';
import { ticketsApi } from '~features/tickets/api/ticketsApi';
import {
    CATEGORY_PALETTE,
    PRIORITY_PALETTE,
    PriorityBadge,
    RuleCodeTag,
} from '~features/tickets/components/PriorityBadge';
import {
    CATEGORY_LABELS,
    PRIORITY_LABELS,
} from '~features/tickets/helpers/ticketHelpers';
import type { TicketCategory, TicketPriority } from '~types';
import { rulesApi } from '../api/rulesApi';

const PRIORITIES_ORDER: TicketPriority[] = ['critica', 'alta', 'media', 'baja'];
const CATEGORIES_ORDER: TicketCategory[] = [
    'seguridad',
    'red',
    'servidores',
    'cuentas',
    'correo',
    'equipos',
];

interface StatCardProps {
    label: string;
    value: string | number;
    subtitle: string;
    iconBg: string;
    iconColor: string;
    Icon: React.ElementType;
}

const StatCard: React.FC<StatCardProps> = ({
    label,
    value,
    subtitle,
    iconBg,
    iconColor,
    Icon,
}) => (
    <Paper sx={{ p: 2.5, height: '100%', display: 'flex', alignItems: 'center', gap: 2 }}>
        <Box
            sx={{
                width: 48,
                height: 48,
                borderRadius: '12px',
                backgroundColor: iconBg,
                color: iconColor,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
            }}
        >
            <Icon sx={{ fontSize: 24 }} />
        </Box>
        <Box>
            <Typography sx={{ fontSize: '0.78rem', fontWeight: 600, color: 'text.secondary' }}>
                {label}
            </Typography>
            <Typography sx={{ fontSize: '1.55rem', fontWeight: 800, lineHeight: 1.2 }}>
                {value}
            </Typography>
            <Typography sx={{ fontSize: '0.74rem', color: 'text.secondary' }}>
                {subtitle}
            </Typography>
        </Box>
    </Paper>
);

export const AdminReportView: React.FC = () => {
    const liveRefreshEnabled = useAppStore((state) => state.liveRefreshEnabled);

    const [ticketsQuery, rulesQuery] = useSuspenseQueries({
        queries: [
            {
                queryKey: ['tickets', 'list'],
                queryFn: () => ticketsApi.getTickets(),
                staleTime: 2000,
                refetchInterval: liveRefreshEnabled ? 4000 : false,
                refetchIntervalInBackground: false,
            },
            {
                queryKey: ['rules'],
                queryFn: () => rulesApi.getRules(),
                staleTime: 10 * 60 * 1000,
            },
        ],
    });

    const tickets = ticketsQuery.data.tickets;
    const resumen = ticketsQuery.data.resumen;
    const rules = rulesQuery.data;

    const metrics = useMemo(() => {
        const total = tickets.length;
        const triggeredCount = tickets.filter((t) => Boolean(t.regla_activada)).length;
        const selfServiceCount = tickets.filter((t) => Boolean(t.resuelto_por_usuario)).length;
        const resolvedCount = resumen?.resueltos ?? 0;
        const resolutionRate = total > 0 ? Math.round((resolvedCount / total) * 100) : 0;

        const byPriority: Record<TicketPriority, number> = {
            critica: 0,
            alta: 0,
            media: 0,
            baja: 0,
        };

        const byCategory: Record<TicketCategory, number> = {
            seguridad: 0,
            red: 0,
            servidores: 0,
            cuentas: 0,
            correo: 0,
            equipos: 0,
        };

        const byRuleId: Record<string, number> = {};

        for (const t of tickets) {
            if (t.prioridad in byPriority) {
                byPriority[t.prioridad] += 1;
            }
            if (t.categoria in byCategory) {
                byCategory[t.categoria] += 1;
            }
            if (t.regla_activada?.id) {
                byRuleId[t.regla_activada.id] = (byRuleId[t.regla_activada.id] ?? 0) + 1;
            }
        }

        return {
            total,
            triggeredCount,
            selfServiceCount,
            resolvedCount,
            resolutionRate,
            byPriority,
            byCategory,
            byRuleId,
        };
    }, [resumen?.resueltos, tickets]);

    const handleExportCsv = useCallback((): void => {
        const escapeCell = (val: unknown): string => {
            const str = String(val ?? '');
            return `"${str.replace(/"/g, '""')}"`;
        };
        const headers = [
            'ID',
            'Fecha',
            'Solicitante',
            'Correo',
            'Categoría',
            'Prioridad',
            'Estado',
            'Regla Activada',
            'Incidente Masivo',
            'Resumen',
            'Notas Técnico',
        ];
        const rows = tickets.map((t) => [
            t.id,
            t.creado_en,
            t.solicitante,
            t.correo_solicitante ?? '',
            t.categoria,
            t.prioridad,
            t.estado,
            t.regla_activada?.id ?? '',
            t.incidente_masivo?.id ?? '',
            t.titulo_resumen,
            t.notas_tecnico ?? '',
        ]);
        const csvContent =
            '\uFEFF' +
            [headers, ...rows].map((row) => row.map(escapeCell).join(',')).join('\r\n');
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `triageti-reporte-${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
    }, [tickets]);

    return (
        <Box sx={{ maxWidth: 1160, mx: 'auto', px: { xs: 2, md: 4 }, py: 3.5 }}>
            <Box
                sx={{
                    mb: 3,
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: 2,
                    flexWrap: 'wrap',
                }}
            >
                <Box>
                    <Typography variant='h4'>Reporte Operativo</Typography>
                    <Typography variant='body2' color='text.secondary'>
                        Resumen en tiempo real de volumen, prioridades, categorías y reglas
                        activadas.
                    </Typography>
                </Box>

                <Button
                    variant='outlined'
                    size='small'
                    startIcon={<DownloadRounded fontSize='small' />}
                    onClick={handleExportCsv}
                    disabled={tickets.length === 0}
                >
                    Exportar CSV
                </Button>
            </Box>

            {/* Tarjetas KPI */}
            <Grid container spacing={2} sx={{ mb: 3 }}>
                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='Tickets totales'
                        value={metrics.total}
                        subtitle={`${resumen?.abiertos ?? 0} abiertos · ${resumen?.en_curso ?? 0} en curso`}
                        iconBg='#eef2ff'
                        iconColor='#4f46e5'
                        Icon={ConfirmationNumberOutlined}
                    />
                </Grid>

                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='Críticos activos'
                        value={resumen?.criticos_activos ?? 0}
                        subtitle='Con aviso por correo SNS'
                        iconBg='#fff1f2'
                        iconColor='#e11d48'
                        Icon={GppMaybeOutlined}
                    />
                </Grid>

                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='Reglas disparadas'
                        value={metrics.triggeredCount}
                        subtitle={`De ${rules.length} reglas activas`}
                        iconBg='#f5f3ff'
                        iconColor='#7c3aed'
                        Icon={ShieldOutlined}
                    />
                </Grid>

                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='Resueltos'
                        value={`${metrics.resolutionRate}%`}
                        subtitle={`${metrics.resolvedCount} cerrados · ${metrics.selfServiceCount} autoservicio`}
                        iconBg='#ecfdf5'
                        iconColor='#059669'
                        Icon={CheckCircleOutlineRounded}
                    />
                </Grid>

                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='Satisfacción del usuario'
                        value={
                            resumen?.satisfaccion?.porcentaje != null
                                ? `${resumen.satisfaccion.porcentaje}%`
                                : '—'
                        }
                        subtitle={
                            resumen?.satisfaccion?.valoraciones
                                ? `👍 ${resumen.satisfaccion.positivas} · 👎 ${resumen.satisfaccion.negativas} (encuesta por SES)`
                                : 'Encuesta en el correo de cierre (SES)'
                        }
                        iconBg='#fefce8'
                        iconColor='#ca8a04'
                        Icon={SentimentSatisfiedAltRounded}
                    />
                </Grid>

                <Grid size={{ xs: 12, sm: 6, lg: 3 }}>
                    <StatCard
                        label='SLA vencidos escalados'
                        value={resumen?.sla_escalados_activos ?? 0}
                        subtitle='EventBridge Scheduler revisa cada 5 min'
                        iconBg='#fff7ed'
                        iconColor='#ea580c'
                        Icon={AlarmRounded}
                    />
                </Grid>

                <Grid size={{ xs: 12, lg: 6 }}>
                    <Paper sx={{ p: 2.25, height: '100%' }}>
                        <Typography variant='subtitle2' sx={{ fontWeight: 700, mb: 1 }}>
                            Lo que dicen los usuarios
                        </Typography>
                        {(resumen?.satisfaccion?.comentarios_recientes ?? []).length === 0 ? (
                            <Typography variant='body2' color='text.secondary'>
                                Aún no hay comentarios en las encuestas.
                            </Typography>
                        ) : (
                            (resumen?.satisfaccion?.comentarios_recientes ?? []).map((c) => (
                                <Typography key={c.ticket_id} variant='body2' sx={{ mb: 0.75 }}>
                                    {c.util ? '👍' : '👎'}{' '}
                                    <Box component='span' sx={{ fontFamily: MONO_FONT_FAMILY, fontSize: '0.75rem' }}>
                                        {c.ticket_id}
                                    </Box>{' '}
                                    «{c.comentario}»
                                </Typography>
                            ))
                        )}
                    </Paper>
                </Grid>
            </Grid>

            {/* Gráficas de barras por Prioridad y Categoría */}
            <Grid container spacing={2.5} sx={{ mb: 3.5 }}>
                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3, height: '100%' }}>
                        <Typography variant='h6' sx={{ mb: 2.25 }}>
                            Tickets por prioridad
                        </Typography>

                        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                            {PRIORITIES_ORDER.map((prio) => {
                                const count = metrics.byPriority[prio];
                                const pct =
                                    metrics.total > 0
                                        ? Math.round((count / metrics.total) * 100)
                                        : 0;
                                const colors = PRIORITY_PALETTE[prio];
                                return (
                                    <Box key={prio}>
                                        <Box
                                            sx={{
                                                display: 'flex',
                                                justifyContent: 'space-between',
                                                alignItems: 'center',
                                                mb: 0.75,
                                            }}
                                        >
                                            <PriorityBadge priority={prio} />
                                            <Typography
                                                sx={{
                                                    fontFamily: MONO_FONT_FAMILY,
                                                    fontSize: '0.78rem',
                                                    fontWeight: 600,
                                                }}
                                            >
                                                {count} ({pct}%)
                                            </Typography>
                                        </Box>
                                        <Box
                                            sx={{
                                                height: 9,
                                                borderRadius: '999px',
                                                backgroundColor: '#f1f5f9',
                                                overflow: 'hidden',
                                            }}
                                        >
                                            <Box
                                                sx={{
                                                    width: `${pct}%`,
                                                    height: '100%',
                                                    borderRadius: '999px',
                                                    backgroundColor: colors.bar,
                                                    transition: 'width 0.25s ease',
                                                }}
                                            />
                                        </Box>
                                    </Box>
                                );
                            })}
                        </Box>
                    </Paper>
                </Grid>

                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3, height: '100%' }}>
                        <Typography variant='h6' sx={{ mb: 2.25 }}>
                            Tickets por categoría
                        </Typography>

                        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.75 }}>
                            {CATEGORIES_ORDER.map((cat) => {
                                const count = metrics.byCategory[cat];
                                const pct =
                                    metrics.total > 0
                                        ? Math.round((count / metrics.total) * 100)
                                        : 0;
                                const cfg = CATEGORY_PALETTE[cat];
                                const IconComp = cfg.Icon;
                                return (
                                    <Box key={cat}>
                                        <Box
                                            sx={{
                                                display: 'flex',
                                                justifyContent: 'space-between',
                                                alignItems: 'center',
                                                mb: 0.55,
                                            }}
                                        >
                                            <Box
                                                sx={{
                                                    display: 'inline-flex',
                                                    alignItems: 'center',
                                                    gap: 0.85,
                                                    fontSize: '0.82rem',
                                                    fontWeight: 600,
                                                }}
                                            >
                                                <IconComp
                                                    sx={{ fontSize: 16, color: cfg.text }}
                                                />
                                                <span>
                                                    {CATEGORY_LABELS[cat] ??
                                                        PRIORITY_LABELS.baja}
                                                </span>
                                            </Box>
                                            <Typography
                                                sx={{
                                                    fontFamily: MONO_FONT_FAMILY,
                                                    fontSize: '0.78rem',
                                                    fontWeight: 600,
                                                }}
                                            >
                                                {count}
                                            </Typography>
                                        </Box>
                                        <Box
                                            sx={{
                                                height: 8,
                                                borderRadius: '999px',
                                                backgroundColor: '#f1f5f9',
                                                overflow: 'hidden',
                                            }}
                                        >
                                            <Box
                                                sx={{
                                                    width: `${pct}%`,
                                                    height: '100%',
                                                    borderRadius: '999px',
                                                    backgroundColor: cfg.bar,
                                                    transition: 'width 0.25s ease',
                                                }}
                                            />
                                        </Box>
                                    </Box>
                                );
                            })}
                        </Box>
                    </Paper>
                </Grid>
            </Grid>

            {/* Tabla de Reglas Deterministas */}
            <Paper sx={{ overflow: 'hidden' }}>
                <Box
                    sx={{
                        px: 3,
                        py: 2,
                        borderBottom: '1px solid',
                        borderColor: 'divider',
                        backgroundColor: '#f8fafc',
                    }}
                >
                    <Typography variant='h6'>Reglas deterministas configuradas</Typography>
                </Box>

                <TableContainer>
                    <Table size='small' aria-label='Actividad de reglas deterministas'>
                        <TableHead>
                            <TableRow>
                                <TableCell sx={{ fontWeight: 700, width: 190 }}>Código</TableCell>
                                <TableCell sx={{ fontWeight: 700, width: 250 }}>Regla</TableCell>
                                <TableCell sx={{ fontWeight: 700, width: 140 }}>
                                    Prioridad mínima
                                </TableCell>
                                <TableCell sx={{ fontWeight: 700, width: 120 }}>
                                    Activaciones
                                </TableCell>
                                <TableCell sx={{ fontWeight: 700 }}>Criterio</TableCell>
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {rules.map((rule) => {
                                const hits = metrics.byRuleId[rule.id] ?? 0;
                                return (
                                    <TableRow key={rule.id} hover>
                                        <TableCell sx={{ whiteSpace: 'nowrap', py: 1.4 }}>
                                            <RuleCodeTag ruleId={rule.id} />
                                        </TableCell>
                                        <TableCell sx={{ fontWeight: 600, py: 1.4 }}>
                                            {rule.nombre}
                                        </TableCell>
                                        <TableCell sx={{ whiteSpace: 'nowrap', py: 1.4 }}>
                                            <PriorityBadge priority={rule.prioridad_minima} />
                                        </TableCell>
                                        <TableCell sx={{ py: 1.4 }}>
                                            <Box
                                                component='span'
                                                sx={{
                                                    px: 1.1,
                                                    py: 0.2,
                                                    borderRadius: '999px',
                                                    fontFamily: MONO_FONT_FAMILY,
                                                    fontSize: '0.74rem',
                                                    fontWeight: 700,
                                                    backgroundColor:
                                                        hits > 0 ? '#eef2ff' : '#f1f5f9',
                                                    color: hits > 0 ? '#4338ca' : '#64748b',
                                                }}
                                            >
                                                {hits}
                                            </Box>
                                        </TableCell>
                                        <TableCell sx={{ color: 'text.secondary', py: 1.4 }}>
                                            {rule.motivo}
                                        </TableCell>
                                    </TableRow>
                                );
                            })}
                        </TableBody>
                    </Table>
                </TableContainer>
            </Paper>
        </Box>
    );
};

export default AdminReportView;
