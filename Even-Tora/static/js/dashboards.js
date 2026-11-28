function fillStats(elementId, values) {
  const grid = document.getElementById(elementId);
  if (!grid) return;
  const cards = grid.querySelectorAll('.stat-card');
  values.forEach((value, index) => {
    const strong = cards[index] ? cards[index].querySelector('strong') : null;
    if (strong) strong.textContent = value;
  });
}

async function loadAttendeeDashboard() {
  if (!document.getElementById('attendee-stats')) return;
  try {
    const [summary, tickets] = await Promise.all([
      EventoraAPI.apiFetch('/api/dashboard/attendee/'),
      EventoraAPI.apiFetch('/api/tickets/')
    ]);
    fillStats('attendee-stats', [
      summary.totals.bookings,
      summary.totals.confirmed,
      summary.totals.tickets,
      EventoraAPI.money(summary.totals.spend, 'usd')
    ]);
    const upcoming = document.getElementById('upcoming-body');
    if (upcoming) {
      upcoming.innerHTML = summary.upcoming.length
        ? summary.upcoming.map((item) => `<tr><td><a href="/events/${item.slug}/"><strong>${item.title}</strong></a><br><small>${item.reference}</small></td><td>${EventoraAPI.formatDate(item.start_datetime)}</td><td>${item.venue}</td><td><span class="status-chip ${item.status}">${item.status}</span></td><td>${item.can_cancel ? `<button class="btn btn-ghost btn-sm" data-cancel-booking="${item.id}">Cancel</button>` : ''}</td></tr>`).join('')
        : '<tr><td colspan="5" class="text-muted">No upcoming confirmed events yet.</td></tr>';
    }
    const notifications = document.getElementById('notification-list');
    if (notifications) {
      notifications.innerHTML = summary.notifications.length
        ? summary.notifications.map((item) => `<div class="timeline-item"><strong>${item.title}</strong><span style="font-size:12px">${item.message}</span><small>${EventoraAPI.formatDate(item.created_at)}</small></div>`).join('')
        : '<p class="text-muted">You are all caught up.</p>';
    }
    const ticketBody = document.getElementById('ticket-body');
    if (ticketBody) {
      ticketBody.innerHTML = tickets.length
        ? tickets.map((ticket) => `<tr><td>${ticket.event_title}</td><td>${ticket.ticket_type_name || 'Admission'}</td><td>${ticket.seat_label || 'General admission'}</td><td><span class="status-chip ${ticket.status}">${ticket.status}</span></td><td><a class="btn btn-outline btn-sm" href="/tickets/${ticket.token}/">View QR</a></td></tr>`).join('')
        : '<tr><td colspan="5" class="text-muted">No tickets issued yet.</td></tr>';
    }
  } catch (error) {
    EventoraAPI.toast(error.message, 'error');
  }
}

