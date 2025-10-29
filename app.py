import os
from flask import Flask, request, jsonify, render_template, redirect, url_for, send_from_directory
from flask_login import LoginManager, login_user, logout_user, current_user
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
from werkzeug.utils import secure_filename
from datetime import datetime
import json

from config import config
from models import db, User, Activity, Turn, Team, Challenge, Hint, Submission, Solve, Penalty, ScoreEvent, HintUsage
from auth import login_required, role_required, team_token_required, rate_limit, get_current_team

# Initialize Flask app
app = Flask(__name__)
env = os.environ.get('FLASK_ENV', 'development')
app.config.from_object(config[env])

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
socketio = SocketIO(app, cors_allowed_origins=app.config['SOCKETIO_CORS_ALLOWED_ORIGINS'], async_mode='threading')
CORS(app, resources={r"/api/*": {"origins": app.config['CORS_ORIGINS']}})

# Create upload folder
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ============================================================================
# AUTHENTICATION ROUTES
# ============================================================================

@app.route('/api/auth/register', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def register():
    """Register a new user"""
    data = request.get_json()

    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'error': 'Email and password required'}), 400

    # Check if user exists
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Email already registered'}), 400

    # Create user
    user = User(
        email=data['email'],
        name=data.get('name', ''),
        role=data.get('role', 'student')
    )
    user.set_password(data['password'])

    db.session.add(user)
    db.session.commit()

    return jsonify({
        'message': 'User registered successfully',
        'user': user.to_dict()
    }), 201


@app.route('/api/auth/login', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def login():
    """User login"""
    data = request.get_json()

    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'error': 'Email and password required'}), 400

    user = User.query.filter_by(email=data['email']).first()

    if not user or not user.check_password(data['password']):
        return jsonify({'error': 'Invalid credentials'}), 401

    if user.banned:
        return jsonify({'error': 'Account banned'}), 403

    login_user(user, remember=True)
    user.last_login = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'message': 'Login successful',
        'user': user.to_dict()
    }), 200


@app.route('/api/auth/logout', methods=['POST'])
@login_required
def logout():
    """User logout"""
    logout_user()
    return jsonify({'message': 'Logout successful'}), 200


@app.route('/api/auth/me', methods=['GET'])
@login_required
def get_current_user():
    """Get current user info"""
    return jsonify(current_user.to_dict()), 200


# ============================================================================
# ACTIVITY ROUTES
# ============================================================================

@app.route('/api/activities', methods=['GET'])
def get_activities():
    """Get all activities (filtered by state for students)"""
    if current_user.is_authenticated and current_user.has_role('admin', 'teacher'):
        activities = Activity.query.all()
    else:
        activities = Activity.query.filter_by(state='active').all()

    return jsonify([a.to_dict() for a in activities]), 200


@app.route('/api/activities/<int:activity_id>', methods=['GET'])
def get_activity(activity_id):
    """Get activity details"""
    activity = Activity.query.get_or_404(activity_id)

    # Students can only see active activities
    if not current_user.is_authenticated or not current_user.has_role('admin', 'teacher'):
        if activity.state != 'active':
            return jsonify({'error': 'Activity not available'}), 404

    return jsonify(activity.to_dict()), 200


@app.route('/api/activities', methods=['POST'])
@role_required('admin', 'teacher')
def create_activity():
    """Create new activity"""
    data = request.get_json()

    if not data or not data.get('name'):
        return jsonify({'error': 'Name required'}), 400

    activity = Activity(
        name=data['name'],
        description=data.get('description', ''),
        created_by=current_user.id
    )

    if data.get('config'):
        activity.set_config(data['config'])

    if data.get('start_at'):
        activity.start_at = datetime.fromisoformat(data['start_at'])
    if data.get('end_at'):
        activity.end_at = datetime.fromisoformat(data['end_at'])

    db.session.add(activity)
    db.session.commit()

    return jsonify(activity.to_dict()), 201


@app.route('/api/activities/<int:activity_id>', methods=['PUT'])
@role_required('admin', 'teacher')
def update_activity(activity_id):
    """Update activity"""
    activity = Activity.query.get_or_404(activity_id)
    data = request.get_json()

    if 'name' in data:
        activity.name = data['name']
    if 'description' in data:
        activity.description = data['description']
    if 'state' in data:
        activity.state = data['state']
    if 'config' in data:
        activity.set_config(data['config'])

    activity.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify(activity.to_dict()), 200


