# Guía Paso a Paso en AWS desde Cero (Sin Experiencia Previa)

Esta guía te lleva **clic por clic** dentro del navegador (Consola Web de AWS) para publicar **TriageTI** completo en unos **20 minutos**, sin necesidad de instalar herramientas complicadas en tu computadora.

> **Importante antes de empezar:**
> En la esquina superior derecha de la consola de AWS elige una sola región —por ejemplo **`US East (Ohio) us-east-2`** o **`US East (N. Virginia) us-east-1`**— y mantente siempre en **esa misma región** en todos los pasos (DynamoDB, SNS, SES, Bedrock, Lambda y API Gateway).

---

## Paso 1: Crear la Base de Datos en Amazon DynamoDB (2 min)

1. En el buscador superior de AWS escribe **`DynamoDB`** y ábrelo.
2. Haz clic en **Create table** (Crear tabla).
3. Llena estos dos campos:
   - **Table name:** `TriageTI-Tickets`
   - **Partition key:** `id` (tipo `String`)
4. Selecciona *Capacity mode: On-demand* (pago por petición, prácticamente \$0.00 en una demo) y haz clic en **Create table**.
5. Espera unos segundos a que el estado diga **Active**.

---

## Paso 2: Configurar Alertas Críticas en Amazon SNS (3 min)

1. En el buscador superior escribe **`SNS`** (*Simple Notification Service*) y ábrelo.
2. En el menú izquierdo entra a **Topics** → **Create topic**.
3. Selecciona tipo **Standard** (no FIFO, para poder enviar correos).
4. En **Name** escribe `TriageTI-CriticalAlerts` y haz clic en **Create topic**.
5. Copia el **ARN** del tópico (ejemplo: `arn:aws:sns:us-east-2:123456789012:TriageTI-CriticalAlerts`).
6. En esa misma pantalla baja a **Create subscription**:
   - **Protocol:** `Email`
   - **Endpoint:** correo del técnico de guardia que recibirá las alertas críticas.
   - Haz clic en **Create subscription**.
7. **Abre ese correo** y haz clic en **Confirm subscription**.

---

## Paso 3: Configurar Correos al Usuario en Amazon SES (3 min)

Amazon SES permite enviar al usuario el correo con su **folio** al crear el ticket y notificarle cada cambio de estatus (`Abierto` → `En curso` → `Resuelto`).

1. En el buscador superior escribe **`SES`** (*Amazon Simple Email Service*) y ábrelo en la **misma región** que tu Lambda.
2. En el menú izquierdo entra a **Identities** → **Create identity**.
3. Selecciona **Email address**, escribe el correo remitente (por ejemplo tu correo) y haz clic en **Create identity**.
4. Abre tu bandeja de entrada y haz clic en el enlace de verificación que envía AWS.
5. *(Importante en modo Sandbox de SES)* Mientras la cuenta esté en Sandbox, verifica también como identidad los correos de prueba a los que quieras enviar confirmaciones durante tu demo.

---

## Paso 4: Verificar el Modelo de IA en Amazon Bedrock (2 min)

1. En el buscador superior escribe **`Bedrock`** y abre **Amazon Bedrock**.
2. En el menú izquierdo entra a **Chat / Text playground** (o *Model catalog*).
3. Selecciona **`Amazon Nova Lite`** (`us.amazon.nova-lite-v1:0`) y envía un mensaje de prueba como *"Hola"* para confirmar acceso.
4. *(Opcional)* Si deseas usar **Amazon Bedrock Guardrails** administrado, crea un Guardrail en el menú izquierdo **Guardrails** con filtros de PII y *Prompt Attack* y guarda su **ID** y **Version** (si omites esto, TriageTI usa automáticamente su filtro local integrado).

---

## Paso 5: Generar los Archivos `.zip` en tu PC (30 seg)

Abre una terminal PowerShell en la carpeta `TriageTI` y ejecuta:

```powershell
.\empaquetar_aws.ps1
```

