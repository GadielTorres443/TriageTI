/**
 * Etiquetas visuales con color e iconografía limpia para prioridad, categoría, regla y estado.
 */
import React from 'react';
import { Box, Typography } from '@mui/material';
import {
    DevicesOutlined,
    DnsOutlined,
    MailOutline,
    RouterOutlined,
    ShieldOutlined,
    VpnKeyOutlined,
} from '@mui/icons-material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import type { TicketCategory, TicketPriority, TicketStatus } from '~types';
import {
    CATEGORY_LABELS,
    PRIORITY_LABELS,
    STATUS_LABELS,
} from '../helpers/ticketHelpers';

export const PRIORITY_PALETTE: Record<
    TicketPriority,
    { bg: string; border: string; text: string; dot: string; bar: string }
> = {
    critica: {
        bg: '#fff1f2',
        border: '#fecdd3',
        text: '#be123c',
        dot: '#e11d48',
        bar: '#e11d48',
    },
    alta: {
        bg: '#fff7ed',
        border: '#fed7aa',
        text: '#c2410c',
        dot: '#ea580c',
        bar: '#ea580c',
    },
    media: {
        bg: '#f0f9ff',
        border: '#bae6fd',
        text: '#0369a1',
        dot: '#0284c7',
        bar: '#0284c7',
    },
    baja: {
        bg: '#f0fdfa',
        border: '#99f6e4',
        text: '#0f766e',
        dot: '#0d9488',
        bar: '#0d9488',
    },
};

export const CATEGORY_PALETTE: Record<
    TicketCategory,
    { bg: string; border: string; text: string; bar: string; Icon: React.ElementType }
> = {
    seguridad: {
        bg: '#f5f3ff',
        border: '#ddd6fe',
        text: '#6d28d9',
        bar: '#7c3aed',
        Icon: ShieldOutlined,
    },
    red: {
        bg: '#ecfeff',
        border: '#a5f3fc',
        text: '#0e7490',
        bar: '#0891b2',
        Icon: RouterOutlined,
    },
    servidores: {
        bg: '#eef2ff',
        border: '#c7d2fe',
        text: '#4338ca',
        bar: '#4f46e5',
        Icon: DnsOutlined,
    },
    cuentas: {
        bg: '#fffbeb',
        border: '#fde68a',
        text: '#b45309',
        bar: '#d97706',
        Icon: VpnKeyOutlined,
    },
    correo: {
        bg: '#eff6ff',
        border: '#bfdbfe',
        text: '#1d4ed8',
        bar: '#2563eb',
        Icon: MailOutline,
    },
    equipos: {
        bg: '#f0fdf4',
        border: '#bbf7d0',
        text: '#15803d',
        bar: '#16a34a',
        Icon: DevicesOutlined,
    },
};

const STATUS_STYLE: Record<TicketStatus, { dot: string; bg: string; text: string }> = {
    abierto: { dot: '#e11d48', bg: '#fff1f2', text: '#be123c' },
    'en curso': { dot: '#0284c7', bg: '#f0f9ff', text: '#0369a1' },
    resuelto: { dot: '#059669', bg: '#ecfdf5', text: '#047857' },
};

interface PriorityBadgeProps {
    /** Nivel de prioridad */
    priority: TicketPriority;
    /** Prefijo opcional */
    prefix?: string;
}

export const PriorityBadge: React.FC<PriorityBadgeProps> = ({ priority, prefix }) => {
    const colors = PRIORITY_PALETTE[priority] ?? PRIORITY_PALETTE.baja;
    const label = PRIORITY_LABELS[priority] ?? priority;

    return (
        <Box
            component='span'
            sx={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 0.75,
                px: 1.1,
                py: 0.3,
                borderRadius: '999px',
                border: '1px solid',
                borderColor: colors.border,
                backgroundColor: colors.bg,
                color: colors.text,
                fontSize: '0.73rem',
                fontWeight: 700,
                lineHeight: 1.35,
                whiteSpace: 'nowrap',
            }}
        >
            <Box
                component='span'
                sx={{
                    width: 6,
                    height: 6,
                    borderRadius: '50%',
                    backgroundColor: colors.dot,
                    flexShrink: 0,
                }}
            />
            <span>{prefix ? `${prefix} ${label}` : label}</span>
        </Box>
    );
};

interface CategoryBadgeProps {
    /** Categoría funcional del ticket */
    category: TicketCategory;
}

export const CategoryBadge: React.FC<CategoryBadgeProps> = ({ category }) => {
    const cfg = CATEGORY_PALETTE[category] ?? CATEGORY_PALETTE.equipos;
    const IconComponent = cfg.Icon;

    return (
        <Box
            component='span'
            sx={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 0.6,
                px: 1,
                py: 0.3,
                borderRadius: '999px',
                border: '1px solid',
                borderColor: cfg.border,
                backgroundColor: cfg.bg,
                color: cfg.text,
                fontSize: '0.73rem',
                fontWeight: 600,
                lineHeight: 1.35,
                whiteSpace: 'nowrap',
            }}
        >
            <IconComponent sx={{ fontSize: 13 }} />
            <span>{CATEGORY_LABELS[category] ?? category}</span>
        </Box>
    );
};

interface RuleCodeTagProps {
    /** Código de la regla determinista */
    ruleId: string;
}

export const RuleCodeTag: React.FC<RuleCodeTagProps> = ({ ruleId }) => {
    return (
        <Box
            component='span'
            sx={{
                display: 'inline-flex',
                alignItems: 'center',
                px: 0.85,
                py: 0.2,
                borderRadius: '6px',
                border: '1px solid #c7d2fe',
                backgroundColor: '#eef2ff',
                color: '#4338ca',
                fontFamily: MONO_FONT_FAMILY,
                fontSize: '0.69rem',
                fontWeight: 600,
                lineHeight: 1.4,
                whiteSpace: 'nowrap',
            }}
        >
            {ruleId}
        </Box>
    );
};

interface StatusIndicatorProps {
    /** Estado actual del ticket */
    status: TicketStatus;
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({ status }) => {
    const st = STATUS_STYLE[status] ?? STATUS_STYLE.abierto;

    return (
        <Box
            component='span'
            sx={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 0.65,
                px: 0.9,
                py: 0.2,
                borderRadius: '999px',
                backgroundColor: st.bg,
                color: st.text,
                whiteSpace: 'nowrap',
            }}
        >
            <Box
                component='span'
                sx={{
                    width: 6,
                    height: 6,
                    borderRadius: '50%',
                    backgroundColor: st.dot,
                }}
            />
            <Typography component='span' sx={{ fontSize: '0.72rem', fontWeight: 600 }}>
                {STATUS_LABELS[status] ?? status}
            </Typography>
        </Box>
    );
};

export default PriorityBadge;
