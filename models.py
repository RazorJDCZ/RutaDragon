from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
import json

db = SQLAlchemy()


# Association table for team members
team_members = db.Table('team_members',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('team_id', db.Integer, db.ForeignKey('team.id'), primary_key=True),
    db.Column('joined_at', db.DateTime, default=datetime.utcnow)
)


class User(UserMixin, db.Model):
    """User model for authentication and role management"""
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100))
    role = db.Column(db.String(20), default='student')  # admin, teacher, operator, student
    verified = db.Column(db.Boolean, default=False)
    banned = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    # Relationships
    teams = db.relationship('Team', secondary=team_members, back_populates='members')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_role(self, *roles):
        return self.role in roles

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'name': self.name,
            'role': self.role,
            'verified': self.verified
        }


class Activity(db.Model):
    """Escape room activity/event"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    state = db.Column(db.String(20), default='draft')  # draft, active, finished, archived
    config = db.Column(db.Text)  # JSON config: scoring rules, freeze time, etc.
    start_at = db.Column(db.DateTime)
    end_at = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    turns = db.relationship('Turn', back_populates='activity', cascade='all, delete-orphan')
    challenges = db.relationship('Challenge', back_populates='activity', cascade='all, delete-orphan')
    teams = db.relationship('Team', back_populates='activity', cascade='all, delete-orphan')
    creator = db.relationship('User', foreign_keys=[created_by])

    def get_config(self):
        return json.loads(self.config) if self.config else {}

    def set_config(self, config_dict):
        self.config = json.dumps(config_dict)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'state': self.state,
            'config': self.get_config(),
            'start_at': self.start_at.isoformat() if self.start_at else None,
            'end_at': self.end_at.isoformat() if self.end_at else None
        }


class Turn(db.Model):
    """Time-boxed session within an activity"""
    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.Integer, db.ForeignKey('activity.id'), nullable=False)
    name = db.Column(db.String(100))
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    capacity = db.Column(db.Integer)  # Max teams allowed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    activity = db.relationship('Activity', back_populates='turns')

    def is_active(self):
        now = datetime.utcnow()
        return self.start_at <= now <= self.end_at

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'start_at': self.start_at.isoformat(),
            'end_at': self.end_at.isoformat(),
            'capacity': self.capacity,
            'is_active': self.is_active()
        }


class Team(db.Model):
    """Team participating in an activity"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('activity.id'), nullable=False)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    join_code = db.Column(db.String(20), unique=True, index=True)  # Code for students to join
    logo = db.Column(db.String(200))  # emoji or image path
    captain_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    min_size = db.Column(db.Integer, default=1)
    max_size = db.Column(db.Integer, default=5)
    banned = db.Column(db.Boolean, default=False)
    hidden = db.Column(db.Boolean, default=False)  # Hide from public scoreboard
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    activity = db.relationship('Activity', back_populates='teams')
    members = db.relationship('User', secondary=team_members, back_populates='teams')
    captain = db.relationship('User', foreign_keys=[captain_id])
    submissions = db.relationship('Submission', back_populates='team', cascade='all, delete-orphan')
    solves = db.relationship('Solve', back_populates='team', cascade='all, delete-orphan')
    penalties = db.relationship('Penalty', back_populates='team', cascade='all, delete-orphan')
    score_events = db.relationship('ScoreEvent', back_populates='team', cascade='all, delete-orphan')
    hint_usages = db.relationship('HintUsage', back_populates='team', cascade='all, delete-orphan')

    def __init__(self, **kwargs):
        super(Team, self).__init__(**kwargs)
        if not self.token:
            self.token = secrets.token_urlsafe(32)
        if not self.join_code:
            self.join_code = secrets.token_urlsafe(8).upper()

    def get_score(self):
        """Calculate total score from score events"""
        total = sum(event.delta for event in self.score_events)
        return total

    def to_dict(self, include_token=False):
        data = {
            'id': self.id,
            'name': self.name,
            'logo': self.logo,
            'members_count': len(self.members),
            'score': self.get_score(),
            'banned': self.banned
        }
        if include_token:
            data['token'] = self.token
            data['join_code'] = self.join_code
        return data


