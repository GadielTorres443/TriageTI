# Guía Paso a Paso en AWS desde Cero (Sin Experiencia Previa)

Esta guía te lleva **clic por clic** dentro del navegador (Consola Web de AWS) para publicar **TriageTI** completo en unos **15 a 20 minutos**, sin necesidad de instalar herramientas complicadas en tu computadora.

> **Importante antes de empezar:**
> En la esquina superior derecha de la consola de AWS verás el nombre de una región (por ejemplo, *Ohio*, *Oregón*, etc.). Cámbiala a **`US East (N. Virginia) us-east-1`** y mantente siempre en esa misma región en todos los pasos. Ahí está disponible **Amazon Nova Lite** en Bedrock y todos los servicios en capa gratuita / pago por uso mínimo.

---

## Paso 1: Crear la Base de Datos en Amazon DynamoDB (2 min)

1. En el buscador superior de AWS escribe **`DynamoDB`** y ábrelo.
2. Haz clic en el botón naranja **Create table** (Crear tabla).
3. Llena únicamente estos dos campos:
   - **Table name:** `TriageTI-Tickets`
   - **Partition key:** escribe `id` y deja el tipo en `String`.
4. Deja todo lo demás por defecto (o selecciona *Customize settings* → *Capacity mode: On-demand* para pagar solo por petición, prácticamente \$0.00 en una demo) y haz clic en **Create table**.
5. Espera unos segundos a que el estado diga **Active**.

---

## Paso 2: Configurar el Aviso por Correo en Amazon SNS (3 min)

1. En el buscador superior de AWS escribe **`SNS`** (*Simple Notification Service*) y ábrelo.
2. En el menú izquierdo entra a **Topics** (Temas) → **Create topic**.
3. Selecciona tipo **Standard** (¡muy importante que sea *Standard* y no FIFO para poder enviar correos!).
4. En **Name** escribe: `TriageTI-CriticalAlerts` y baja hasta **Create topic**.
5. Copia y guarda en un bloc de notas el **ARN** que aparece arriba (se ve como `arn:aws:sns:us-east-1:123456789012:TriageTI-CriticalAlerts`).
6. En esa misma pantalla baja y haz clic en **Create subscription**:
   - **Protocol:** selecciona `Email`.
   - **Endpoint:** escribe tu correo electrónico real (donde recibirás la alerta en el video demo).
   - Haz clic en **Create subscription**.
7. **Abre tu correo electrónico** (revisa Spam si no aparece en 1 minuto), abre el correo de *AWS Notifications* y haz clic en **Confirm subscription**.

---

## Paso 3: Verificar el Modelo de IA en Amazon Bedrock (2 min)

1. En el buscador superior escribe **`Bedrock`** y abre **Amazon Bedrock**.
2. En el menú izquierdo busca **Chat / Text playground** (o *Model catalog*).
3. Busca el modelo **`Nova Lite`** de **Amazon** (`us.amazon.nova-lite-v1:0`).
   - Los modelos propios de Amazon (**Amazon Nova Lite**) vienen habilitados automáticamente en cuentas estándar de `us-east-1` al primer uso.
   - Escribe *"Hola"* en el Playground para confirmar que responde. ¡Listo!

---

## Paso 4: Generar los Archivos `.zip` en tu PC (30 seg)

Abre una terminal PowerShell en la carpeta `TriageTI` y ejecuta:

```powershell
.\empaquetar_aws.ps1
```

Esto creará dos archivos listos en la carpeta `dist/`:
- `dist\lambda_backend.zip` (para subir a AWS Lambda)
- `dist\amplify_frontend.zip` (para subir a AWS Amplify)

---

## Paso 5: Crear la Función AWS Lambda + Permisos Mínimos IAM (5 min)

1. En el buscador de AWS escribe **`Lambda`** y ábrelo.
2. Haz clic en **Create function** → deja seleccionado **Author from scratch**:
   - **Function name:** `TriageTI-Backend`
   - **Runtime:** selecciona **`Python 3.12`**
   - Haz clic en **Create function**.
3. **Subir el código:**
   - En la pestaña **Code**, haz clic en el botón **Upload from** → **.zip file**.
   - Selecciona `dist\lambda_backend.zip` y guarda (**Save**).
4. **Aumentar el tiempo de espera (Timeout):**
   - Ve a la pestaña **Configuration** → menú izquierdo **General configuration** → **Edit**.
   - Cambia **Timeout** de `3 sec` a **`25 sec`** (para darle tiempo holgado a Bedrock) y haz clic en **Save**.
5. **Configurar Variables de Entorno:**
   - En **Configuration** → menú izquierdo **Environment variables** → **Edit** → agrega estas 3 variables:
     - `TICKETS_TABLE` = `TriageTI-Tickets`
     - `SNS_TOPIC_ARN` = *(pega aquí el ARN de SNS que copiaste en el Paso 2)*
     - `BEDROCK_MODEL_ID` = `us.amazon.nova-lite-v1:0`
   - Haz clic en **Save**.