Esto compila el frontend (incluyendo las rutas estáticas `/admin` y `/admin/reporte`) y crea dos archivos listos en `dist/`:
- `dist\lambda_backend.zip` (contiene `lambda_function.py`, `rules_engine.py`, `bedrock_client.py`, `guardrails.py`, `incidentes.py` y `nivel_pro.py`)
- `dist\amplify_frontend.zip` (opcional si despliegas Amplify sin Git)

---

## Paso 6: Crear la Función AWS Lambda + Permisos Mínimos IAM (5 min)

1. En el buscador de AWS escribe **`Lambda`** y ábrelo.
2. Haz clic en **Create function** → **Author from scratch**:
   - **Function name:** `TriageTI-Backend`
   - **Runtime:** **`Python 3.12`**
   - Haz clic en **Create function**.
3. **Subir el código:**
   - En la pestaña **Code**, haz clic en **Upload from** → **.zip file**.
   - Selecciona `dist\lambda_backend.zip` y guarda (**Save**).
4. **Aumentar el tiempo de espera (Timeout):**
   - Ve a **Configuration** → **General configuration** → **Edit**.
   - Cambia **Timeout** de `3 sec` a **`25 sec`** y guarda.
5. **Configurar Variables de Entorno:**
   - En **Configuration** → **Environment variables** → **Edit** → agrega:
     - `TICKETS_TABLE` = `TriageTI-Tickets`
     - `SNS_TOPIC_ARN` = *(el ARN de SNS del Paso 2)*
     - `BEDROCK_MODEL_ID` = `us.amazon.nova-lite-v1:0`
     - `SES_FROM_EMAIL` = *(el correo verificado en SES del Paso 3)*
     - `PORTAL_URL` = *(tu URL pública de Amplify, ej. `https://triageti-amwk85.amplify.app`)*
     - `ADMIN_TOKEN` = *(clave secreta de 12+ caracteres)* — **obligatoria en una URL pública**: sin ella cualquiera ve la cola completa (nombres, correos, descripciones) y cambia estados. Comprueba después que `GET /health` devuelve `"admin_protegido": true`.
     - *(Opcional)* `BEDROCK_GUARDRAIL_ID` y `BEDROCK_GUARDRAIL_VERSION`
   - Haz clic en **Save**.
