/**
 * Login & Registration Logic
 */

// Simple local storage simulated auth
const users = JSON.parse(localStorage.getItem('gw_users')) || [];

function switchTab(tab) {
    // Update tabs
    const tabs = document.querySelectorAll('.auth-tab');
    tabs.forEach(t => t.classList.remove('active'));
    
    // Update forms
    const forms = document.querySelectorAll('.auth-form');
    forms.forEach(f => f.classList.remove('active'));
    
    // Hide alerts
    document.getElementById('authAlert').style.display = 'none';

    if (tab === 'login') {
        tabs[0].classList.add('active');
        document.getElementById('loginForm').classList.add('active');
        document.querySelector('.auth-header p').textContent = 'Welcome back! Please login to continue.';
    } else {
        tabs[1].classList.add('active');
        document.getElementById('registerForm').classList.add('active');
        document.querySelector('.auth-header p').textContent = 'Create an account to gain full access.';
    }
}

function handleLogin(e) {
    e.preventDefault();
    
    const username = document.getElementById('loginUsername').value;
    const password = document.getElementById('loginPassword').value;
    const alertBox = document.getElementById('authAlert');

    // Simulate database lookup
    const user = users.find(u => u.username === username && u.password === password);

    // Also allow a default hardcoded admin account to always work for demo purposes
    if (user || (username === 'admin' && password === 'admin')) {
        // Success
        localStorage.setItem('isLoggedIn', 'true');
        localStorage.setItem('username', username);
        window.location.href = 'index.html';
    } else {
        // Failure
        alertBox.style.display = 'block';
        alertBox.textContent = 'Invalid username or password. (Hint: use admin/admin)';
        // Shake animation
        const container = document.querySelector('.auth-container');
        container.style.animation = 'none';
        container.offsetHeight; /* trigger reflow */
        container.style.animation = 'shake 0.5s cubic-bezier(.36,.07,.19,.97) both';
    }
}

function handleRegister(e) {
    e.preventDefault();
    
    const username = document.getElementById('regUsername').value;
    const email = document.getElementById('regEmail').value;
    const password = document.getElementById('regPassword').value;
    const alertBox = document.getElementById('authAlert');

    // Check if user exists
    if (users.some(u => u.username === username)) {
        alertBox.style.display = 'block';
        alertBox.textContent = 'Username already exists.';
        return;
    }

    // Add new user
    users.push({ username, email, password });
    localStorage.setItem('gw_users', JSON.stringify(users));

    // Login directly
    localStorage.setItem('isLoggedIn', 'true');
    localStorage.setItem('username', username);
    window.location.href = 'index.html';
}

// Add shake animation style to document
const style = document.createElement('style');
style.innerHTML = `
@keyframes shake {
  10%, 90% { transform: translate3d(-1px, 0, 0); }
  20%, 80% { transform: translate3d(2px, 0, 0); }
  30%, 50%, 70% { transform: translate3d(-4px, 0, 0); }
  40%, 60% { transform: translate3d(4px, 0, 0); }
}`;
document.head.appendChild(style);