@app.route('/api/activities/<int:activity_id>/state', methods=['GET'])
def get_activity_state(activity_id):
    """Get activity state for clients"""
    activity = Activity.query.get_or_404(activity_id)
    config = activity.get_config()

    # Get current turn
    current_turn = None
    for turn in activity.turns:
        if turn.is_active():
            current_turn = turn.to_dict()
            break

    # Check if scoreboard is frozen
    freeze = config.get('freeze', False)

    return jsonify({
        'activity': activity.to_dict(),
        'turn': current_turn,
        'freeze': freeze,
        'server_time': datetime.utcnow().isoformat()
    }), 200


# ============================================================================
# TEAM ROUTES
# ============================================================================

@app.route('/api/activities/<int:activity_id>/teams', methods=['POST'])
@login_required
def create_team(activity_id):
    """Create a new team"""
    activity = Activity.query.get_or_404(activity_id)
    data = request.get_json()

    if not data or not data.get('name'):
        return jsonify({'error': 'Team name required'}), 400

    # Check if user already in a team for this activity
    for team in current_user.teams:
        if team.activity_id == activity_id:
            return jsonify({'error': 'Already in a team for this activity'}), 400

    team = Team(
        name=data['name'],
        activity_id=activity_id,
        captain_id=current_user.id,
        logo=data.get('logo', '🎯'),
        max_size=data.get('max_size', 5)
    )

    db.session.add(team)
    team.members.append(current_user)
    db.session.commit()

    return jsonify(team.to_dict(include_token=True)), 201


@app.route('/api/teams/join', methods=['POST'])
@login_required
def join_team():
    """Join a team using join code"""
    data = request.get_json()
    join_code = data.get('join_code')

    if not join_code:
        return jsonify({'error': 'Join code required'}), 400

    team = Team.query.filter_by(join_code=join_code).first()
    if not team:
        return jsonify({'error': 'Invalid join code'}), 404

    if team.banned:
        return jsonify({'error': 'Team is banned'}), 403

    # Check if user already in a team for this activity
    for user_team in current_user.teams:
        if user_team.activity_id == team.activity_id:
            return jsonify({'error': 'Already in a team for this activity'}), 400

    # Check team size
    if len(team.members) >= team.max_size:
        return jsonify({'error': 'Team is full'}), 400

    team.members.append(current_user)
    db.session.commit()

    return jsonify(team.to_dict()), 200


@app.route('/api/teams/<int:team_id>', methods=['GET'])
@login_required
def get_team(team_id):
    """Get team details"""
    team = Team.query.get_or_404(team_id)

    # Check permissions
    if current_user not in team.members and not current_user.has_role('admin', 'teacher'):
        return jsonify({'error': 'Access denied'}), 403

    return jsonify({
        **team.to_dict(include_token=True),
        'members': [{'id': m.id, 'name': m.name, 'email': m.email} for m in team.members],
        'solves': [s.to_dict() for s in team.solves],
        'score_breakdown': [e.to_dict() for e in team.score_events]
    }), 200


# ============================================================================
# CHALLENGE ROUTES
# ============================================================================

@app.route('/api/activities/<int:activity_id>/challenges', methods=['GET'])
def get_challenges(activity_id):
    """Get all challenges for an activity"""
    activity = Activity.query.get_or_404(activity_id)
    team = get_current_team()

    challenges = Challenge.query.filter_by(
        activity_id=activity_id,
        visible=True
    ).order_by(Challenge.order).all()

    result = []
    for challenge in challenges:
        challenge_data = challenge.to_dict()

        # Check if challenge is unlocked for this team
        if team:
            is_unlocked = check_challenge_unlocked(challenge, team)
            is_solved = Solve.query.filter_by(
                team_id=team.id,
                challenge_id=challenge.id
            ).first() is not None

            challenge_data['unlocked'] = is_unlocked
            challenge_data['solved'] = is_solved

            # Include hints if challenge is unlocked
            if is_unlocked:
                hints = Hint.query.filter_by(challenge_id=challenge.id).order_by(Hint.order).all()
                challenge_data['hints'] = [h.to_dict() for h in hints]

                # Mark which hints have been used
                used_hints = HintUsage.query.filter_by(team_id=team.id).all()
                used_hint_ids = {uh.hint_id for uh in used_hints}
                for hint_data in challenge_data['hints']:
                    hint_data['used'] = hint_data['id'] in used_hint_ids

        result.append(challenge_data)

    return jsonify(result), 200


