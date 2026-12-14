/**
 * Tipos compartidos del dominio de tickets y guardrails deterministas.
 */

export type TicketPriority = 'critica' | 'alta' | 'media' | 'baja';

export type TicketStatus = 'abierto' | 'en curso' | 'resuelto';

export type TicketCategory =
    | 'cuentas'
    | 'correo'
    | 'red'
    | 'seguridad'
    | 'servidores'
    | 'equipos';

export interface SuggestedCommand {
    /** Descripción breve de lo que ejecuta el comando */
    descripcion: string;
    /** Comando sugerido de PowerShell, Bash o diagnóstico */
    comando: string;
}

export interface TriggeredRule {
    /** Identificador único de la regla determinista (ej. SEC-RANSOMWARE) */
    id: string;
    /** Nombre legible de la regla */
    nombre: string;
    /** Piso mínimo de prioridad exigido por la regla */
    prioridad_minima: TicketPriority;
    /** Explicación auditable de por qué se activó */
    motivo: string;
    /** Indica si la regla elevó la prioridad propuesta por el modelo de IA */
    modifico_prioridad: boolean;
    /** Prioridad inicial que había sugerido el modelo antes del guardrail */
    prioridad_ia_original: TicketPriority;
}

export interface GuardrailInfo {
    /** bedrock-guardrails | filtro-local | filtro-local (contingencia) */
    fuente: string;
    /** Tipos de dato ocultados antes de guardar el ticket (PASSWORD, EMAIL...) */
    datos_ocultos: string[];
    /** true si el reporte parecía un intento de inyección de prompt */
    ataque_prompt: boolean;
}

export interface MassIncident {
    /** Identificador del incidente (INC-xxxx) */
    id: string;
    /** Tickets agrupados en el incidente */
    tickets: string[];
    /** Personas que lo reportaron (para no perder la cuenta al sumar tickets) */
    solicitantes?: string[];
    /** Usuarios distintos que reportaron el problema */
    usuarios: number;
}

export interface Ticket {
    id: string;
    creado_en: string;
    actualizado_en: string;
    solicitante: string;
    correo_solicitante?: string;
    descripcion: string;
    titulo_resumen: string;
    categoria: TicketCategory;
    prioridad: TicketPriority;
    prioridad_ia: TicketPriority;
    orden_prioridad: number;
    estado: TicketStatus;
    explicacion_prioridad: string;
    mensaje_usuario: string;
    pasos_usuario: string[];
    pasos_tecnico: string[];
    comandos_sugeridos: SuggestedCommand[];
    tiempo_estimado: string;
    regla_activada: TriggeredRule | null;
    reglas_coincidentes?: string[];
    fuente_ia: string;
    modelo_ia: string;
    alerta_sns_enviada: boolean;
    estado_alerta_sns?: string;
    correo_usuario_enviado?: boolean;
    estado_correo_usuario?: string;
    notas_tecnico?: string;
    resuelto_por_usuario?: boolean;
    /** Solo la recibe quien crea el ticket: la pide el cierre por autoservicio. */
    clave_autoservicio?: string;
    /** El programador de EventBridge lo escaló por SNS al superar su SLA estando abierto */
    sla_escalado?: boolean;
    sla_escalado_en?: string;
    /** Encuesta de satisfacción del usuario */
    valoracion?: TicketRating;
    guardrail?: GuardrailInfo;
    incidente_masivo?: MassIncident;
}

export interface PublicTicketStatus {
    id: string;
    titulo_resumen: string;
    categoria: TicketCategory;
    prioridad: TicketPriority;
    estado: TicketStatus;
    tiempo_estimado: string;
    creado_en: string;
    actualizado_en: string;
    explicacion_prioridad: string;
    mensaje_usuario: string;
    pasos_usuario: string[];
    resuelto_por_usuario?: boolean;
    valorado?: boolean;
    incidente_masivo?: {
        id: string;
        usuarios: number;
        tickets_count: number;
    } | null;
}

export interface PublicTicketStatusResponse {
    ticket: PublicTicketStatus;
}

export interface PublicTicketsByEmailResponse {
    correo: string;
    tickets: PublicTicketStatus[];
}

export interface TicketsQueueSummary {
    total: number;
    criticos_activos: number;
    abiertos: number;
    en_curso: number;
    resueltos: number;
    satisfaccion?: SatisfactionSummary;
    sla_escalados_activos?: number;
}

export interface TicketRating {
    util: boolean;
    comentario?: string;
    en: string;
}

export interface SatisfactionSummary {
    valoraciones: number;
    positivas: number;
    negativas: number;
    porcentaje: number | null;
    comentarios_recientes: { ticket_id: string; util: boolean; comentario: string; en: string }[];
}

export interface SimilarSolution {
    id: string;
    titulo_resumen: string;
    categoria: TicketCategory;
    prioridad: TicketPriority;
    solucion: string;
    resuelto_por_usuario: boolean;
    actualizado_en: string;
    similitud: number;
    metodo: 'bedrock-titan' | 'palabras-clave';
}

export interface SimilarSolutionsResponse {
    ticket_id: string;
    metodo: 'bedrock-titan' | 'palabras-clave';
    similares: SimilarSolution[];
}

export interface TicketsListResponse {
    tickets: Ticket[];
    resumen: TicketsQueueSummary;
}

export interface SingleTicketResponse {
    ticket: Ticket;
}

export interface CreateTicketPayload {
    solicitante?: string;
    correo_solicitante?: string;
    descripcion: string;
}

export interface UpdateTicketStatusPayload {
    estado: TicketStatus;
}

export interface GuardrailRuleDefinition {
    id: string;
    nombre: string;
    prioridad_minima: TicketPriority;
    categoria_forzada: string;
    motivo: string;
}
