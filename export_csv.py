"""
Script para exportar datos a CSV según especificación
Formato: team_id, team_name, challenge_id, challenge_title, solved_at,
         base_points, penalties, awarded_points, attempts, hints_used
"""
import csv
from app import app
from models import db, Activity, Team, Challenge, Solve, Submission, Penalty, HintUsage
from datetime import datetime


def export_activity_csv(activity_id, output_file='export.csv'):
    """Exportar datos de actividad a CSV"""
    with app.app_context():
        activity = Activity.query.get(activity_id)
        if not activity:
            print(f"❌ Actividad {activity_id} no encontrada")
            return

        print(f"📊 Exportando datos de: {activity.name}")

        teams = Team.query.filter_by(activity_id=activity_id).all()
        challenges = Challenge.query.filter_by(activity_id=activity_id).all()

        rows = []

        for team in teams:
            for challenge in challenges:
                # Buscar solve
                solve = Solve.query.filter_by(
                    team_id=team.id,
                    challenge_id=challenge.id
                ).first()

                if solve:
                    # Calcular penalizaciones para este reto
                    penalties = Penalty.query.filter_by(
                        team_id=team.id,
                        challenge_id=challenge.id
                    ).all()
                    total_penalty = sum(abs(p.delta_points) for p in penalties)

                    # Contar intentos
                    attempts = Submission.query.filter_by(
                        team_id=team.id,
                        challenge_id=challenge.id
                    ).count()

                    # Contar pistas usadas para este reto
                    hint_ids = [h.id for h in challenge.hints]
                    hints_used = HintUsage.query.filter(
                        HintUsage.team_id == team.id,
                        HintUsage.hint_id.in_(hint_ids)
                    ).count() if hint_ids else 0

                    rows.append({
                        'team_id': team.id,
                        'team_name': team.name,
                        'challenge_id': challenge.id,
                        'challenge_title': challenge.title,
                        'solved_at': solve.solved_at.isoformat(),
                        'base_points': challenge.points_base,
                        'penalties': total_penalty,
                        'awarded_points': solve.points_awarded,
                        'attempts': attempts,
                        'hints_used': hints_used
                    })

        # Escribir CSV
        if rows:
            with open(output_file, 'w', newline='', encoding='utf-8') as f:
                fieldnames = [
                    'team_id', 'team_name', 'challenge_id', 'challenge_title',
                    'solved_at', 'base_points', 'penalties', 'awarded_points',
                    'attempts', 'hints_used'
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            print(f"✅ Exportados {len(rows)} registros a {output_file}")
        else:
            print("⚠️  No hay datos para exportar")


def export_scoreboard_csv(activity_id, output_file='scoreboard.csv'):
    """Exportar ranking final a CSV"""
    with app.app_context():
        activity = Activity.query.get(activity_id)
        if not activity:
            print(f"❌ Actividad {activity_id} no encontrada")
            return

        print(f"🏆 Exportando scoreboard de: {activity.name}")

        teams = Team.query.filter_by(
            activity_id=activity_id,
            banned=False
        ).all()

        scoreboard = []
        for team in teams:
            score = team.get_score()
            solve_count = len(team.solves)

            # Último solve
            last_solve = db.session.query(Solve).filter_by(
                team_id=team.id
            ).order_by(Solve.solved_at.desc()).first()

            scoreboard.append({
                'team_id': team.id,
                'team_name': team.name,
                'score': score,
                'challenges_solved': solve_count,
                'hints_used': len(team.hint_usages),
                'total_attempts': len(team.submissions),
                'last_solve': last_solve.solved_at.isoformat() if last_solve else ''
            })

        # Ordenar por score
        scoreboard.sort(key=lambda x: (-x['score'], x['last_solve']))

        # Agregar rank
        for i, entry in enumerate(scoreboard, 1):
            entry['rank'] = i

        # Escribir CSV
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'rank', 'team_id', 'team_name', 'score', 'challenges_solved',
                'hints_used', 'total_attempts', 'last_solve'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(scoreboard)

        print(f"✅ Exportado scoreboard con {len(scoreboard)} equipos a {output_file}")


if __name__ == '__main__':
    import sys

    if len(sys.argv) < 2:
        print("Uso: python export_csv.py <activity_id> [tipo]")
        print("  tipo: 'full' (por defecto) o 'scoreboard'")
        sys.exit(1)

    activity_id = int(sys.argv[1])
    export_type = sys.argv[2] if len(sys.argv) > 2 else 'full'

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    if export_type == 'scoreboard':
        output_file = f'scoreboard_activity{activity_id}_{timestamp}.csv'
        export_scoreboard_csv(activity_id, output_file)
    else:
        output_file = f'export_activity{activity_id}_{timestamp}.csv'
        export_activity_csv(activity_id, output_file)
        # También exportar scoreboard
        scoreboard_file = f'scoreboard_activity{activity_id}_{timestamp}.csv'
        export_scoreboard_csv(activity_id, scoreboard_file)
