/**
 * Superposición de carga que conserva dimensiones exactas del contenedor sin saltos de layout.
 */
import React from 'react';
import { Box, CircularProgress } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';

interface LoadingOverlayProps {
    /** Estado activo de carga */
    loading: boolean;
    /** Contenido envuelto */
    children: React.ReactNode;
}

const overlayStyles: Record<string, SxProps<Theme>> = {
    wrapper: {
        position: 'relative',
        width: '100%',
    },
    backdrop: {
        position: 'absolute',
        inset: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'rgba(255, 255, 255, 0.72)',
        zIndex: 10,
        borderRadius: 1,
    },
};

export const LoadingOverlay: React.FC<LoadingOverlayProps> = ({
    loading,
    children,
}) => {
    return (
        <Box sx={overlayStyles.wrapper}>
            {children}
            {loading && (
                <Box sx={overlayStyles.backdrop}>
                    <CircularProgress size={24} color='primary' />
                </Box>
            )}
        </Box>
    );
};

export default LoadingOverlay;
