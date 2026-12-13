/**
 * Constantes técnicas de arquitectura AWS mostradas en la referencia del motor.
 */
import type { AwsServiceItem } from '../types';

export const AWS_ARCHITECTURE_SERVICES: AwsServiceItem[] = [
    {
        servicio: 'AWS Amplify',
        capa: 'Frontend Web',
        responsabilidad: 'Hosting HTTPS con despliegue continuo de la SPA React + TypeScript.',
    },
    {
        servicio: 'Amazon API Gateway',
        capa: 'API HTTP REST',
        responsabilidad: 'Enrutamiento y CORS para /tickets, /tickets/{id}, /rules y /health.',
    },
    {
        servicio: 'AWS Lambda (Python 3.12)',
        capa: 'Cómputo Serverless',
        responsabilidad: 'Orquesta Bedrock, ejecuta las reglas deterministas, persiste y alerta.',
    },
    {
        servicio: 'Amazon Bedrock',
        capa: 'IA Generativa',
        responsabilidad: 'Clasifica lenguaje natural y redacta pasos para usuario y comandos técnicos.',
    },
    {
        servicio: 'Amazon DynamoDB',
        capa: 'Persistencia NoSQL',
        responsabilidad: 'Almacena tickets, auditoría de reglas y cambios de estado bajo demanda.',
    },
    {
        servicio: 'Amazon SNS',
        capa: 'Alertas Críticas',
        responsabilidad: 'Envía correo inmediato al técnico de guardia cuando un ticket es crítico.',
    },
    {
        servicio: 'Amazon CloudWatch',
        capa: 'Observabilidad',
        responsabilidad: 'Centraliza logs JSON estructurados de cada evaluación y regla activada.',
    },
    {
        servicio: 'AWS IAM',
        capa: 'Seguridad',
        responsabilidad: 'Políticas de privilegios mínimos exclusivas sobre recursos del proyecto.',
    },
];
