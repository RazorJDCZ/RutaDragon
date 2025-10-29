from functools import wraps
from flask import request, jsonify, g
from flask_login import current_user
from models import Team, db
import secrets
from datetime import datetime, timedelta


# Rate limiting storage (in-memory, use Redis in production)
rate_limit_storage = {}


def check_rate_limit(key, max_requests, window_seconds=60):
    """Simple rate limiting check"""
    now = datetime.utcnow()
    window_start = now - timedelta(seconds=window_seconds)

    if key not in rate_limit_storage:
        rate_limit_storage[key] = []

    # Remove old requests
    rate_limit_storage[key] = [
        timestamp for timestamp in rate_limit_storage[key]
        if timestamp > window_start
    ]

    # Check limit
    if len(rate_limit_storage[key]) >= max_requests:
        return False

    # Add current request
    rate_limit_storage[key].append(now)
    return True


def rate_limit(max_requests=10, window_seconds=60, key_func=None):
    """Rate limiting decorator"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if key_func:
                key = key_func()
            else:
                key = request.remote_addr

            if not check_rate_limit(f'rate_limit:{key}:{f.__name__}', max_requests, window_seconds):
                return jsonify({'error': 'Rate limit exceeded'}), 429

            return f(*args, **kwargs)
        return decorated_function
    return decorator


def login_required(f):
    """Require user to be logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        if current_user.banned:
            return jsonify({'error': 'Account banned'}), 403
        return f(*args, **kwargs)
    return decorated_function


def role_required(*roles):
    """Require user to have specific role(s)"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return jsonify({'error': 'Authentication required'}), 401
            if current_user.banned:
                return jsonify({'error': 'Account banned'}), 403
            if not current_user.has_role(*roles):
                return jsonify({'error': 'Insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def team_token_required(f):
    """Require valid team token in Authorization header"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Team token required'}), 401

        token = auth_header.split(' ')[1]
        team = Team.query.filter_by(token=token).first()

        if not team:
            return jsonify({'error': 'Invalid team token'}), 401

        if team.banned:
            return jsonify({'error': 'Team is banned'}), 403

        # Store team in g for use in the route
        g.team = team
        return f(*args, **kwargs)
    return decorated_function


def get_current_team():
    """Get current team from token or user context"""
    # Try to get from token first
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        team = Team.query.filter_by(token=token).first()
        if team:
            return team

    # Try to get from logged-in user
    if current_user.is_authenticated and current_user.teams:
        # Get team for current activity (you might need to pass activity_id)
        activity_id = request.args.get('activity_id')
        if not activity_id and request.method in ['POST', 'PUT', 'PATCH']:
            try:
                activity_id = request.get_json(silent=True).get('activity_id') if request.get_json(silent=True) else None
            except:
                pass

        if activity_id:
            for team in current_user.teams:
                if team.activity_id == int(activity_id):
                    return team
        # Return first team if no activity specified
        return current_user.teams[0] if current_user.teams else None

    return None
