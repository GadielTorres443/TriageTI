/**
 * Estilos separados (>100 líneas) para la bandeja de tickets en el Panel Admin.
 */
import type { SxProps, Theme } from '@mui/material';

export const supportInboxStyles: Record<string, SxProps<Theme>> = {
    pageWrap: {
        height: { xs: 'auto', md: '100vh' },
        display: 'flex',
        flexDirection: 'column',
        overflow: { md: 'hidden' },
    },
    kpiStrip: {
        px: { xs: 2, md: 3 },
        py: 1.4,
        backgroundColor: 'background.paper',
        borderBottom: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 2,
        flexWrap: 'wrap',
    },
    kpiPillsGroup: {
        display: 'flex',
        alignItems: 'center',
        gap: 1.25,
        flexWrap: 'wrap',
    },
    deskGrid: {
        flex: 1,
        minHeight: 0,
        backgroundColor: 'background.paper',
    },
    leftColumn: {
        borderRight: { xs: 'none', md: '1px solid' },
        borderColor: { md: 'divider' },
        height: { xs: 'auto', md: '100%' },
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        backgroundColor: 'background.paper',
    },
    rightColumn: {
        height: { xs: 'auto', md: '100%' },
        overflow: 'hidden',
        backgroundColor: 'background.paper',
    },
    toolbar: {
        px: 1.75,
        pt: 1.5,
        pb: 1.25,
        borderBottom: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        flexDirection: 'column',
        gap: 1.1,
    },
    tabsRow: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 0.5,
    },
    filterButtonsGroup: {
        display: 'flex',
        alignItems: 'center',
        gap: 0.25,
        flexWrap: 'wrap',
    },
    scrollableQueue: {
        flex: 1,
        overflowY: 'auto',
    },
    emptyBox: {
        p: 5,
        textAlign: 'center',
        color: 'text.secondary',
    },
    detailEmptyBox: {
        height: '100%',
        minHeight: 360,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        p: 4,
        textAlign: 'center',
        color: 'text.secondary',
    },
};
