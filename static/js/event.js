const root = document.getElementById('booking-root');
const eventId = root ? Number(root.dataset.eventId || 0) : 0;
const feePercent = Number(root ? root.dataset.fee || 2.5 : 2.5);
const quantities = {};
const ticketData = {};
const selectedSeats = {};

async function loadEvent() {
  if (!eventId) return;
  try {
    const data = await EventoraAPI.apiFetch(`/api/events/${eventId}/`);
    (data.ticket_types || []).forEach((ticket) => {
      ticketData[ticket.id] = ticket;
      quantities[ticket.id] = 0;
      selectedSeats[ticket.id] = new Set();
    });
    renderSeats(data.seat_map || []);
    updateTotals();
  } catch (error) {
    const message = document.getElementById('booking-message');
    if (message) message.textContent = error.message;
  }
}

function renderSeats(seatMap) {
  const seatRoot = document.getElementById('seat-root');
  if (!seatRoot || !seatMap.length) return;
  seatRoot.innerHTML = '';
  seatMap.forEach((block) => {
    const section = document.createElement('div');
    section.className = 'seat-section';
    const rowsByLabel = {};
    block.seats.forEach((seat) => {
      rowsByLabel[seat.row] = rowsByLabel[seat.row] || [];
      rowsByLabel[seat.row].push(seat);
    });
    const title = document.createElement('div');
    title.className = 'seat-section-title';
    title.textContent = `${block.section} · ${ticketData[block.ticket_type_id] ? ticketData[block.ticket_type_id].name : 'Reserved'}`;
    section.appendChild(title);
    Object.keys(rowsByLabel).sort().forEach((rowLabel) => {
      const row = document.createElement('div');
      row.className = 'seat-row';
      const label = document.createElement('span');
      label.className = 'seat-row-label';
      label.textContent = rowLabel;
      row.appendChild(label);
      rowsByLabel[rowLabel].sort((a, b) => Number(a.number) - Number(b.number)).forEach((seat) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'seat';
        button.textContent = seat.number;
        button.dataset.seatId = seat.id;
        button.dataset.ticketTypeId = block.ticket_type_id;
        button.setAttribute('aria-label', `${seat.section}, row ${seat.row}, seat ${seat.number}, ${seat.status}`);
        if (seat.status !== 'available') {
          button.disabled = true;
          button.classList.add('taken');
          button.title = seat.status;
        }
        button.addEventListener('click', () => toggleSeat(button, seat));
        row.appendChild(button);
      });
      section.appendChild(row);
    });
    seatRoot.appendChild(section);
  });
}

function toggleSeat(button, seat) {
  const ticketTypeId = Number(seat.ticket_type_id);
  const set = selectedSeats[ticketTypeId] || new Set();
  if (set.has(seat.id)) {
    set.delete(seat.id);
    button.classList.remove('selected');
    quantities[ticketTypeId] = Math.max(0, quantities[ticketTypeId] - 1);
  } else {
    const ticket = ticketData[ticketTypeId];
    if (quantities[ticketTypeId] >= ticket.max_per_order) {
      EventoraAPI.toast(`Maximum ${ticket.max_per_order} tickets for this category.`, 'error');
      return;
    }
    set.add(seat.id);
    button.classList.add('selected');
    quantities[ticketTypeId] += 1;
  }
  selectedSeats[ticketTypeId] = set;
  syncQuantity(ticketTypeId);
  updateTotals();
}

function syncQuantity(ticketTypeId) {
  const card = document.querySelector(`.ticket-card[data-ticket-id="${ticketTypeId}"] .qty-value`);
  if (card) card.textContent = quantities[ticketTypeId];
}

function changeQuantity(ticketTypeId, delta) {
  const ticket = ticketData[ticketTypeId];
  if (!ticket) return;
  const next = Math.min(Math.max(quantities[ticketTypeId] + delta, 0), ticket.max_per_order);
  if (ticket.is_seated) {
    const set = selectedSeats[ticketTypeId] || new Set();
    while (set.size > next) {
      const removed = set.values().next().value;
      set.delete(removed);
      const button = document.querySelector(`.seat[data-seat-id="${removed}"]`);
      if (button) button.classList.remove('selected');
    }
    if (next > set.size) {
      EventoraAPI.toast('Choose the additional seats on the seat map.', 'error');
      return;
    }
    selectedSeats[ticketTypeId] = set;
  }
  quantities[ticketTypeId] = next;
  syncQuantity(ticketTypeId);
  updateTotals();
}

