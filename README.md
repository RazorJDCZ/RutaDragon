# Plataforma de Escape Room Académico

Plataforma web para actividades tipo escape room educativo con evaluación automática, ranking en tiempo real, progresión de retos y puntuación por equipos.

## Características Principales

- **Gestión de Actividades**: Crea y administra escape rooms con turnos/sesiones
- **Equipos**: Sistema de equipos con códigos de unión y gestión de miembros
- **Retos Múltiples**: Soporta varios tipos de validación (texto, numérico, regex, múltiple opción)
- **Progresión**: Sistema de desbloqueo de retos por requisitos y puntos
- **Pistas con Penalizaciones**: Sistema de ayudas con costo en puntos
- **Ranking en Tiempo Real**: Scoreboard actualizado con WebSockets
- **Panel Docente**: Monitoreo de progreso y analíticas
- **API REST**: Integración con sistemas externos
- **Exportación de Datos**: CSV/JSON de resultados

## Requisitos

- Python 3.8+
- pip (gestor de paquetes de Python)

## Instalación

1. **Clonar o descargar el proyecto**

2. **Crear entorno virtual** (recomendado):
```bash
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

3. **Instalar dependencias**:
```bash
pip install -r requirements.txt
```

4. **Configurar variables de entorno**:
```bash
cp .env.example .env
# Editar .env con tus configuraciones
```

5. **Inicializar la base de datos**:
```bash
flask init-db
```

6. **Crear usuario administrador**:
```bash
flask create-admin
```

## Ejecución

### Modo Desarrollo
```bash
python app.py
```

La aplicación estará disponible en: `http://localhost:5000`

### Modo Producción
```bash
# Configurar variables de entorno
export FLASK_ENV=production
export SECRET_KEY=tu-clave-secreta-segura

# Usar un servidor WSGI como gunicorn
pip install gunicorn
gunicorn --worker-class eventlet -w 1 --bind 0.0.0.0:5000 app:app
```

## Estructura del Proyecto

```
RutaDragon/
├── app.py                 # Aplicación principal Flask
├── models.py              # Modelos de base de datos
├── auth.py                # Autenticación y autorización
├── config.py              # Configuración
├── requirements.txt       # Dependencias Python
├── templates/             # Plantillas HTML
│   └── base.html
├── static/                # Archivos estáticos
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
└── uploads/               # Archivos subidos (creado automáticamente)
```

## Uso de la API

### Autenticación

**Registro**
```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123", "name": "Usuario"}'
```

**Login**
```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123"}'
```

### Actividades

**Listar actividades**
```bash
curl http://localhost:5000/api/activities
```

**Crear actividad** (requiere rol admin/teacher)
```bash
curl -X POST http://localhost:5000/api/activities \
  -H "Content-Type: application/json" \
  -d '{"name": "Mi Escape Room", "description": "Descripción"}'
```

### Equipos

**Crear equipo**
```bash
curl -X POST http://localhost:5000/api/activities/1/teams \
  -H "Content-Type: application/json" \
  -d '{"name": "Equipo A", "logo": "🚀"}'
```

**Unirse a equipo**
```bash
curl -X POST http://localhost:5000/api/teams/join \
  -H "Content-Type: application/json" \
  -d '{"join_code": "ABC123"}'
```

### Retos

**Enviar respuesta**
```bash
curl -X POST http://localhost:5000/api/challenges/1/submit \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEAM_TOKEN" \
  -d '{"answer": "respuesta"}'
```

**Usar pista**
```bash
curl -X POST http://localhost:5000/api/hints/1/use \
  -H "Authorization: Bearer TEAM_TOKEN"
```

### Scoreboard

**Ver ranking**
```bash
curl http://localhost:5000/api/activities/1/scoreboard
```

## Integración con Sistemas Externos

Para marcar un reto como resuelto desde un sistema externo:

```bash
curl -X POST http://localhost:5000/api/external/solve \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEAM_TOKEN" \
  -d '{"challenge_id": 1, "proof": "optional-proof-data"}'
```

## WebSocket (Tiempo Real)

Conectar al WebSocket en `/socket.io`:

```javascript
const socket = io();

// Unirse a una actividad
socket.emit('join_activity', { activity_id: 1 });

// Escuchar eventos
socket.on('score_update', (data) => {
    console.log('Score actualizado:', data);
});

socket.on('challenge_unlocked', (data) => {
    console.log('Reto desbloqueado:', data);
});
```

## Tipos de Retos

### 1. Flag (texto exacto)
```json
{
  "type": "flag",
  "answer": "FLAG{secret_code}",
  "case_sensitive": false
}
```

### 2. Numérico (con tolerancia)
```json
{
  "type": "numeric",
  "answer": "3.14159",
  "tolerance": 0.01
}
```

### 3. Expresión Regular
```json
{
  "type": "regex",
  "answer": "^[A-Z]{3}-\\d{4}$"
}
```

### 4. Opción Múltiple
```json
{
  "type": "multiple_choice",
  "answer": "{\"correct\": \"A\", \"options\": {\"A\": \"Opción correcta\", \"B\": \"Opción incorrecta\"}}"
}
```

## Exportación de Datos

Exportar resultados de una actividad:

```bash
curl http://localhost:5000/api/activities/1/export \
  -H "Authorization: Bearer ADMIN_TOKEN" \
  > activity_results.json
```

## Roles y Permisos

- **admin**: Acceso completo al sistema
- **teacher**: Crear actividades, retos, ver analíticas
- **operator**: Validar evidencias, otorgar pistas extraordinarias
- **student**: Participar en actividades (por defecto)

## Seguridad

- Contraseñas hasheadas con Werkzeug
- Rate limiting en endpoints críticos
- Validación de entrada
- CORS configurado
- Logs de auditoría

## Solución de Problemas

### Error de base de datos
```bash
rm escape_room.db
flask init-db
```

### Puerto en uso
Cambiar el puerto en `app.py`:
```python
socketio.run(app, debug=True, host='0.0.0.0', port=8000)
```

### Problemas con WebSocket
Asegúrate de que eventlet esté instalado:
```bash
pip install eventlet
```

## Desarrollo

### Ejecutar en modo debug
```bash
export FLASK_ENV=development
python app.py
```

### Comandos útiles de Flask
```bash
flask --help              # Ver comandos disponibles
flask init-db             # Inicializar BD
flask create-admin        # Crear usuario admin
```

## Contribuir

1. Fork el proyecto
2. Crea una rama para tu feature (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abre un Pull Request

## Licencia

Este proyecto está bajo licencia MIT.

## Soporte

Para reportar bugs o solicitar features, abre un issue en el repositorio.

## Créditos

Basado en las especificaciones de funcionalidades de:
- Escapp (escape rooms educativas)
- CTFd (plataforma CTF)
