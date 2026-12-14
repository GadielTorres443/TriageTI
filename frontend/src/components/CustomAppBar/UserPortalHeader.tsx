/**
 * Encabezado limpio y amigable exclusivo para el Portal del Usuario (/).
 * Sin ningún enlace ni botón hacia el Panel Admin (que se abre en su propia pestaña /admin).
 */
import React from 'react';
import { Box, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { SupportAgent } from '@mui/icons-material';

const headerStyles: Record<string, SxProps<Theme>> = {
    bar: {
        height: 62,
        px: { xs: 2, md: 4 },
        backgroundColor: 'rgba(255, 255, 255, 0.88)',
        backdropFilter: 'blur(10px)',
        borderBottom: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        position: 'sticky',
        top: 0,
        zIndex: 100,
    },
    brandGroup: {
        display: 'flex',
        alignItems: 'center',
        gap: 1.25,
    },
    logoIcon: {
        width: 36,
        height: 36,
        borderRadius: '10px',
        background: 'linear-gradient(135deg, #4f46e5 0%, #0284c7 100%)',
        color: '#ffffff',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 4px 10px rgba(79, 70, 229, 0.25)',
    },
};

export const UserPortalHeader: React.FC = () => {
    return (
        <Box component='header' sx={headerStyles.bar}>
            <Box sx={headerStyles.brandGroup}>
                <Box sx={headerStyles.logoIcon}>
                    <SupportAgent sx={{ fontSize: 20 }} />
                </Box>
                <Box>
                    <Typography
                        sx={{
                            fontWeight: 800,
                            fontSize: '1.02rem',
                            letterSpacing: '-0.02em',
                            lineHeight: 1.15,
                        }}
                    >
                        TriageTI
                    </Typography>
                    <Typography sx={{ fontSize: '0.73rem', color: 'text.secondary' }}>
                        Centro de Ayuda TI
                    </Typography>
                </Box>
            </Box>
        </Box>
    );
};

export default UserPortalHeader;