function updateTotals() {
  let subtotal = 0;
  let count = 0;
  Object.keys(quantities).forEach((key) => {
    const quantity = quantities[key];
    count += quantity;
    subtotal += quantity * Number(ticketData[key].price);
  });
  const fee = subtotal * feePercent / 100;
  const feeElement = document.getElementById('fee-value');
  const totalElement = document.getElementById('total-value');
  const reserve = document.getElementById('reserve-button');
  if (feeElement) feeElement.textContent = fee.toFixed(2);
  if (totalElement) totalElement.textContent = (subtotal + fee).toFixed(2);
  if (reserve) reserve.disabled = count === 0;
}

if (root) {
  root.addEventListener('click', (event) => {
    const button = event.target.closest('[data-action]');
    if (!button) return;
    const card = button.closest('.ticket-card');
    changeQuantity(Number(card.dataset.ticketId), button.dataset.action === 'plus' ? 1 : -1);
  });
}

const reserveButton = document.getElementById('reserve-button');
if (reserveButton) {
  reserveButton.addEventListener('click', async () => {
    const items = Object.keys(quantities)
      .filter((key) => quantities[key] > 0)
      .map((key) => ({ ticket_type_id: Number(key), quantity: quantities[key] }));
    const seatIds = [];
    Object.values(selectedSeats).forEach((set) => set.forEach((id) => seatIds.push(Number(id))));
    reserveButton.disabled = true;
    reserveButton.textContent = 'Securing your seats...';
    try {
      const booking = await EventoraAPI.apiFetch('/api/bookings/', {
        method: 'POST',
        body: JSON.stringify({ items, seat_ids: seatIds })
      });
      window.location.href = `/checkout/${booking.reference}/`;
    } catch (error) {
      const message = document.getElementById('booking-message');
      if (message) message.textContent = Object.values(error.data || error.message).flat().join(' ');
      EventoraAPI.toast('Unable to reserve tickets.', 'error');
      reserveButton.disabled = false;
      reserveButton.textContent = 'Reserve tickets';
    }
  });
}

function initEventVisual() {
  const canvas = document.getElementById('event-three');
  if (!canvas || !window.THREE) return;
  const color = canvas.dataset.color || '#d4af37';
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(55, canvas.clientWidth / Math.max(canvas.clientHeight, 1), 0.1, 100);
  camera.position.z = 4;
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setSize(canvas.clientWidth || window.innerWidth, canvas.clientHeight || 480, false);
  const mesh = new THREE.Mesh(
    new THREE.TorusKnotGeometry(1, 0.18, 160, 16),
    new THREE.MeshBasicMaterial({ color, wireframe: true, transparent: true, opacity: 0.28 })
  );
  scene.add(mesh);
  const animate = () => {
    requestAnimationFrame(animate);
    mesh.rotation.x += 0.002;
    mesh.rotation.y += 0.003;
    renderer.render(scene, camera);
  };
  animate();
}

function renderReviews(items) {
  const list = document.getElementById('review-list');
  if (!list) return;
  list.innerHTML = '';
  if (!items.length) {
    list.innerHTML = '<p class="text-muted">No reviews yet. Be the first to share your experience.</p>';
    return;
  }
  items.forEach((review) => {
    const item = document.createElement('div');
    item.className = 'review-item';
    const header = document.createElement('header');
    const author = document.createElement('strong');
    author.textContent = review.user_name || 'Attendee';
    const stars = document.createElement('span');
    stars.className = 'stars';
    stars.textContent = '★'.repeat(review.rating) + '☆'.repeat(5 - review.rating);
    header.appendChild(author);
    header.appendChild(stars);
    const comment = document.createElement('p');
    comment.textContent = review.comment;
    const date = document.createElement('small');
    date.textContent = EventoraAPI.formatDate(review.created_at);
    item.appendChild(header);
    item.appendChild(comment);
    item.appendChild(date);
    list.appendChild(item);
  });
}

async function loadReviews() {
  if (!eventId) return;
  try {
    const data = await EventoraAPI.apiFetch(`/api/events/${eventId}/reviews/`);
    renderReviews(data.results || data || []);
  } catch (error) {
    const list = document.getElementById('review-list');
    if (list) list.textContent = error.message;
  }
}

const reviewForm = document.getElementById('review-form');
if (reviewForm) {
  reviewForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const error = document.getElementById('review-error');
    error.textContent = '';
    try {
      await EventoraAPI.apiFetch(`/api/events/${eventId}/reviews/`, {
        method: 'POST',
        body: JSON.stringify({
          rating: Number(document.getElementById('review-rating').value),
          comment: document.getElementById('review-comment').value
        })
      });
      reviewForm.reset();
      EventoraAPI.toast('Thanks for sharing your review.');
      loadReviews();
    } catch (err) {
      error.textContent = Object.values(err.data || {}).flat().join(' ') || err.message;
    }
  });
}

initEventVisual();
loadEvent();
loadReviews();
