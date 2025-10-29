"""
Script para cargar datos de ejemplo en la base de datos
"""
from app import app
from models import db, User, Activity, Challenge, Hint, Team
from datetime import datetime, timedelta


def seed_database():
    """Cargar datos de ejemplo"""
    with app.app_context():
        print("🌱 Sembrando datos de ejemplo...")

        # Crear usuarios
        print("📝 Creando usuarios...")

        # Admin
        admin = User(email='admin@escaperoom.com', name='Administrador', role='admin', verified=True)
        admin.set_password('admin123')

        # Profesor
        teacher = User(email='profesor@escaperoom.com', name='Profesor García', role='teacher', verified=True)
        teacher.set_password('teacher123')

        # Estudiantes
        students = []
        for i in range(1, 7):
            student = User(
                email=f'estudiante{i}@escaperoom.com',
                name=f'Estudiante {i}',
                role='student',
                verified=True
            )
            student.set_password('student123')
            students.append(student)

        db.session.add_all([admin, teacher] + students)
        db.session.commit()
        print(f"✅ Creados {len(students) + 2} usuarios")

        # Crear actividad
        print("🎯 Creando actividad...")
        activity = Activity(
            name='Escape Room de Matemáticas',
            description='Resuelve problemas matemáticos para escapar',
            state='active',
            created_by=teacher.id,
            start_at=datetime.utcnow(),
            end_at=datetime.utcnow() + timedelta(days=7)
        )
        activity.set_config({
            'freeze': False,
            'dynamic_scoring': True,
            'show_scoreboard': True
        })
        db.session.add(activity)
        db.session.commit()
        print(f"✅ Actividad creada: {activity.name}")

        # Crear equipos
        print("👥 Creando equipos...")
        teams_data = [
            ('Los Matemáticos', '🔢', [students[0], students[1]]),
            ('Team Python', '🐍', [students[2], students[3]]),
            ('Code Warriors', '⚔️', [students[4], students[5]])
        ]

        teams = []
        for team_name, logo, members in teams_data:
            team = Team(
                name=team_name,
                logo=logo,
                activity_id=activity.id,
                captain_id=members[0].id,
                max_size=5
            )
            db.session.add(team)
            db.session.flush()

            for member in members:
                team.members.append(member)

            teams.append(team)

        db.session.commit()
        print(f"✅ Creados {len(teams)} equipos")

        # Crear retos
        print("🧩 Creando retos...")

        challenges_data = [
            {
                'title': 'Bienvenida',
                'statement': '## ¡Bienvenido!\n\nEste es el primer reto. ¿Cuánto es 2 + 2?',
                'type': 'numeric',
                'answer': '4',
                'tolerance': 0.1,
                'points_base': 50,
                'category': 'Matemáticas',
                'order': 1
            },
            {
                'title': 'El código secreto',
                'statement': '## Código Secreto\n\nDescifra el mensaje: La respuesta es FLAG{hello}',
                'type': 'flag',
                'answer': 'FLAG{hello}',
                'case_sensitive': False,
                'points_base': 100,
                'category': 'Lógica',
                'order': 2
            },
            {
                'title': 'Ecuación misteriosa',
                'statement': '## Resuelve la ecuación\n\nSi x² = 25, ¿cuál es el valor positivo de x?',
                'type': 'numeric',
                'answer': '5',
                'tolerance': 0.01,
                'points_base': 150,
                'category': 'Matemáticas',
                'order': 3
            },
            {
                'title': 'Patrón de texto',
                'statement': '## Encuentra el patrón\n\nIntroduce un código que tenga el formato: ABC-1234',
                'type': 'regex',
                'answer': '^[A-Z]{3}-\\d{4}$',
                'points_base': 200,
                'category': 'Lógica',
                'order': 4
            },
            {
                'title': 'El valor de Pi',
                'statement': '## Matemáticas avanzadas\n\n¿Cuál es el valor de Pi con 2 decimales?',
                'type': 'numeric',
                'answer': '3.14',
                'tolerance': 0.01,
                'points_base': 250,
                'category': 'Matemáticas',
                'order': 5
            },
            {
                'title': 'Secuencia de Fibonacci',
                'statement': '## Secuencia de Fibonacci\n\n¿Cuál es el 10º número de Fibonacci? (0, 1, 1, 2, 3, 5...)',
                'type': 'numeric',
                'answer': '55',
                'points_base': 300,
                'category': 'Matemáticas',
                'order': 6
            },
            {
                'title': 'El reto final',
                'statement': '## ¡Último reto!\n\nIntroduce la clave final: VICTORIA',
                'type': 'flag',
                'answer': 'VICTORIA',
                'case_sensitive': False,
                'points_base': 500,
                'category': 'Final',
                'order': 7
            }
        ]

        challenges = []
        for ch_data in challenges_data:
            challenge = Challenge(
                activity_id=activity.id,
                **ch_data
            )
            db.session.add(challenge)
            db.session.flush()
            challenges.append(challenge)

        # Configurar requisitos (progresión)
        # El reto 2 requiere completar el reto 1
        challenges[1].set_requirements([challenges[0].id])

        # El reto 3 y 4 requieren completar el reto 2
        challenges[2].set_requirements([challenges[1].id])
        challenges[3].set_requirements([challenges[1].id])

        # El reto 5 y 6 requieren completar los retos 3 y 4
        challenges[4].set_requirements([challenges[2].id, challenges[3].id])
        challenges[5].set_requirements([challenges[2].id, challenges[3].id])

        # El reto final requiere todos los anteriores
        challenges[6].set_requirements([challenges[4].id, challenges[5].id])

        db.session.commit()
        print(f"✅ Creados {len(challenges)} retos")

        # Crear pistas
        print("💡 Creando pistas...")

        hints_data = [
            (challenges[0], 'Es un número entre 3 y 5', 10),
            (challenges[0], 'Suma los dedos de una mano menos uno', 20),
            (challenges[1], 'Busca la palabra FLAG seguida de llaves', 15),
            (challenges[1], 'La respuesta está en inglés', 25),
            (challenges[2], 'Recuerda que x² significa x multiplicado por sí mismo', 20),
            (challenges[3], 'Tres letras mayúsculas, un guión y cuatro números', 30),
            (challenges[4], 'Es 22/7 aproximadamente', 25),
            (challenges[5], 'Suma los dos números anteriores en la secuencia', 40),
            (challenges[6], 'La palabra significa ganar o triunfar', 50)
        ]

        for challenge, content, cost in hints_data:
            hint = Hint(
                challenge_id=challenge.id,
                content=content,
                cost_points=cost,
                order=len([h for h in challenge.hints]) + 1
            )
            db.session.add(hint)

        db.session.commit()
        print(f"✅ Creadas {len(hints_data)} pistas")

        # Resumen
        print("\n" + "="*50)
        print("🎉 ¡Datos de ejemplo cargados exitosamente!")
        print("="*50)
        print("\n📋 CREDENCIALES:")
        print("\nAdministrador:")
        print("  Email: admin@escaperoom.com")
        print("  Password: admin123")
        print("\nProfesor:")
        print("  Email: profesor@escaperoom.com")
        print("  Password: teacher123")
        print("\nEstudiantes (1-6):")
        print("  Email: estudiante[1-6]@escaperoom.com")
        print("  Password: student123")
        print("\n📊 EQUIPOS CREADOS:")
        for team in teams:
            print(f"  - {team.logo} {team.name}")
            print(f"    Código de unión: {team.join_code}")
        print("\n🎯 ACTIVIDAD:")
        print(f"  - {activity.name}")
        print(f"  - {len(challenges)} retos")
        print(f"  - {len(hints_data)} pistas")
        print("="*50)


if __name__ == '__main__':
    seed_database()