6. **Dar Permisos Mínimos en IAM (¡punto clave para el jurado!):**
   - En **Configuration** → menú izquierdo **Permissions**, haz clic sobre el enlace azul debajo de **Role name** (se abrirá **IAM** en una nueva pestaña).
   - Haz clic en **Add permissions** → **Create inline policy** → arriba a la derecha cambia a la vista **JSON**.
   - Reemplaza el contenido por esta política de **permisos mínimos** (cambiando los dos ARN de ejemplo o dejando `*` solo en Bedrock):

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
      "Resource": "arn:aws:dynamodb:us-east-1:*:table/TriageTI-Tickets"
    },
    {
      "Sid": "SNSPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:us-east-1:*:TriageTI-CriticalAlerts"
    },
    {
      "Sid": "BedrockPermisosMinimos",
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/*",
        "arn:aws:bedrock:*:*:inference-profile/*"
      ]
    }
  ]
}
```
   - Haz clic en **Next**, ponle de nombre `TriageTI-LeastPrivilegePolicy` y haz clic en **Create policy**.
   - *(Nota: el rol ya incluye automáticamente permisos básicos para escribir logs en **Amazon CloudWatch**).*

---

## Paso 6: Conectar Amazon API Gateway (3 min)

1. En el buscador de AWS escribe **`API Gateway`** y ábrelo.
2. Busca la tarjeta **HTTP API** y haz clic en **Build**:
   - Haz clic en **Add integration** → selecciona **Lambda** → elige `TriageTI-Backend`.
   - En **API name** escribe: `TriageTI-API` → haz clic en **Next**.
3. **Configurar Rutas (Configure routes):**
   Agrega o deja una ruta comodín muy práctica para que todas las rutas lleguen a tu Lambda:
   - **Method:** `ANY` | **Resource path:** `/{proxy+}` | **Integration target:** `TriageTI-Backend`
   - Haz clic en **Next** → deja el stage `$default` con *Auto-deploy* activado → **Next** → **Create**.
4. **Activar CORS (para que la web en Amplify pueda hablar con la API):**
   - En el menú izquierdo de tu API entra a **CORS** → haz clic en **Configure**:
     - **Access-Control-Allow-Origin:** escribe `*` (y presiona **Add**).
     - **Access-Control-Allow-Headers:** escribe `content-type` (y presiona **Add**).
     - **Access-Control-Allow-Methods:** selecciona `GET`, `POST`, `PATCH`, `PUT`, `OPTIONS` (o `*`).
     - Haz clic en **Save**.
5. Vuelve al menú izquierdo **Stages** (o la pantalla principal de tu API) y **copia el Invoke URL** (por ejemplo: `https://abc123xyz.execute-api.us-east-1.amazonaws.com`).
   - Prueba pegando en tu navegador `https://TU-URL.execute-api.us-east-1.amazonaws.com/health`. Si ves `{"status": "ok", ...}`, ¡tu backend en AWS ya está 100% vivo!

---

## Paso 7: Publicar la Web en AWS Amplify (3 min)

1. Abre en tu editor el archivo [`frontend/public/config.js`](frontend/public/config.js) y pega tu URL de API Gateway (sin barra `/` al final):
   ```javascript
   window.TRIAGE_CONFIG = {
       API_BASE_URL: 'https://abc123xyz.execute-api.us-east-1.amazonaws.com',
   };
   ```
2. Vuelve a ejecutar `.\empaquetar_aws.ps1` para compilar la aplicación React + TypeScript + MUI v7 y actualizar `dist\amplify_frontend.zip` (o sube tus cambios a tu repositorio público de **GitHub**).
3. En el buscador de AWS escribe **`Amplify`** y abre **AWS Amplify**:
   - Haz clic en **Create new app**.
   - **Opción A (Recomendada para el Hackathon):** Elige **GitHub**, autoriza tu repositorio público de `TriageTI` y haz clic en **Next** → Amplify detectará automáticamente el archivo `amplify.yml` → **Save and deploy**.
   - **Opción B (Ultrarrápida sin Git):** Elige **Deploy without Git** → ponle nombre `TriageTI` → arrastra el archivo `dist\amplify_frontend.zip` → **Save and deploy**.
4. En menos de 1 minuto AWS Amplify te dará tu **enlace público HTTPS** (`https://main.xxxxxx.amplifyapp.com`). ¡Ese es tu **enlace de demo en línea** para entregar al jurado!

---

## Paso 8: ¿Dónde ver los Logs en Amazon CloudWatch para tu Video?

1. En AWS busca **`CloudWatch`** → menú izquierdo **Logs** → **Log groups**.
2. Entra a `/aws/lambda/TriageTI-Backend` y abre el stream más reciente.
3. Ahí verás eventos JSON limpios como `"evento": "TICKET_CREADO"`, `"regla_activada": "SEC-RANSOMWARE"`, `"modifico_prioridad": true`. ¡Mostrar eso 10 segundos en tu video suma muchos puntos técnicos!
