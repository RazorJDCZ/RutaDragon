#!/bin/bash

# Script de configuración rápida para Escape Room Académico

echo "🎯 Configurando Escape Room Académico..."
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 no está instalado. Por favor instala Python 3.8 o superior."
    exit 1
fi

echo "✅ Python encontrado: $(python3 --version)"

# Create virtual environment
echo "📦 Creando entorno virtual..."
python3 -m venv venv

# Activate virtual environment
echo "🔌 Activando entorno virtual..."
source venv/bin/activate

# Install dependencies
echo "📥 Instalando dependencias..."
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creando archivo .env..."
    cp .env.example .env
fi

# Initialize database
echo "🗄️  Inicializando base de datos..."
python -c "from app import app, db; app.app_context().push(); db.create_all(); print('✅ Base de datos creada')"

# Ask if user wants to load sample data
echo ""
read -p "¿Deseas cargar datos de ejemplo? (s/n): " load_data

if [ "$load_data" = "s" ] || [ "$load_data" = "S" ]; then
    echo "🌱 Cargando datos de ejemplo..."
    python seed_data.py
fi

echo ""
echo "✅ ¡Configuración completada!"
echo ""
echo "📋 Para iniciar la aplicación:"
echo "   1. Activa el entorno virtual: source venv/bin/activate"
echo "   2. Ejecuta: python app.py"
echo "   3. Abre tu navegador en: http://localhost:5000"
echo ""

if [ "$load_data" = "s" ] || [ "$load_data" = "S" ]; then
    echo "🔐 Credenciales de prueba:"
    echo "   Admin: admin@escaperoom.com / admin123"
    echo "   Profesor: profesor@escaperoom.com / teacher123"
    echo "   Estudiante: estudiante1@escaperoom.com / student123"
    echo ""
fi

echo "📚 Lee QUICKSTART.md para más información"
echo ""
echo "🚀 ¡Disfruta tu Escape Room Académico!"