@app.route('/api/challenges', methods=['POST'])
@role_required('admin', 'teacher')
def create_challenge():
    """Create new challenge"""
    data = request.get_json()

    if not data or not data.get('activity_id') or not data.get('title'):
        return jsonify({'error': 'Activity ID and title required'}), 400

    challenge = Challenge(
        activity_id=data['activity_id'],
        title=data['title'],
        statement=data.get('statement', ''),
        category=data.get('category', ''),
        type=data.get('type', 'flag'),
        answer=data.get('answer', ''),
        points_base=data.get('points_base', 100),
        dynamic_scoring=data.get('dynamic_scoring', False),
        case_sensitive=data.get('case_sensitive', False),
        tolerance=data.get('tolerance'),
        max_attempts=data.get('max_attempts'),
        order=data.get('order', 0)
    )

    if data.get('requirements'):
        challenge.set_requirements(data['requirements'])

    db.session.add(challenge)
    db.session.commit()

    return jsonify(challenge.to_dict(include_answer=True)), 201


@app.route('/api/challenges/<int:challenge_id>', methods=['PUT'])
@role_required('admin', 'teacher')
def update_challenge(challenge_id):
    """Update challenge"""
    challenge = Challenge.query.get_or_404(challenge_id)
    data = request.get_json()

    # Update fields
    for field in ['title', 'statement', 'category', 'type', 'answer', 'points_base',
                  'dynamic_scoring', 'case_sensitive', 'tolerance', 'max_attempts', 'visible']:
        if field in data:
            setattr(challenge, field, data[field])

    if 'requirements' in data:
        challenge.set_requirements(data['requirements'])

    challenge.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify(challenge.to_dict(include_answer=True)), 200


@app.route('/api/challenges/<int:challenge_id>/submit', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60, key_func=lambda: f"{get_current_team().id if get_current_team() else 'none'}")
def submit_challenge(challenge_id):
    """Submit answer to challenge"""
    challenge = Challenge.query.get_or_404(challenge_id)
    team = get_current_team()

    if not team:
        return jsonify({'error': 'Team authentication required'}), 401

    if team.banned:
        return jsonify({'error': 'Team is banned'}), 403

    data = request.get_json()
    answer = data.get('answer', '')

    # Check if already solved
    existing_solve = Solve.query.filter_by(
        team_id=team.id,
        challenge_id=challenge_id
    ).first()

    if existing_solve:
        return jsonify({'error': 'Challenge already solved'}), 400

    # Check if unlocked
    if not check_challenge_unlocked(challenge, team):
        return jsonify({'error': 'Challenge is locked'}), 403

    # Check max attempts
    if challenge.max_attempts:
        attempt_count = Submission.query.filter_by(
            team_id=team.id,
            challenge_id=challenge_id
        ).count()

        if attempt_count >= challenge.max_attempts:
            return jsonify({'error': 'Maximum attempts exceeded'}), 400

    # Validate answer
    is_correct = challenge.validate_answer(answer)

    # Create submission record
    submission = Submission(
        team_id=team.id,
        challenge_id=challenge_id,
        answer=answer,
        correct=is_correct,
        ip_address=request.remote_addr
    )
    db.session.add(submission)

    response_data = {'correct': is_correct}

    if is_correct:
        # Calculate points
        points = challenge.calculate_points()

        # Create solve record
        solve = Solve(
            team_id=team.id,
            challenge_id=challenge_id,
            points_awarded=points
        )
        db.session.add(solve)

        # Add score event
        score_event = ScoreEvent(
            team_id=team.id,
            delta=points,
            reason=f'Solved: {challenge.title}',
            challenge_id=challenge_id
        )
        db.session.add(score_event)

        db.session.commit()

        # Check for newly unlocked challenges
        unlocked = get_newly_unlocked_challenges(team)

        response_data.update({
            'points_awarded': points,
            'unlocked_challenges': [c.to_dict() for c in unlocked]
        })

        # Emit WebSocket event
        emit_score_update(team)
        for unlocked_challenge in unlocked:
            emit_challenge_unlocked(team, unlocked_challenge)

    else:
        # Apply penalty if configured
        if challenge.attempt_penalty:
            penalty = Penalty(
                team_id=team.id,
                challenge_id=challenge_id,
                kind='wrong_attempt',
                delta_points=-challenge.attempt_penalty,
                reason='Wrong answer'
            )
            db.session.add(penalty)

            score_event = ScoreEvent(
                team_id=team.id,
                delta=-challenge.attempt_penalty,
                reason=f'Wrong attempt: {challenge.title}',
                challenge_id=challenge_id
            )
            db.session.add(score_event)

            db.session.commit()
            emit_score_update(team)

            response_data['penalty'] = challenge.attempt_penalty

    db.session.commit()

    return jsonify(response_data), 200


