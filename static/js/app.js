// API Base URL
const API_BASE = '';

// WebSocket connection
let socket = null;

// Initialize WebSocket connection
function initWebSocket(activityId) {
    if (socket) return;

    socket = io();

    socket.on('connect', () => {
        console.log('WebSocket connected');
        if (activityId) {
            socket.emit('join_activity', { activity_id: activityId });
        }
    });

    socket.on('disconnect', () => {
        console.log('WebSocket disconnected');
    });

    socket.on('score_update', (data) => {
        console.log('Score update:', data);
        handleScoreUpdate(data);
    });

    socket.on('challenge_unlocked', (data) => {
        console.log('Challenge unlocked:', data);
        showAlert('success', `¡Nuevo reto desbloqueado: ${data.challenge_title}!`);
    });

    socket.on('hint_used', (data) => {
        console.log('Hint used:', data);
    });
}

// API Helper Functions
async function apiRequest(endpoint, method = 'GET', data = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json'
        },
        credentials: 'same-origin'
    };

    if (data) {
        options.body = JSON.stringify(data);
    }

    const response = await fetch(API_BASE + endpoint, options);
    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.error || 'Request failed');
    }

    return result;
}

// Authentication
async function login(email, password) {
    try {
        const result = await apiRequest('/api/auth/login', 'POST', { email, password });
        showAlert('success', 'Login exitoso');
        setTimeout(() => window.location.href = '/dashboard', 1000);
    } catch (error) {
        showAlert('error', error.message);
    }
}

async function register(email, password, name) {
    try {
        const result = await apiRequest('/api/auth/register', 'POST', { email, password, name });
        showAlert('success', 'Registro exitoso. Por favor inicia sesión.');
        setTimeout(() => window.location.href = '/login', 1500);
    } catch (error) {
        showAlert('error', error.message);
    }
}

async function logout() {
    try {
        await apiRequest('/api/auth/logout', 'POST');
        window.location.href = '/login';
    } catch (error) {
        console.error('Logout error:', error);
        window.location.href = '/login';
    }
}

// Team Management
async function createTeam(activityId, teamName) {
    try {
        const result = await apiRequest(`/api/activities/${activityId}/teams`, 'POST', {
            name: teamName
        });
        showAlert('success', `Equipo "${teamName}" creado exitosamente`);
        return result;
    } catch (error) {
        showAlert('error', error.message);
        throw error;
    }
}

async function joinTeam(joinCode) {
    try {
        const result = await apiRequest('/api/teams/join', 'POST', { join_code: joinCode });
        showAlert('success', 'Te uniste al equipo exitosamente');
        return result;
    } catch (error) {
        showAlert('error', error.message);
        throw error;
    }
}

// Challenge Management
async function getChallenges(activityId) {
    try {
        return await apiRequest(`/api/activities/${activityId}/challenges`);
    } catch (error) {
        showAlert('error', error.message);
        return [];
    }
}

async function submitAnswer(challengeId, answer) {
    try {
        const result = await apiRequest(`/api/challenges/${challengeId}/submit`, 'POST', { answer });

        if (result.correct) {
            showAlert('success', `¡Correcto! +${result.points_awarded} puntos`);

            if (result.unlocked_challenges && result.unlocked_challenges.length > 0) {
                result.unlocked_challenges.forEach(ch => {
                    showAlert('info', `Nuevo reto desbloqueado: ${ch.title}`);
                });
            }
        } else {
            showAlert('error', 'Respuesta incorrecta');
            if (result.penalty) {
                showAlert('warning', `Penalización: -${result.penalty} puntos`);
            }
        }

        return result;
    } catch (error) {
        showAlert('error', error.message);
        throw error;
    }
}

async function useHint(hintId) {
    try {
        const result = await apiRequest(`/api/hints/${hintId}/use`, 'POST');
        showAlert('info', `Pista revelada. Costo: ${result.cost} puntos`);
        return result;
    } catch (error) {
        showAlert('error', error.message);
        throw error;
    }
}