class Challenge(db.Model):
    """Puzzle/challenge in an activity"""
    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.Integer, db.ForeignKey('activity.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    statement = db.Column(db.Text)  # Markdown content
    category = db.Column(db.String(50))
    tags = db.Column(db.String(200))  # Comma-separated
    order = db.Column(db.Integer, default=0)

    # Challenge type and validation
    type = db.Column(db.String(30), default='flag')  # flag, numeric, regex, multiple_choice, file_upload, external
    answer = db.Column(db.Text)  # Expected answer (or JSON for complex validation)
    case_sensitive = db.Column(db.Boolean, default=False)
    tolerance = db.Column(db.Float)  # For numeric challenges

    # Scoring
    points_base = db.Column(db.Integer, default=100)
    dynamic_scoring = db.Column(db.Boolean, default=False)
    min_points = db.Column(db.Integer, default=10)  # Minimum points if dynamic

    # Progression
    requirements = db.Column(db.Text)  # JSON array of challenge IDs required
    unlock_at = db.Column(db.DateTime)  # Time-based unlock
    unlock_points = db.Column(db.Integer)  # Points-based unlock

    # Limits
    max_attempts = db.Column(db.Integer)
    attempt_penalty = db.Column(db.Integer, default=0)  # Points deducted per wrong attempt

    # Metadata
    visible = db.Column(db.Boolean, default=True)
    attachments = db.Column(db.Text)  # JSON array of file paths
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    activity = db.relationship('Activity', back_populates='challenges')
    hints = db.relationship('Hint', back_populates='challenge', cascade='all, delete-orphan')
    submissions = db.relationship('Submission', back_populates='challenge', cascade='all, delete-orphan')
    solves = db.relationship('Solve', back_populates='challenge', cascade='all, delete-orphan')

    def get_requirements(self):
        return json.loads(self.requirements) if self.requirements else []

    def set_requirements(self, req_list):
        self.requirements = json.dumps(req_list)

    def get_attachments(self):
        return json.loads(self.attachments) if self.attachments else []

    def set_attachments(self, attach_list):
        self.attachments = json.dumps(attach_list)

    def validate_answer(self, submitted_answer):
        """Validate a submitted answer based on challenge type"""
        if self.type == 'flag':
            if self.case_sensitive:
                return submitted_answer == self.answer
            else:
                return submitted_answer.lower() == self.answer.lower()

        elif self.type == 'numeric':
            try:
                submitted_val = float(submitted_answer)
                expected_val = float(self.answer)
                if self.tolerance:
                    return abs(submitted_val - expected_val) < self.tolerance
                return submitted_val == expected_val
            except (ValueError, TypeError):
                return False

        elif self.type == 'regex':
            import re
            try:
                pattern = re.compile(self.answer)
                return bool(pattern.match(submitted_answer))
            except re.error:
                return False

        elif self.type == 'multiple_choice':
            # Answer stored as JSON: {"correct": "A", "options": {...}}
            answer_data = json.loads(self.answer)
            return submitted_answer == answer_data.get('correct')

        return False

    def calculate_points(self):
        """Calculate current points for this challenge"""
        if not self.dynamic_scoring:
            return self.points_base

        # Dynamic scoring based on number of solves
        solve_count = len(self.solves)
        if solve_count == 0:
            return self.points_base

        # Formula: points = max(min_points, base * 1/(1 + 0.1*n))
        alpha = 0.1
        points = self.points_base / (1 + alpha * solve_count)
        return max(self.min_points, int(points))

    def to_dict(self, include_answer=False):
        data = {
            'id': self.id,
            'title': self.title,
            'statement': self.statement,
            'category': self.category,
            'type': self.type,
            'points': self.calculate_points(),
            'requirements': self.get_requirements(),
            'attachments': self.get_attachments(),
            'max_attempts': self.max_attempts
        }
        if include_answer:
            data['answer'] = self.answer
        return data


class Hint(db.Model):
    """Hint for a challenge"""
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)  # Markdown
    cost_points = db.Column(db.Integer, default=0)
    order = db.Column(db.Integer, default=0)
    unlock_after_minutes = db.Column(db.Integer)  # Auto-unlock after X minutes
    unlock_after_attempts = db.Column(db.Integer)  # Auto-unlock after X failed attempts
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    challenge = db.relationship('Challenge', back_populates='hints')
    usages = db.relationship('HintUsage', back_populates='hint', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'content': self.content,
            'cost_points': self.cost_points,
            'order': self.order
        }


class HintUsage(db.Model):
    """Track when teams use hints"""
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    hint_id = db.Column(db.Integer, db.ForeignKey('hint.id'), nullable=False)
    used_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    team = db.relationship('Team', back_populates='hint_usages')
    hint = db.relationship('Hint', back_populates='usages')


class Submission(db.Model):
    """All submission attempts"""
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'), nullable=False)
    answer = db.Column(db.Text)
    correct = db.Column(db.Boolean, default=False)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # Relationships
    team = db.relationship('Team', back_populates='submissions')
    challenge = db.relationship('Challenge', back_populates='submissions')

    def to_dict(self):
        return {
            'id': self.id,
            'challenge_id': self.challenge_id,
            'correct': self.correct,
            'created_at': self.created_at.isoformat()
        }


class Solve(db.Model):
    """Successful challenge completions"""
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'), nullable=False)
    solved_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    points_awarded = db.Column(db.Integer)

    # Relationships
    team = db.relationship('Team', back_populates='solves')
    challenge = db.relationship('Challenge', back_populates='solves')

    # Unique constraint: a team can only solve a challenge once
    __table_args__ = (db.UniqueConstraint('team_id', 'challenge_id', name='_team_challenge_uc'),)

    def to_dict(self):
        return {
            'challenge_id': self.challenge_id,
            'solved_at': self.solved_at.isoformat(),
            'points_awarded': self.points_awarded
        }


class Penalty(db.Model):
    """Penalties applied to teams"""
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'))
    kind = db.Column(db.String(30))  # hint, wrong_attempt, manual, etc.
    delta_points = db.Column(db.Integer)  # Negative value
    reason = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    team = db.relationship('Team', back_populates='penalties')

    def to_dict(self):
        return {
            'kind': self.kind,
            'delta_points': self.delta_points,
            'reason': self.reason,
            'created_at': self.created_at.isoformat()
        }


class ScoreEvent(db.Model):
    """All scoring events for teams"""
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    delta = db.Column(db.Integer, nullable=False)  # Points change (positive or negative)
    reason = db.Column(db.String(200))  # Description of the event
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # Relationships
    team = db.relationship('Team', back_populates='score_events')

    def to_dict(self):
        return {
            'delta': self.delta,
            'reason': self.reason,
            'challenge_id': self.challenge_id,
            'created_at': self.created_at.isoformat()
        }