# ============================================================================
# HINT ROUTES
# ============================================================================

@app.route('/api/challenges/<int:challenge_id>/hints', methods=['POST'])
@role_required('admin', 'teacher')
def create_hint(challenge_id):
    """Create hint for challenge"""
    challenge = Challenge.query.get_or_404(challenge_id)
    data = request.get_json()

    if not data or not data.get('content'):
        return jsonify({'error': 'Hint content required'}), 400

    hint = Hint(
        challenge_id=challenge_id,
        content=data['content'],
        cost_points=data.get('cost_points', 0),
        order=data.get('order', 0)
    )

    db.session.add(hint)
    db.session.commit()

    return jsonify(hint.to_dict()), 201


@app.route('/api/hints/<int:hint_id>/use', methods=['POST'])
def use_hint(hint_id):
    """Use a hint (costs points)"""
    hint = Hint.query.get_or_404(hint_id)
    team = get_current_team()

    if not team:
        return jsonify({'error': 'Team authentication required'}), 401

    # Check if already used
    existing_usage = HintUsage.query.filter_by(
        team_id=team.id,
        hint_id=hint_id
    ).first()

    if existing_usage:
        return jsonify({'error': 'Hint already used'}), 400

    # Create hint usage record
    usage = HintUsage(
        team_id=team.id,
        hint_id=hint_id
    )
    db.session.add(usage)

    # Apply cost
    if hint.cost_points > 0:
        penalty = Penalty(
            team_id=team.id,
            challenge_id=hint.challenge_id,
            kind='hint',
            delta_points=-hint.cost_points,
            reason=f'Used hint'
        )
        db.session.add(penalty)

        score_event = ScoreEvent(
            team_id=team.id,
            delta=-hint.cost_points,
            reason=f'Hint used for: {hint.challenge.title}',
            challenge_id=hint.challenge_id
        )
        db.session.add(score_event)

    db.session.commit()

    # Emit WebSocket event
    emit_hint_used(team, hint)
    emit_score_update(team)

    return jsonify({
        'hint': hint.to_dict(),
        'cost': hint.cost_points
    }), 200


# ============================================================================
# SCORING AND RANKING ROUTES
# ============================================================================

@app.route('/api/activities/<int:activity_id>/scoreboard', methods=['GET'])
def get_scoreboard(activity_id):
    """Get scoreboard for activity"""
    activity = Activity.query.get_or_404(activity_id)
    config = activity.get_config()
    freeze = config.get('freeze', False)

    teams = Team.query.filter_by(
        activity_id=activity_id,
        banned=False,
        hidden=False
    ).all()

    scoreboard = []
    for team in teams:
        score = team.get_score()
        solve_count = len(team.solves)

        # Get last solve time for tiebreaker
        last_solve = db.session.query(Solve).filter_by(
            team_id=team.id
        ).order_by(Solve.solved_at.desc()).first()

        scoreboard.append({
            'team_id': team.id,
            'team_name': team.name,
            'logo': team.logo,
            'score': score,
            'solve_count': solve_count,
            'last_solve': last_solve.solved_at.isoformat() if last_solve else None
        })

    # Sort by score (desc), then by last solve time (asc for earlier solves)
    scoreboard.sort(key=lambda x: (-x['score'], x['last_solve'] or '9999'))

    # Add rank
    for i, entry in enumerate(scoreboard, 1):
        entry['rank'] = i

    # If frozen and user is not staff, hide recent changes
    if freeze and not (current_user.is_authenticated and current_user.has_role('admin', 'teacher')):
        # This is simplified - in production, you'd freeze at a specific time
        pass

    return jsonify(scoreboard), 200


@app.route('/api/teams/<int:team_id>/score', methods=['GET'])
def get_team_score(team_id):
    """Get detailed score breakdown for team"""
    team = Team.query.get_or_404(team_id)

    return jsonify({
        'team_id': team.id,
        'team_name': team.name,
        'total_score': team.get_score(),
        'solves': [s.to_dict() for s in team.solves],
        'penalties': [p.to_dict() for p in team.penalties],
        'score_events': [e.to_dict() for e in team.score_events]
    }), 200


