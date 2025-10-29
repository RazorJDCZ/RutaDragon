# Guía de Inicio Rápido

Esta guía te ayudará a poner en marcha la plataforma en menos de 5 minutos.

## 🚀 Inicio Rápido

### 1. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 2. Inicializar la base de datos

```bash
python -c "from app import app, db; app.app_context().push(); db.create_all(); print('✅ Base de datos creada')"
```

### 3. Cargar datos de ejemplo

```bash
python seed_data.py
```

Esto creará:
- 1 usuario administrador
- 1 usuario profesor
- 6 usuarios estudiantes
- 3 equipos
- 1 actividad con 7 retos
- Pistas para cada reto

### 4. Iniciar la aplicación

```bash
python app.py
```

La aplicación estará disponible en: **http://localhost:5000**

## 🔐 Credenciales de Prueba

### Administrador
- **Email**: admin@escaperoom.com
- **Password**: admin123

### Profesor
- **Email**: profesor@escaperoom.com
- **Password**: teacher123

### Estudiantes
- **Email**: estudiante1@escaperoom.com (estudiante2, estudiante3, etc.)
- **Password**: student123

## 📝 Flujo de Uso Básico

### Como Estudiante

1. **Iniciar sesión** con credenciales de estudiante
2. **Unirse a un equipo** usando un código de unión o crear uno nuevo
3. **Ver retos disponibles** en la actividad
4. **Resolver retos** enviando respuestas
5. **Usar pistas** si es necesario (tienen costo en puntos)
6. **Ver el ranking** en tiempo real

### Como Profesor

1. **Iniciar sesión** con credenciales de profesor/admin
2. **Crear actividad** nueva
3. **Agregar retos** con diferentes tipos de validación:
   - Texto/Flag
   - Numérico
   - Expresión regular
   - Opción múltiple
4. **Configurar progresión** (requisitos entre retos)
5. **Agregar pistas** con penalizaciones
6. **Monitorear progreso** de equipos en tiempo real
7. **Exportar resultados** al finalizar

## 🧪 Probar la API

### Registrar nuevo usuario
```bash
curl -X POST http://localhost:5000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "test123", "name": "Test User"}'
```

### Login
```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{"email": "estudiante1@escaperoom.com", "password": "student123"}'
```

### Ver actividades
```bash
curl http://localhost:5000/api/activities
```

### Ver retos de una actividad
```bash
curl http://localhost:5000/api/activities/1/challenges \
  -b cookies.txt
```

### Enviar respuesta (usando token de equipo)
```bash
# Primero obtén el token del equipo desde la UI o base de datos
curl -X POST http://localhost:5000/api/challenges/1/submit \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEAM_TOKEN_HERE" \
  -d '{"answer": "4"}'
```

### Ver scoreboard
```bash
curl http://localhost:5000/api/activities/1/scoreboard
```

## 📊 Exportar Datos

Para exportar los resultados de una actividad:

```bash
python export_csv.py 1
```

Esto generará dos archivos CSV:
- `export_activity1_TIMESTAMP.csv` - Detalle completo de solves
- `scoreboard_activity1_TIMESTAMP.csv` - Ranking final

## 🔧 Comandos Útiles

### Crear usuario administrador manualmente
```bash
python -c "
from app import app, db
from models import User
with app.app_context():
    user = User(email='admin@test.com', name='Admin', role='admin', verified=True)
    user.set_password('admin123')
    db.session.add(user)
    db.session.commit()
    print('✅ Admin creado')
"
```

### Limpiar base de datos
```bash
rm escape_room.db
python -c "from app import app, db; app.app_context().push(); db.create_all(); print('✅ BD reiniciada')"
```

### Ver equipos y sus códigos de unión
```bash
python -c "
from app import app
from models import Team
with app.app_context():
    teams = Team.query.all()
    for t in teams:
        print(f'{t.name}: {t.join_code}')
"
```

## 🌐 WebSocket (Tiempo Real)

Conectar desde JavaScript en el navegador:

```javascript
// Conectar al WebSocket
const socket = io();

// Unirse a una actividad
socket.emit('join_activity', { activity_id: 1 });

// Escuchar actualizaciones de score
socket.on('score_update', (data) => {
    console.log('Score actualizado:', data);
    // Actualizar UI
});

// Escuchar retos desbloqueados
socket.on('challenge_unlocked', (data) => {
    console.log('Nuevo reto:', data);
    // Mostrar notificación
});
```

## 🐛 Solución de Problemas

### Error: "Address already in use"
El puerto 5000 está ocupado. Cambia el puerto en `app.py`:
```python
socketio.run(app, debug=True, host='0.0.0.0', port=8000)
```

### Error: "No module named 'flask'"
Instala las dependencias:
```bash
pip install -r requirements.txt
```

### Error de base de datos
Reinicia la base de datos:
```bash
rm escape_room.db
python -c "from app import app, db; app.app_context().push(); db.create_all()"
```

### WebSocket no funciona
Asegúrate de tener eventlet instalado:
```bash
pip install eventlet
```

## 📱 Acceso desde otros dispositivos

Para acceder desde otros dispositivos en tu red local:

1. Encuentra tu IP local:
   ```bash
   # En Linux/Mac
   ifconfig | grep "inet "
   # En Windows
   ipconfig
   ```

2. Inicia la app con host 0.0.0.0:
   ```bash
   python app.py
   ```

3. Accede desde otros dispositivos:
   ```
   http://TU_IP_LOCAL:5000
   ```

## 🎯 Próximos Pasos

1. **Personaliza** los retos para tu caso de uso
2. **Configura** las reglas de puntuación
3. **Agrega** tus propias imágenes y recursos
4. **Integra** con sistemas externos usando la API
5. **Despliega** en producción usando gunicorn + nginx

## 📚 Más Información

- Ver `README.md` para documentación completa
- Ver `app.py` para entender la estructura de la API
- Ver `models.py` para el esquema de la base de datos
- Ver las especificaciones originales en el archivo de requirements

¡Disfruta tu Escape Room Académico! 🎉
