# 🤖 Bot Telegram - Gestión de Archivos

Bot de Telegram para gestión de archivos con compresión ZIP y conversión de video.

## 📋 Características

- 📦 **Almacenamiento**: 4GB por usuario (configurable)
- 📁 **Upload/Download**: Subir y descargar archivos
- 📦 **Compresión ZIP**: Comprimir archivos con cola FIFO
- 🎬 **Conversión de Video**: Reducir tamaño de videos (480p/720p)
- 👥 **Gestión de Usuarios**: Whitelist de usuarios
- 💰 **Sistema de Planes**: Free, Basic, Pro, Premium, Unlimited
- 🧹 **Auto-Limpieza**: Archivos vencen en 3 días

## 🚀 Instalación

### 1. Requisitos

- Python 3.10+
- FFmpeg (para conversión de video)

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Instalar FFmpeg

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install ffmpeg
```

**Windows:**
Descargar de https://ffmpeg.org/download.html

### 4. Configurar

Edita el archivo `.env`:

```env
BOT_TOKEN=tu_token_de_botfather
ADMIN_ID=tu_telegram_id
```

### 5. Obtener tu Telegram ID

Envía un mensaje a @userinfobot en Telegram para obtener tu ID.

### 6. Obtener Token del Bot

Habla con @BotFather en Telegram para crear un bot y obtener el token.

## 🎮 Uso

### Iniciar el bot

```bash
python bot.py
```

## 📝 Comandos

### Admin (solo @iamcracks)

| Comando | Descripción |
|---------|-------------|
| `/admin` | Panel de administración |
| `/adduser <alias>` | Agregar usuario |
| `/removeuser <alias>` | Eliminar usuario |
| `/listusers` | Ver usuarios |
| `/setstorage <alias> <MB>` | Ajustar storage |
| `/assignplan <alias> <plan>` | Asignar plan |
| `/plans` | Ver planes |
| `/addplan <nombre> <comp> <vid>` | Crear plan |
| `/editplan <nombre> <comp> <vid>` | Editar plan |
| `/deleteplan <nombre>` | Eliminar plan |
| `/userinfo <alias>` | Info de usuario |

### Usuario

| Comando | Descripción |
|---------|-------------|
| `/start` | Iniciar bot |
| `/files` | Ver archivos |
| `/usage` | Ver uso de storage |
| `/compress <archivo>` | Comprimir a ZIP |
| `/convert <video> <480p\|720p>` | Convertir video |
| `/delete <archivo>` | Eliminar archivo |
| `/download <archivo>` | Descargar archivo |
| `/myjobs` | Ver trabajos en cola |

## 📊 Planes

| Plan | Compresiones/mes | Videos/mes |
|------|------------------|------------|
| Free | 3 | 1 |
| Basic | 10 | 5 |
| Pro | 30 | 15 |
| Premium | 100 | 50 |
| Unlimited | ∞ | ∞ |

## 🏗️ Estructura

```
bot/
├── bot.py                 # Entry point
├── config.py              # Configuración
├── database.py            # SQLite operations
├── .env                   # Variables de entorno
├── requirements.txt        # Dependencias
├── handlers/               # Handlers de comandos
├── services/               # Servicios (file, compression, video)
├── workers/                # Workers de cola
├── scheduler/              # Tareas periódicas
├── keyboards/              # Botones inline
├── models/                 # Modelos/datatypes
└── utils/                  # Utilidades
```

## 🔧 Configuración

Edita `config.py` para ajustar:

- `MAX_FILE_SIZE_MB` - Tamaño máximo de archivo
- `MAX_VIDEO_SIZE_MB` - Tamaño máximo de video
- `FILE_RETENTION_DAYS` - Días hasta vencimiento
- `DEFAULT_STORAGE_MB` - Storage por defecto

## 📄 Licencia

MIT License