# ============================================================================
# MONITORING AND ANALYTICS ROUTES
# ============================================================================

@app.route('/api/activities/<int:activity_id>/progress', methods=['GET'])
@role_required('admin', 'teacher')
def get_activity_progress(activity_id):
    """Get progress overview for all teams"""
    activity = Activity.query.get_or_404(activity_id)

    teams = Team.query.filter_by(activity_id=activity_id).all()
    challenges = Challenge.query.filter_by(activity_id=activity_id).all()

    progress = []
    for team in teams:
        team_progress = {
            'team_id': team.id,
            'team_name': team.name,
            'score': team.get_score(),
            'challenges_solved': len(team.solves),
            'total_challenges': len(challenges),
            'hints_used': len(team.hint_usages),
            'last_activity': None
        }

        # Get last activity time
        last_submission = Submission.query.filter_by(
            team_id=team.id
        ).order_by(Submission.created_at.desc()).first()

        if last_submission:
            team_progress['last_activity'] = last_submission.created_at.isoformat()
            minutes_since = (datetime.utcnow() - last_submission.created_at).total_seconds() / 60
            team_progress['stuck'] = minutes_since > 15  # Flag if no activity for 15+ minutes

        progress.append(team_progress)

    return jsonify(progress), 200


@app.route('/api/activities/<int:activity_id>/export', methods=['GET'])
@role_required('admin', 'teacher')
def export_activity_data(activity_id):
    """Export activity data as JSON"""
    activity = Activity.query.get_or_404(activity_id)

    # Gather all data
    teams = Team.query.filter_by(activity_id=activity_id).all()
    challenges = Challenge.query.filter_by(activity_id=activity_id).all()

    export_data = {
        'activity': activity.to_dict(),
        'teams': [],
        'challenges': [c.to_dict(include_answer=True) for c in challenges],
        'submissions': []
    }

    for team in teams:
        team_data = {
            'team_id': team.id,
            'team_name': team.name,
            'score': team.get_score(),
            'solves': [],
            'submissions': []
        }

        for solve in team.solves:
            team_data['solves'].append({
                'challenge_id': solve.challenge_id,
                'challenge_title': solve.challenge.title,
                'solved_at': solve.solved_at.isoformat(),
                'points_awarded': solve.points_awarded
            })

        for submission in team.submissions:
            team_data['submissions'].append({
                'challenge_id': submission.challenge_id,
                'correct': submission.correct,
                'created_at': submission.created_at.isoformat()
            })

        export_data['teams'].append(team_data)

    return jsonify(export_data), 200


# ============================================================================
# WEBSOCKET HANDLERS
# ============================================================================

@socketio.on('connect')
def handle_connect():
    """Handle WebSocket connection"""
    print(f'Client connected: {request.sid}')


@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection"""
    print(f'Client disconnected: {request.sid}')


@socketio.on('join_activity')
def handle_join_activity(data):
    """Join activity room for real-time updates"""
    activity_id = data.get('activity_id')
    if activity_id:
        room = f'activity_{activity_id}'
        join_room(room)
        emit('joined', {'room': room})


@socketio.on('leave_activity')
def handle_leave_activity(data):
    """Leave activity room"""
    activity_id = data.get('activity_id')
    if activity_id:
        room = f'activity_{activity_id}'
        leave_room(room)


def emit_score_update(team):
    """Emit score update event"""
    room = f'activity_{team.activity_id}'
    socketio.emit('score_update', {
        'team_id': team.id,
        'team_name': team.name,
        'score': team.get_score(),
        'timestamp': datetime.utcnow().isoformat()
    }, room=room)


def emit_challenge_unlocked(team, challenge):
    """Emit challenge unlocked event"""
    room = f'activity_{team.activity_id}'
    socketio.emit('challenge_unlocked', {
        'team_id': team.id,
        'challenge_id': challenge.id,
        'challenge_title': challenge.title,
        'timestamp': datetime.utcnow().isoformat()
    }, room=room)


def emit_hint_used(team, hint):
    """Emit hint used event"""
    room = f'activity_{team.activity_id}'
    socketio.emit('hint_used', {
        'team_id': team.id,
        'challenge_id': hint.challenge_id,
        'hint_cost': hint.cost_points,
        'timestamp': datetime.utcnow().isoformat()
    }, room=room)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def check_challenge_unlocked(challenge, team):
    """Check if challenge is unlocked for team"""
    # Check requirements
    requirements = challenge.get_requirements()
    if requirements:
        solved_challenge_ids = {s.challenge_id for s in team.solves}
        for req_id in requirements:
            if req_id not in solved_challenge_ids:
                return False

    # Check points-based unlock
    if challenge.unlock_points:
        if team.get_score() < challenge.unlock_points:
            return False

    # Check time-based unlock
    if challenge.unlock_at:
        if datetime.utcnow() < challenge.unlock_at:
            return False

    return True


def get_newly_unlocked_challenges(team):
    """Get challenges that just became unlocked for team"""
    all_challenges = Challenge.query.filter_by(
        activity_id=team.activity_id,
        visible=True
    ).all()

    unlocked = []
    solved_ids = {s.challenge_id for s in team.solves}

    for challenge in all_challenges:
        if challenge.id not in solved_ids and check_challenge_unlocked(challenge, team):
            # Check if this is newly unlocked (not in previous attempts)
            has_attempts = Submission.query.filter_by(
                team_id=team.id,
                challenge_id=challenge.id
            ).count() > 0

            if not has_attempts:
                unlocked.append(challenge)

    return unlocked


# ============================================================================
# FILE UPLOAD ROUTES
# ============================================================================

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


@app.route('/api/upload', methods=['POST'])
@role_required('admin', 'teacher')
def upload_file():
    """Upload file (for challenge attachments)"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # Add timestamp to avoid collisions
        filename = f"{datetime.utcnow().timestamp()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        return jsonify({
            'filename': filename,
            'url': url_for('get_upload', filename=filename)
        }), 200

    return jsonify({'error': 'File type not allowed'}), 400


