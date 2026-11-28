let currentRole = '';

function setField(id, value) {
  const node = document.getElementById(id);
  if (node) node.value = value == null ? '' : value;
}

async function loadProfile() {
  try {
    const [meResponse, categoriesResponse, notificationsResponse] = await Promise.all([
      EventoraAPI.apiFetch('/api/auth/me/'),
      EventoraAPI.apiFetch('/api/auth/interests/'),
      EventoraAPI.apiFetch('/api/notifications/')
    ]);
    const user = meResponse.user || {};
    const profile = meResponse.profile || {};
    currentRole = user.role || '';
    setField('first_name', user.first_name);
    setField('last_name', user.last_name);
    setField('phone', user.phone);
    const chip = document.getElementById('role-chip');
    if (chip) chip.textContent = user.role_label || currentRole;
    document.getElementById('attendee-fields').style.display = currentRole === 'attendee' ? 'block' : 'none';
    document.getElementById('organizer-fields').style.display = currentRole === 'organizer' ? 'block' : 'none';
    if (currentRole === 'attendee') {
      setField('preferred_location', profile.preferred_location);
      setField('bio', profile.bio);
      const marketing = document.getElementById('marketing_opt_in');
      if (marketing) marketing.checked = Boolean(profile.marketing_opt_in);
      const selected = new Set(profile.interests || []);
      const list = document.getElementById('interest-list');
      list.innerHTML = '';
      (categoriesResponse.results || categoriesResponse || []).forEach((category) => {
        const label = document.createElement('label');
        label.className = 'category-pill';
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.name = 'interest';
        input.value = category.id;
        input.checked = selected.has(category.id);
        label.appendChild(input);
        label.appendChild(document.createTextNode(' ' + category.name));
        list.appendChild(label);
      });
    }
    if (currentRole === 'organizer') {
      setField('organization_name', profile.organization_name);
      setField('description', profile.description);
      setField('contact_email', profile.contact_email);
      setField('website', profile.website);
    }
    renderNotifications(notificationsResponse.results || []);
  } catch (error) {
    const target = document.getElementById('profile-error') || document.getElementById('notification-list');
    if (target) target.textContent = error.message;
  }
}

function renderNotifications(items) {
  const list = document.getElementById('notification-list');
  list.innerHTML = '';
  if (!items.length) {
    list.innerHTML = '<p class="text-muted">You are all caught up.</p>';
    return;
  }
  items.forEach((item) => {
    const row = document.createElement('div');
    row.className = 'notification-row' + (item.is_read ? '' : ' unread');
    const title = document.createElement('strong');
    title.textContent = item.title;
    const message = document.createElement('p');
    message.textContent = item.message;
    row.appendChild(title);
    row.appendChild(message);
    if (!item.is_read) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn btn-ghost btn-sm';
      button.textContent = 'Mark read';
      button.addEventListener('click', () => markNotifications([item.id]));
      row.appendChild(button);
    }
    list.appendChild(row);
  });
}

async function markNotifications(ids, all = false) {
  try {
    await EventoraAPI.apiFetch('/api/notifications/', {
      method: 'POST',
      body: JSON.stringify(all ? { all: true } : { ids: ids })
    });
    await loadProfile();
  } catch (error) {
    EventoraAPI.toast(error.message, 'error');
  }
}

async function uploadImage(fieldId, key) {
  const input = document.getElementById(fieldId);
  if (!input || !input.files || !input.files[0]) return;
  const body = new FormData();
  body.append(key, input.files[0]);
  await EventoraAPI.apiFetch('/api/auth/me/', { method: 'PATCH', body: body });
}

const profileForm = document.getElementById('profile-form');
if (profileForm) {
  profileForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const error = document.getElementById('profile-error');
    error.textContent = '';
    try {
      await EventoraAPI.apiFetch('/api/auth/me/', {
        method: 'PATCH',
        body: JSON.stringify({
          first_name: profileForm.first_name.value,
          last_name: profileForm.last_name.value,
          phone: profileForm.phone.value
        })
      });
      await uploadImage('avatar', 'avatar');
      EventoraAPI.toast('Profile updated.');
      await loadProfile();
    } catch (err) {
      error.textContent = err.message;
    }
  });
}

const savePreferences = document.getElementById('save-preferences');
if (savePreferences) {
  savePreferences.addEventListener('click', async () => {
    try {
      let payload;
      if (currentRole === 'attendee') {
        payload = {
          preferred_location: document.getElementById('preferred_location').value,
          bio: document.getElementById('bio').value,
          marketing_opt_in: document.getElementById('marketing_opt_in').checked,
          interests: Array.from(document.querySelectorAll('#interest-list input:checked')).map((node) => Number(node.value))
        };
      } else {
        payload = {
          organization_name: document.getElementById('organization_name').value,
          description: document.getElementById('description').value,
          contact_email: document.getElementById('contact_email').value,
          website: document.getElementById('website').value
        };
      }
      await EventoraAPI.apiFetch('/api/auth/me/', { method: 'PATCH', body: JSON.stringify(payload) });
      await uploadImage('logo', 'logo');
      EventoraAPI.toast('Preferences updated.');
      await loadProfile();
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

const markAll = document.getElementById('mark-all-read');
if (markAll) {
  markAll.addEventListener('click', () => markNotifications([], true));
}

loadProfile();
