const payButton = document.getElementById('pay-button');
const statusBox = document.getElementById('checkout-status');
const params = new URLSearchParams(window.location.search);

if (params.get('canceled') === '1' && statusBox) {
  statusBox.innerHTML = '<p class="error-text" style="font-size:13px">Payment was canceled. Your seats remain held until the reservation expires.</p>';
}

if (payButton) {
  payButton.addEventListener('click', () => {
    const url = payButton.dataset.checkoutUrl;
    if (!url) {
      const error = document.getElementById('checkout-error');
      if (error) error.textContent = 'Payment session is unavailable. Please create a new booking.';
      return;
    }
    payButton.disabled = true;
    payButton.textContent = 'Opening secure checkout...';
    if (window.gsap) gsap.to('#checkout-panel', { scale: .98, duration: .25, yoyo: true, repeat: 1 });
    window.location.href = url;
  });
}