@app.route('/uploads/<filename>')
def get_upload(filename):
    """Serve uploaded files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ============================================================================
# EXTERNAL INTEGRATION ROUTES
# ============================================================================

@app.route('/api/external/solve', methods=['POST'])
@team_token_required
def external_solve():
    """Mark challenge as solved from external system"""
    from flask import g
    team = g.team

    data = request.get_json()
    challenge_id = data.get('challenge_id')

    if not challenge_id:
        return jsonify({'error': 'challenge_id required'}), 400

    challenge = Challenge.query.get_or_404(challenge_id)

    # Check if already solved
    existing_solve = Solve.query.filter_by(
        team_id=team.id,
        challenge_id=challenge_id
    ).first()

    if existing_solve:
        return jsonify({'message': 'Already solved'}), 200

    # Create solve
    points = challenge.calculate_points()
    solve = Solve(
        team_id=team.id,
        challenge_id=challenge_id,
        points_awarded=points
    )
    db.session.add(solve)

    # Add score event
    score_event = ScoreEvent(
        team_id=team.id,
        delta=points,
        reason=f'Solved (external): {challenge.title}',
        challenge_id=challenge_id
    )
    db.session.add(score_event)

    # Create submission record
    submission = Submission(
        team_id=team.id,
        challenge_id=challenge_id,
        answer='[External system]',
        correct=True,
        ip_address=request.remote_addr
    )
    db.session.add(submission)

    db.session.commit()

    # Emit events
    emit_score_update(team)
    unlocked = get_newly_unlocked_challenges(team)
    for unlocked_challenge in unlocked:
        emit_challenge_unlocked(team, unlocked_challenge)

    return jsonify({
        'message': 'Challenge marked as solved',
        'points_awarded': points,
        'unlocked_challenges': [c.to_dict() for c in unlocked]
    }), 200


# ============================================================================
# MAIN APPLICATION SETUP
# ============================================================================

@app.cli.command()
def init_db():
    """Initialize the database"""
    db.create_all()
    print('Database initialized!')


@app.cli.command()
def create_admin():
    """Create admin user"""
    email = input('Admin email: ')
    password = input('Admin password: ')
    name = input('Admin name: ')

    user = User(email=email, name=name, role='admin', verified=True)
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    print(f'Admin user created: {email}')


@app.route('/')
def index():
    """Home page - redirect to login or dashboard"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login_page'))


@app.route('/login')
def login_page():
    """Login page"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('login.html')


@app.route('/dashboard')
@login_required
def dashboard():
    """Student dashboard"""
    return render_template('dashboard.html')


@app.route('/challenges')
@login_required
def challenges_page():
    """Challenges page"""
    return render_template('challenges.html')


@app.route('/scoreboard')
def scoreboard_page():
    """Public scoreboard page"""
    return render_template('scoreboard.html')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    socketio.run(app, debug=True, host='0.0.0.0', port=8000, allow_unsafe_werkzeug=True)
