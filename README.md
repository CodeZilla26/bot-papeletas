# Bot Papeletas (`bot-papeletas`)

Bot de automatización desarrollado en **Python** con **Playwright**, **Camoufox** y **EasyOCR** para consultar infracciones y papeletas vehiculares por placa en el portal de [Pago Papeletas Callao](https://pagopapeletascallao.pe/).

---

## Características

- **Automatización completa del flujo de consulta:** Navega al portal, ingresa la placa vehicular, procesa el formulario y captura el resultado automáticamente.
- **Procesamiento OCR local:** Utiliza **OpenCV** (filtrado por color en espacio HSV) y **EasyOCR** para leer el código numérico de 3 dígitos de forma local.
- **Perfil persistente (`profile/`):** Guarda y reutiliza el estado de sesión y cookies en `profile/storage_state.json`.
- **Historial de imágenes (`captchas/`):** Almacena localmente cada imagen descargada con marca de tiempo (`captcha_<PLACA>_<FECHA>.png`) y una copia rápida (`captcha_actual.png`).
- **Captura del resultado:** Genera una imagen `resultado_<PLACA>.png` con la respuesta devuelta por el portal.
- **Interacción pausada:** Ejecuta movimientos de cursor con `humanize` y pausas controladas entre pasos.

---

## Tecnologías utilizadas

- **Python 3.10+**
- **Playwright** — Automatización del navegador
- **Camoufox** — Navegador basado en Firefox integrado con Playwright
- **EasyOCR** — Reconocimiento óptico de caracteres local
- **OpenCV & Pillow** — Preprocesamiento de imágenes

---

## Estructura del proyecto

```text
bot-papeletas/
├── main.py              # Script principal del bot de automatización
├── requirements.txt     # Dependencias de Python
├── .gitignore           # Exclusión de cachés, sesiones e imágenes generadas
├── README.md            # Documentación del proyecto
├── captchas/            # (Autogenerado, ignorado en Git) Imágenes descargadas
└── profile/             # (Autogenerado, ignorado en Git) Estado de sesión/cookies
```

---

## Requisitos e instalación

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/<tu-usuario>/bot-papeletas.git
   cd bot-papeletas
   ```

2. **(Opcional) Crear y activar un entorno virtual:**
   ```bash
   python -m venv .venv
   # En Windows (PowerShell):
   .\.venv\Scripts\Activate.ps1
   # En Linux / macOS:
   source .venv/bin/activate
   ```

3. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Descargar el navegador Camoufox (solo la primera vez):**
   ```bash
   python -m camoufox fetch
   ```

---

## Uso

### Consulta pasando la placa como argumento
```bash
python main.py ABC123
```
*(También acepta el formato con guion, por ejemplo `ABC-123`.)*

### Modo interactivo (solicita la placa por consola)
```bash
python main.py
```

### Modo Headless (sin abrir ventana visible)
```bash
python main.py ABC123 --headless
```

---

## Flujo de ejecución

1. Crea o verifica la carpeta `profile/` y carga `storage_state.json` si existe una sesión previa.
2. Abre `https://pagopapeletascallao.pe/` con Camoufox.
3. Ingresa la placa en el campo `#valor_busqueda`.
4. Descarga la imagen de verificación y la guarda en `captchas/`.
5. Procesa la imagen localmente con OpenCV y EasyOCR para obtener los 3 dígitos numéricos.
6. Completa el campo `#captcha` y hace clic en `#idBuscar`.
7. Espera 5 segundos para recibir la respuesta, guarda la captura `resultado_<PLACA>.png` y actualiza el estado de sesión en `profile/`.

---

## Aviso

Este proyecto fue creado con fines educativos y de automatización personal para consultar información pública. Úsalo de manera responsable y respetando los términos de uso del portal consultado.