const upcomingBody = document.getElementById('upcoming-body');
if (upcomingBody) {
  upcomingBody.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-cancel-booking]');
    if (!button) return;
    const reason = window.prompt('Why are you cancelling this booking?');
    if (reason === null) return;
    try {
      await EventoraAPI.apiFetch(`/api/bookings/${button.dataset.cancelBooking}/cancel/`, {
        method: 'POST',
        body: JSON.stringify({ reason: reason || 'Cancelled by attendee.' })
      });
      EventoraAPI.toast('Booking cancelled. Any refund will be processed automatically.');
      loadAttendeeDashboard();
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

let revenueChart = null;
let attendanceChart = null;

async function loadOrganizerDashboard() {
  if (!document.getElementById('organizer-stats')) return;
  try {
    const [data, bookings, checkins, reviews] = await Promise.all([
      EventoraAPI.apiFetch('/api/dashboard/organizer/'),
      EventoraAPI.apiFetch('/api/dashboard/organizer/bookings/'),
      EventoraAPI.apiFetch('/api/dashboard/organizer/check-ins/'),
      EventoraAPI.apiFetch('/api/dashboard/organizer/reviews/')
    ]);
    fillStats('organizer-stats', [
      data.totals.events,
      data.totals.confirmed_bookings,
      data.totals.tickets_sold,
      EventoraAPI.money(data.totals.revenue, 'usd')
    ]);
    const revenueCanvas = document.getElementById('revenue-chart');
    if (revenueCanvas && window.Chart) {
      revenueChart = new Chart(revenueCanvas, {
        type: 'line',
        data: {
          labels: data.revenue_by_month.map((item) => item.month),
          datasets: [{ label: 'Revenue', data: data.revenue_by_month.map((item) => Number(item.value)), borderColor: '#d4af37', backgroundColor: 'rgba(212,175,55,.12)', fill: true, tension: .35 }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#c9d2df' } } }, scales: { ticks: { color: '#8e9bb0' }, grid: { color: 'rgba(255,255,255,.06)' } } }
      });
    }
    const attendanceCanvas = document.getElementById('attendance-chart');
    if (attendanceCanvas && window.Chart) {
      attendanceChart = new Chart(attendanceCanvas, {
        type: 'doughnut',
        data: {
          labels: ['Checked in', 'Not checked in'],
          datasets: [{ data: [data.totals.attendance, Math.max(data.totals.tickets_sold - data.totals.attendance, 0)], backgroundColor: ['#d4af37', '#1c2742'], borderWidth: 0 }]
        },
        options: { responsive: true, maintainAspectRatio: false, cutout: '70%', plugins: { legend: { labels: { color: '#c9d2df' } } } }
      });
    }
    const body = document.getElementById('performance-body');
    if (body) {
      body.innerHTML = data.event_performance.length
        ? data.event_performance.map((event) => `<tr><td><a href="/events/${event.slug}/"><strong>${event.title}</strong></a></td><td>${EventoraAPI.formatDate(event.start_datetime)}</td><td>${event.bookings}</td><td>${event.tickets_sold}</td><td>${EventoraAPI.money(event.revenue, 'usd')}</td><td>${event.attendance}</td><td><button type="button" class="btn btn-ghost btn-sm" data-event-id="${event.id}" data-status="${event.status}">${event.status === 'published' ? 'Unpublish' : 'Publish'}</button></td></tr>`).join('')
        : '<tr><td colspan="7" class="text-muted">Create your first event below.</td></tr>';
    }
    const bookingBody = document.getElementById('booking-management-body');
    if (bookingBody) {
      const items = bookings.results || [];
      bookingBody.innerHTML = items.length
        ? items.map((item) => `<tr><td><a href="/booking/${item.reference}/"><strong>${item.reference}</strong></a><br><small>${EventoraAPI.formatDate(item.created_at)}</small></td><td><a href="/events/${item.event_slug}/">${item.event_title}</a></td><td>${item.attendee}<br><small>${item.attendee_email}</small></td><td><span class="status-chip ${item.status}">${item.status}</span></td><td>${item.checked_in}/${item.tickets}</td><td>${EventoraAPI.money(item.total, item.currency)}</td><td>${item.can_cancel ? `<button class="btn btn-ghost btn-sm" data-organizer-cancel="${item.id}">Cancel/refund</button>` : ''}</td></tr>`).join('')
        : '<tr><td colspan="7" class="text-muted">No bookings yet.</td></tr>';
    }
    const checkinBody = document.getElementById('checkin-body');
    if (checkinBody) {
      const items = checkins.results || [];
      checkinBody.innerHTML = items.length
        ? items.map((item) => `<tr><td>${item.event_title}</td><td>${item.attendee}</td><td>${item.ticket_type}</td><td>${item.seat || 'General admission'}</td><td><span class="status-chip ${item.status}">${item.status}</span></td><td>${item.checked_in_at ? EventoraAPI.formatDate(item.checked_in_at) : '—'}</td></tr>`).join('')
        : '<tr><td colspan="6" class="text-muted">No QR tickets issued yet.</td></tr>';
    }
    const reviewBody = document.getElementById('review-moderation-body');
    if (reviewBody) {
      const items = reviews.results || [];
      reviewBody.innerHTML = items.length
        ? items.map((item) => `<tr><td><a href="/events/${item.event_slug}/">${item.event_title}</a></td><td>${item.user_name}</td><td><span class="stars">${'★'.repeat(item.rating)}${'☆'.repeat(5 - item.rating)}</span></td><td>${item.comment}</td><td><button type="button" class="btn btn-gold btn-sm" data-review-approve="${item.id}">Approve</button></td></tr>`).join('')
        : '<tr><td colspan="5" class="text-muted">No pending reviews.</td></tr>';
    }
  } catch (error) {
    EventoraAPI.toast(error.message, 'error');
  }
}

const performanceBody = document.getElementById('performance-body');
if (performanceBody) {
  performanceBody.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-event-id]');
    if (!button) return;
    const action = button.dataset.status === 'published' ? 'unpublish' : 'publish';
    try {
      await EventoraAPI.apiFetch(`/api/events/${button.dataset.eventId}/${action}/`, { method: 'POST' });
      EventoraAPI.toast(`Event ${action}ed.`);
      loadOrganizerDashboard();
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

const bookingManagementBody = document.getElementById('booking-management-body');
if (bookingManagementBody) {
  bookingManagementBody.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-organizer-cancel]');
    if (!button) return;
    const reason = window.prompt('Cancellation reason (a refund will be attempted for confirmed bookings).');
    if (reason === null) return;
    try {
      await EventoraAPI.apiFetch(`/api/bookings/${button.dataset.organizerCancel}/cancel/`, {
        method: 'POST',
        body: JSON.stringify({ reason: reason || 'Cancelled by organizer.' })
      });
      EventoraAPI.toast('Booking cancelled.');
      loadOrganizerDashboard();
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

const exportBookingsButton = document.getElementById('export-bookings');
if (exportBookingsButton) {
  exportBookingsButton.addEventListener('click', async () => {
    try {
      const response = await fetch('/api/dashboard/organizer/bookings/export/', {
        credentials: 'same-origin',
        headers: { 'X-CSRFToken': EventoraAPI.getCookie('csrftoken') }
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => null);
        throw new Error((payload && payload.detail) || 'Export failed');
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'eventora-bookings.csv';
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      EventoraAPI.toast('Booking export downloaded.');
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

const reviewModerationBody = document.getElementById('review-moderation-body');
if (reviewModerationBody) {
  reviewModerationBody.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-review-approve]');
    if (!button) return;
    try {
      await EventoraAPI.apiFetch('/api/dashboard/organizer/reviews/', {
        method: 'POST',
        body: JSON.stringify({ review_id: Number(button.dataset.reviewApprove), approved: true })
      });
      EventoraAPI.toast('Review published.');
      loadOrganizerDashboard();
    } catch (error) {
      EventoraAPI.toast(error.message, 'error');
    }
  });
}

async function loadEventOptions() {
  const [categories, venues] = await Promise.all([
    EventoraAPI.apiFetch('/api/categories/interests/'),
    EventoraAPI.apiFetch('/api/venues/')
  ]);
  const category = document.getElementById('category');
  const venue = document.getElementById('venue');
  if (category) category.innerHTML = categories.map((item) => `<option value="${item.id}">${item.name}</option>`).join('');
  if (venue) venue.innerHTML = venues.map((item) => `<option value="${item.id}">${item.name} — ${item.city}</option>`).join('');
}

const seatedToggle = document.getElementById('is_seated');
if (seatedToggle) {
  seatedToggle.addEventListener('change', () => {
    const panel = document.getElementById('seat-generation');
    if (panel) panel.style.display = seatedToggle.checked ? 'grid' : 'none';
  });
}

const createEventTrigger = document.getElementById('create-event-trigger');
if (createEventTrigger) {
  createEventTrigger.addEventListener('click', () => {
    const panel = document.getElementById('create-event-panel');
    if (panel) panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
}

const eventForm = document.getElementById('event-create-form');
if (eventForm) {
  loadEventOptions().catch(() => {});
  eventForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const errorNode = document.getElementById('event-form-error');
    errorNode.textContent = '';
    const values = new FormData(eventForm);
    const payload = {
      title: values.get('title'),
      description: values.get('description'),
      category: Number(values.get('category')),
      venue: Number(values.get('venue')),
      start_datetime: values.get('start_datetime'),
      end_datetime: values.get('end_datetime'),
      tags: values.get('tags') || '',
      is_seating_enabled: values.get('is_seated') === 'on',
      ticket_types: [{
        name: values.get('ticket_name'),
        price: values.get('price'),
        quantity: Number(values.get('quantity')),
        max_per_order: 6,
        is_seated: values.get('is_seated') === 'on',
        description: 'Admission',
        is_active: true
      }]
    };
    try {
      const created = await EventoraAPI.apiFetch('/api/events/', { method: 'POST', body: JSON.stringify(payload) });
      const banner = eventForm.banner.files[0];
      if (banner) {
        const upload = new FormData();
        upload.append('banner', banner);
        await EventoraAPI.apiFetch(`/api/events/${created.id}/`, { method: 'PATCH', body: upload });
      }
      if (payload.is_seating_enabled) {
        const detail = await EventoraAPI.apiFetch(`/api/events/${created.id}/`);
        const ticketType = (detail.ticket_types || [])[0];
        const rows = String(values.get('seat_rows') || 'A').split(',').map((row) => ({ row: row.trim(), seats: Number(values.get('seats_per_row') || 20) })).filter((row) => row.row);
        await EventoraAPI.apiFetch(`/api/events/${created.id}/seats/`, {
          method: 'POST',
          body: JSON.stringify({ layout: [{ ticket_type_id: ticketType.id, section: 'Main', rows }] })
        });
      }
      if (values.get('publish_now') === 'on') {
        await EventoraAPI.apiFetch(`/api/events/${created.id}/publish/`, { method: 'POST' });
      }
      EventoraAPI.toast('Event created successfully.');
      eventForm.reset();
      loadOrganizerDashboard();
    } catch (error) {
      errorNode.textContent = Object.values(error.data || {}).flat().join(' ') || error.message;
    }
  });
}

let editorDetail = null;
let pendingTicketTypes = [];

function toDateTimeInput(value) {
  return value ? String(value).slice(0, 16) : '';
}

function renderEditorTickets() {
  const host = document.getElementById('editor-ticket-types');
  if (!host) return;
  const tickets = (editorDetail && editorDetail.ticket_types ? editorDetail.ticket_types : []).concat(pendingTicketTypes);
  host.innerHTML = tickets.length ? tickets.map((ticket, index) => `
    <div class="event-editor" data-ticket-index="${index}">
      <div class="form-grid">
        <div class="field"><label for="ticket-${index}-name">Name</label><input id="ticket-${index}-name" data-ticket-field="name" value="${ticket.name || ''}"></div>
        <div class="field"><label for="ticket-${index}-price">Price (USD)</label><input id="ticket-${index}-price" data-ticket-field="price" type="number" step="0.01" min="0" value="${ticket.price || 0}"></div>
        <div class="field"><label for="ticket-${index}-quantity">Capacity</label><input id="ticket-${index}-quantity" data-ticket-field="quantity" type="number" min="1" value="${ticket.quantity || 1}"></div>
      </div>
      <small>${ticket.id ? 'Ticket #' + ticket.id + ' · ' + (ticket.sold || 0) + ' sold' : 'New ticket type'}</small>
    </div>
  `).join('') : '<p class="text-muted">No ticket types yet.</p>';
}

async function loadEditorEvents() {
  const select = document.getElementById('editor-event-select');
  if (!select) return;
  const events = await EventoraAPI.apiFetch('/api/events/?mine=true');
  const current = select.value;
  select.innerHTML = '<option value="">Select an event</option>' + (events.results || events).map((item) => `<option value="${item.id}">${item.title}</option>`).join('');
  if (current) select.value = current;
}

async function selectEditorEvent(eventId) {
  const form = document.getElementById('event-edit-form');
  if (!form) return;
  if (!eventId) {
    editorDetail = null;
    pendingTicketTypes = [];
    form.style.display = 'none';
    return;
  }
  editorDetail = await EventoraAPI.apiFetch(`/api/events/${eventId}/`);
  pendingTicketTypes = [];
  document.getElementById('edit-title').value = editorDetail.title || '';
  document.getElementById('edit-description').value = editorDetail.description || '';
  document.getElementById('edit-start').value = toDateTimeInput(editorDetail.start_datetime);
  document.getElementById('edit-end').value = toDateTimeInput(editorDetail.end_datetime);
  document.getElementById('edit-tags').value = editorDetail.tags || '';
  renderEditorTickets();
  form.style.display = 'grid';
}

const editorSelect = document.getElementById('editor-event-select');
if (editorSelect) {
  loadEditorEvents().catch(() => {});
  editorSelect.addEventListener('change', () => {
    selectEditorEvent(editorSelect.value).catch((error) => EventoraAPI.toast(error.message, 'error'));
  });
}

const addTicketType = document.getElementById('add-ticket-type');
if (addTicketType) {
  addTicketType.addEventListener('click', () => {
    pendingTicketTypes.push({
      name: document.getElementById('new-ticket-name').value || 'General Admission',
      price: Number(document.getElementById('new-ticket-price').value || 0),
      quantity: Number(document.getElementById('new-ticket-quantity').value || 1),
      description: 'Admission',
      max_per_order: 6,
      is_seated: false,
      is_active: true
    });
    renderEditorTickets();
  });
}

const eventEditForm = document.getElementById('event-edit-form');
if (eventEditForm) {
  eventEditForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!editorDetail) return;
    const errorNode = document.getElementById('event-edit-error');
    errorNode.textContent = '';
    const ticketTypes = Array.from(document.querySelectorAll('#editor-ticket-types [data-ticket-index]')).map((row, index) => {
      const source = (editorDetail.ticket_types || []).concat(pendingTicketTypes)[index] || {};
      const value = (field) => row.querySelector(`[data-ticket-field="${field}"]`).value;
      return {
        ...source,
        name: value('name'),
        price: Number(value('price') || 0),
        quantity: Number(value('quantity') || 1)
      };
    });
    const payload = {
      title: document.getElementById('edit-title').value,
      description: document.getElementById('edit-description').value,
      start_datetime: document.getElementById('edit-start').value,
      end_datetime: document.getElementById('edit-end').value,
      tags: document.getElementById('edit-tags').value,
      ticket_types: ticketTypes
    };
    try {
      await EventoraAPI.apiFetch(`/api/events/${editorDetail.id}/`, { method: 'PATCH', body: JSON.stringify(payload) });
      EventoraAPI.toast('Event updated.');
      await selectEditorEvent(editorDetail.id);
      loadOrganizerDashboard();
    } catch (error) {
      errorNode.textContent = Object.values(error.data || {}).flat().join(' ') || error.message;
    }
  });
}

const venueForm = document.getElementById('venue-create-form');
if (venueForm) {
  venueForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const errorNode = document.getElementById('venue-form-error');
    errorNode.textContent = '';
    const values = new FormData(venueForm);
    try {
      await EventoraAPI.apiFetch('/api/venues/', {
        method: 'POST',
        body: JSON.stringify({
          name: values.get('venue_name'),
          address: values.get('venue_address') || '',
          city: values.get('venue_city'),
          country: values.get('venue_country') || '',
          capacity: Number(values.get('venue_capacity') || 1)
        })
      });
      venueForm.reset();
      await loadEventOptions();
      EventoraAPI.toast('Venue added.');
    } catch (error) {
      errorNode.textContent = Object.values(error.data || {}).flat().join(' ') || error.message;
    }
  });
}

loadAttendeeDashboard();
loadOrganizerDashboard();