// Scoreboard
async function getScoreboard(activityId) {
    try {
        return await apiRequest(`/api/activities/${activityId}/scoreboard`);
    } catch (error) {
        showAlert('error', error.message);
        return [];
    }
}

async function refreshScoreboard(activityId, containerId) {
    const scoreboard = await getScoreboard(activityId);
    const container = document.getElementById(containerId);

    if (!container) return;

    let html = `
        <table class="scoreboard-table">
            <thead>
                <tr>
                    <th>Rank</th>
                    <th>Equipo</th>
                    <th>Puntos</th>
                    <th>Retos</th>
                </tr>
            </thead>
            <tbody>
    `;

    scoreboard.forEach(entry => {
        const rankClass = entry.rank <= 3 ? `rank-${entry.rank}` : '';
        html += `
            <tr>
                <td><span class="rank-badge ${rankClass}">${entry.rank}</span></td>
                <td>${entry.logo || ''} ${entry.team_name}</td>
                <td><strong>${entry.score}</strong></td>
                <td>${entry.solve_count}</td>
            </tr>
        `;
    });

    html += '</tbody></table>';
    container.innerHTML = html;
}

// UI Helpers
function showAlert(type, message) {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;

    const container = document.querySelector('.container');
    if (container) {
        container.insertBefore(alertDiv, container.firstChild);

        setTimeout(() => {
            alertDiv.remove();
        }, 5000);
    } else {
        alert(message);
    }
}

function showModal(title, content) {
    const modal = document.getElementById('modal');
    if (!modal) return;

    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = content;
    modal.style.display = 'block';
}

function closeModal() {
    const modal = document.getElementById('modal');
    if (modal) {
        modal.style.display = 'none';
    }
}

function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleString('es-ES');
}

function formatTimeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const seconds = Math.floor((now - date) / 1000);

    if (seconds < 60) return `hace ${seconds}s`;
    if (seconds < 3600) return `hace ${Math.floor(seconds / 60)}m`;
    if (seconds < 86400) return `hace ${Math.floor(seconds / 3600)}h`;
    return `hace ${Math.floor(seconds / 86400)}d`;
}

// Challenge Display
function renderChallenge(challenge) {
    const solvedClass = challenge.solved ? 'solved' : '';
    const lockedClass = !challenge.unlocked ? 'locked' : '';
    const badge = challenge.solved ?
        '<span class="challenge-badge badge-solved">✓ Resuelto</span>' :
        (!challenge.unlocked ? '<span class="challenge-badge badge-locked">🔒 Bloqueado</span>' : '');

    return `
        <div class="challenge-card ${solvedClass} ${lockedClass}" onclick="openChallenge(${challenge.id})">
            ${badge}
            <h3>${challenge.title}</h3>
            <p class="challenge-points">${challenge.points} pts</p>
            <p>${challenge.category || 'General'}</p>
        </div>
    `;
}

function openChallenge(challengeId) {
    // This should be implemented to show challenge details in a modal
    window.location.href = `/challenge/${challengeId}`;
}

// Score update handler
function handleScoreUpdate(data) {
    // Update scoreboard if visible
    const scoreboardContainer = document.getElementById('scoreboard-container');
    if (scoreboardContainer) {
        const activityId = scoreboardContainer.dataset.activityId;
        refreshScoreboard(activityId, 'scoreboard-container');
    }

    // Update team score if visible
    const teamScoreElement = document.getElementById('team-score');
    if (teamScoreElement && data.team_id == teamScoreElement.dataset.teamId) {
        teamScoreElement.textContent = data.score;
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    // Close modal when clicking outside
    window.onclick = function(event) {
        const modal = document.getElementById('modal');
        if (event.target == modal) {
            closeModal();
        }
    };

    // Auto-refresh scoreboard every 30 seconds if present
    const scoreboardContainer = document.getElementById('scoreboard-container');
    if (scoreboardContainer) {
        const activityId = scoreboardContainer.dataset.activityId;
        if (activityId) {
            initWebSocket(activityId);
            setInterval(() => {
                refreshScoreboard(activityId, 'scoreboard-container');
            }, 30000);
        }
    }
});
