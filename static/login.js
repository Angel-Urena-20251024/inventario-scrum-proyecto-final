const form = document.getElementById('login-form');
const notice = document.getElementById('login-notice');
form.addEventListener('submit', async event => {
  event.preventDefault();
  const username = document.getElementById('username').value;
  const password = document.getElementById('password').value;
  notice.classList.add('error');
  if (username.length < 5 || username.length > 30) {
    notice.textContent = 'El usuario debe tener entre 5 y 30 caracteres.';
    return;
  }
  if (password.length < 8 || password.length > 64) {
    notice.textContent = 'La contraseña debe tener entre 8 y 64 caracteres.';
    return;
  }
  const button = document.getElementById('login-submit');
  button.disabled = true;
  try {
    const response = await fetch('/api/login', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({username, password})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    window.location.assign('/');
  } catch (error) {
    notice.textContent = error.message || 'No fue posible iniciar sesión.';
  } finally {
    button.disabled = false;
  }
});
