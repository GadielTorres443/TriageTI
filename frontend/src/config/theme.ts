/**
 * Tema moderno y colorido en MUI v7 para TriageTI.
 * Paleta Índigo + Cian + colores semánticos vivos con superficies suaves y agradables.
 */
import { createTheme } from '@mui/material/styles';

export const MONO_FONT_FAMILY =
    '"IBM Plex Mono", ui-monospace, SFMono-Regular, Consolas, monospace';

export const SANS_FONT_FAMILY =
    '"Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

export const appTheme = createTheme({
    palette: {
        mode: 'light',
        primary: {
            main: '#4f46e5',
            light: '#eef2ff',
            dark: '#3730a3',
            contrastText: '#ffffff',
        },
        secondary: {
            main: '#0891b2',
            light: '#ecfeff',
            dark: '#0e7490',
            contrastText: '#ffffff',
        },
        error: {
            main: '#e11d48',
            light: '#fff1f2',
            dark: '#be123c',
        },
        warning: {
            main: '#ea580c',
            light: '#fff7ed',
            dark: '#c2410c',
        },
        info: {
            main: '#0284c7',
            light: '#f0f9ff',
            dark: '#0369a1',
        },
        success: {
            main: '#059669',
            light: '#ecfdf5',
            dark: '#047857',
        },
        background: {
            default: '#f4f7fb',
            paper: '#ffffff',
        },
        text: {
            primary: '#0f172a',
            secondary: '#475569',
        },
        divider: '#e2e8f0',
    },
    shape: {
        borderRadius: 10,
    },
    typography: {
        fontFamily: SANS_FONT_FAMILY,
        fontSize: 14,
        h4: {
            fontSize: '1.45rem',
            fontWeight: 700,
            letterSpacing: '-0.02em',
        },
        h5: {
            fontSize: '1.15rem',
            fontWeight: 700,
            letterSpacing: '-0.015em',
        },
        h6: {
            fontSize: '1rem',
            fontWeight: 700,
            letterSpacing: '-0.01em',
        },
        subtitle2: {
            fontSize: '0.76rem',
            fontWeight: 700,
            letterSpacing: '0.04em',
        },
        body1: {
            fontSize: '0.92rem',
            lineHeight: 1.55,
        },
        body2: {
            fontSize: '0.84rem',
            lineHeight: 1.5,
        },
        button: {
            textTransform: 'none',
            fontWeight: 600,
            fontSize: '0.86rem',
        },
    },
    components: {
        MuiCssBaseline: {
            styleOverrides: {
                'html, body, #root': {
                    height: '100%',
                    backgroundColor: '#f4f7fb',
                    color: '#0f172a',
                },
            },
        },
        MuiPaper: {
            defaultProps: {
                elevation: 0,
            },
            styleOverrides: {
                root: {
                    backgroundImage: 'none',
                    border: '1px solid #e2e8f0',
                    boxShadow: '0 1px 3px rgba(15, 23, 42, 0.04)',
                },
            },
        },
        MuiButton: {
            defaultProps: {
                disableElevation: true,
            },
            styleOverrides: {
                root: {
                    borderRadius: 8,
                    padding: '8px 16px',
                },
                containedPrimary: {
                    background: 'linear-gradient(135deg, #4f46e5 0%, #4338ca 100%)',
                    '&:hover': {
                        background: 'linear-gradient(135deg, #4338ca 0%, #3730a3 100%)',
                    },
                },
                outlined: {
                    borderColor: '#cbd5e1',
                    '&:hover': {
                        borderColor: '#4f46e5',
                        backgroundColor: '#eef2ff',
                    },
                },
            },
        },
        MuiOutlinedInput: {
            styleOverrides: {
                root: {
                    backgroundColor: '#ffffff',
                    borderRadius: 8,
                    '& .MuiOutlinedInput-notchedOutline': {
                        borderColor: '#cbd5e1',
                    },
                    '&:hover .MuiOutlinedInput-notchedOutline': {
                        borderColor: '#94a3b8',
                    },
                    '&.Mui-focused .MuiOutlinedInput-notchedOutline': {
                        borderColor: '#4f46e5',
                        borderWidth: 2,
                    },
                },
            },
        },
        MuiDialog: {
            styleOverrides: {
                paper: {
                    border: '1px solid #e2e8f0',
                    boxShadow: '0 20px 45px rgba(15, 23, 42, 0.16)',
                },
            },
        },
    },
});