6. **Dar Permisos Mínimos en IAM:**
   - En **Configuration** → **Permissions**, haz clic en el enlace azul de **Role name** (abre IAM).
   - Haz clic en **Add permissions** → **Create inline policy** → cambia a la pestaña **JSON**.
   - Pega la siguiente política (ajusta la región si usas `us-east-1` en lugar de `us-east-2`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DynamoDBPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:Scan",
        "dynamodb:UpdateItem"
      ],
      "Resource": "arn:aws:dynamodb:us-east-2:*:table/TriageTI-Tickets"
    },
    {
      "Sid": "SNSPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:us-east-2:*:TriageTI-CriticalAlerts"
    },
    {
      "Sid": "SESPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "ses:SendEmail"
      ],
      "Resource": "*"
    },
    {
      "Sid": "BedrockPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:ApplyGuardrail"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/*",
        "arn:aws:bedrock:*:*:inference-profile/*",
        "arn:aws:bedrock:*:*:guardrail/*"
      ]
    }
  ]
}
```
   - Haz clic en **Next**, ponle nombre `TriageTI-LeastPrivilegePolicy` y haz clic en **Create policy**.
   - *(El rol ya incluye permisos básicos para escribir logs en **Amazon CloudWatch**).*

---

## Paso 7: Conectar Amazon API Gateway (3 min)

1. En el buscador escribe **`API Gateway`** y ábrelo.
2. En **HTTP API** haz clic en **Build**:
   - **Add integration** → **Lambda** → elige `TriageTI-Backend`.
   - **API name:** `TriageTI-API` → **Next**.
3. **Configurar Rutas:**
   - **Method:** `ANY` | **Resource path:** `/{proxy+}` | **Integration target:** `TriageTI-Backend`.
   - Continúa con el stage `$default` (con *Auto-deploy* activado) → **Create**.
4. **Activar CORS:**
   - En el menú izquierdo entra a **CORS** → **Configure**:
     - **Access-Control-Allow-Origin:** `*`
     - **Access-Control-Allow-Headers:** `content-type`
     - **Access-Control-Allow-Methods:** `GET`, `POST`, `PATCH`, `PUT`, `OPTIONS`
     - Haz clic en **Save**.
5. Copia el **Invoke URL** (ejemplo: `https://sddjt84d6d.execute-api.us-east-2.amazonaws.com`) y verifica abriendo `/health` en tu navegador.

---

## Paso 8: Publicar la Web en AWS Amplify (3 min)

1. Verifica que [`frontend/public/config.js`](frontend/public/config.js) tenga tu URL de API Gateway (sin `/` al final):
   ```javascript
   window.TRIAGE_CONFIG = {
       API_BASE_URL: 'https://sddjt84d6d.execute-api.us-east-2.amazonaws.com',
   };
   ```
2. Sube tus cambios a tu repositorio público de **GitHub** (`main`).
3. En AWS abre **AWS Amplify** → **Create new app** → **GitHub**, selecciona el repo `TriageTI` (rama `main`) y despliega.
4. Una vez desplegado tendrás disponibles:
   - **Portal de Usuario:** `https://TU-APP.amplify.app`
   - **Consola Admin:** `https://TU-APP.amplify.app/admin`
   - **Reporte Ejecutivo:** `https://TU-APP.amplify.app/admin/reporte`
5. **Regla de reescritura (para que el detalle de un ticket no dé 404 al recargar):** en Amplify → tu app → **Hosting** → **Rewrites and redirects** → **Manage redirects** → añade:
   - Source: `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>`
   - Target: `/index.html`
   - Type: `200 (Rewrite)`

   Sin ella, `/admin` y `/admin/reporte` funcionan (el build crea esas dos páginas), pero `/admin/tickets/TI-XXXX` da 404 si se abre por enlace o se recarga.

---

## Paso 8.6: Funciones «nivel pro» (si desplegaste a mano, sin SAM)

Con `sam deploy` todo esto se crea solo desde `infra/template.yaml`. Si montaste la Lambda desde la consola:

1. **Soluciones pasadas (Titan Embeddings):** en Bedrock → *Model access* comprueba que **Titan Text Embeddings V2** está disponible en tu región. La política de la Lambda ya permite `bedrock:InvokeModel` sobre `foundation-model/*`. Si el modelo no está, la app compara por palabras clave (sigue funcionando).
2. **SLA vencido (EventBridge Scheduler):** **EventBridge** → **Scheduler** → **Create schedule**:
   - Nombre `TriageTI-RevisionSLA`, *Recurring* → *Rate-based* → `5 minutes`, *Flexible time window* = Off.
   - Target: **AWS Lambda Invoke** → `TriageTI-Backend`; **Payload**: `{"accion": "revisar_sla"}`.
   - Permisos: *Create new role for this schedule* → **Create**.
3. **Panel de CloudWatch:** **CloudWatch** → **Dashboards** → **Create dashboard** `TriageTI` → *Actions* → **View/edit source** → pega el JSON de `TriageDashboard` de `infra/template.yaml` (cambia `${AWS::Region}`, `${TriageFunction}` y `${TriageHttpApi}` por tu región, `TriageTI-Backend` y el ID de tu API). Las métricas aparecen en el namespace **TriageTI** en cuanto entran tickets.
4. Las rutas nuevas (`/tickets/{id}/similares` y `/tickets/{id}/valoracion`) ya entran por la ruta `ANY /{proxy+}` del Paso 7.

---

## Paso 9: Ver Logs Estructurados en Amazon CloudWatch

1. En AWS busca **`CloudWatch`** → **Logs** → **Log groups**.
2. Entra a `/aws/lambda/TriageTI-Backend` y abre el stream más reciente.
3. Verás eventos JSON limpios como `"evento": "TICKET_CREADO"`, `"regla_activada": "SEC-RANSOMWARE"`, `"modifico_prioridad": true`, `"guardrail_fuente"`, `"incidente_masivo"` y `"evento": "TICKET_ACTUALIZADO"`.
