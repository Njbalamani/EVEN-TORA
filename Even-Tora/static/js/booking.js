const cancelButton = document.getElementById('cancel-booking');
const detailRoot = document.getElementById('booking-detail');

if (cancelButton && detailRoot) {
  cancelButton.addEventListener('click', async () => {
    const reason = window.prompt('Optional cancellation reason:') || '';
    cancelButton.disabled = true;
    try {
      await EventoraAPI.apiFetch(`/api/bookings/${detailRoot.dataset.bookingId}/cancel/`, {
        method: 'POST',
        body: JSON.stringify({ reason })
      });
      EventoraAPI.toast('Cancellation request processed.');
      window.location.reload();
    } catch (error) {
      const message = document.getElementById('cancel-message');
      if (message) message.textContent = Object.values(error.data || {}).flat().join(' ') || error.message;
      cancelButton.disabled = false;
    }
  });
}
