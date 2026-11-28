document.querySelectorAll('.role-option').forEach((option) => {
  option.addEventListener('click', () => {
    document.querySelectorAll('.role-option').forEach((node) => {
      node.classList.remove('active');
      node.setAttribute('aria-pressed', 'false');
    });
    option.classList.add('active');
    option.setAttribute('aria-pressed', 'true');
    const role = option.dataset.role;
    const input = document.getElementById('role-input');
    if (input) input.value = role;
    document.querySelectorAll('.organizer-only').forEach((node) => { node.style.display = role === 'organizer' ? 'flex' : 'none'; });
    document.querySelectorAll('.attendee-only').forEach((node) => { node.style.display = role === 'attendee' ? 'flex' : 'none'; });
  });
});

const loginForm = document.getElementById('login-form');
if (loginForm) {
  loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const error = document.getElementById('form-error');
    error.textContent = '';
    try {
      await EventoraAPI.apiFetch('/api/auth/login/', {
        method: 'POST',
        body: JSON.stringify({ email: loginForm.email.value, password: loginForm.password.value })
      });
      window.location.href = '/';
    } catch (err) {
      error.textContent = err.message;
    }
  });
}

const registerForm = document.getElementById('register-form');
if (registerForm) {
  registerForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const error = document.getElementById('form-error');
    error.textContent = '';
    if (registerForm.password.value !== registerForm.password2.value) {
      error.textContent = 'Passwords do not match.';
      return;
    }
    const payload = {
      email: registerForm.email.value,
      username: registerForm.username.value,
      password: registerForm.password.value,
      password2: registerForm.password2.value,
      first_name: registerForm.first_name.value,
      last_name: registerForm.last_name.value,
      role: registerForm.role.value,
      preferred_location: registerForm.preferred_location.value
    };
    if (payload.role === 'organizer') payload.organization_name = registerForm.organization_name.value;
    else payload.interests = Array.from(registerForm.querySelectorAll('input[name="interests"]:checked')).map((node) => Number(node.value));
    try {
      await EventoraAPI.apiFetch('/api/auth/register/', { method: 'POST', body: JSON.stringify(payload) });
      EventoraAPI.toast('Account created. Welcome to Eventora.');
      window.location.href = '/dashboard/';
    } catch (err) {
      error.textContent = err.message;
    }
  });
}
