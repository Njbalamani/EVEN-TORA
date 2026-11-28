const video = document.getElementById('scan-video');
const canvas = document.getElementById('scan-canvas');
const context = canvas.getContext('2d', { willReadFrequently: true });
const resultBox = document.getElementById('scan-result');
const startButton = document.getElementById('start-scan');
const stopButton = document.getElementById('stop-scan');
let stream = null;
let scanHandle = null;
let lastScan = 0;

function showResult(message, ok) {
  if (!resultBox) return;
  resultBox.textContent = message;
  resultBox.style.color = ok ? 'var(--success)' : 'var(--danger)';
  resultBox.style.borderColor = ok ? 'rgba(79,209,165,.4)' : 'rgba(224,108,117,.4)';
}

async function verifyPayload(payload) {
  try {
    const result = await EventoraAPI.apiFetch('/api/tickets/verify/', {
      method: 'POST',
      body: JSON.stringify({ payload })
    });
    showResult(`${result.message} · ${result.event || ''} · ${result.seat || ''}`, result.result === 'success');
    if (window.gsap) gsap.fromTo(resultBox, { scale: .96 }, { scale: 1, duration: .35 });
  } catch (error) {
    showResult(error.message, false);
  }
}

function scanFrame() {
  if (video.readyState === video.HAVE_ENOUGH_DATA) {
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    const image = context.getImageData(0, 0, canvas.width, canvas.height);
    const code = window.jsQR ? window.jsQR(image.data, image.width, image.height) : null;
    if (code && Date.now() - lastScan > 4000) {
      lastScan = Date.now();
      showResult('QR detected. Verifying signature...', true);
      verifyPayload(code.data);
    }
  }
  scanHandle = requestAnimationFrame(scanFrame);
}

if (startButton) {
  startButton.addEventListener('click', async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
      video.srcObject = stream;
      await video.play();
      startButton.disabled = true;
      stopButton.disabled = false;
      scanFrame();
    } catch (error) {
      showResult('Camera access failed. Use manual verification instead.', false);
    }
  });
}

if (stopButton) {
  stopButton.addEventListener('click', () => {
    if (stream) stream.getTracks().forEach((track) => track.stop());
    if (scanHandle) cancelAnimationFrame(scanHandle);
    video.srcObject = null;
    startButton.disabled = false;
    stopButton.disabled = true;
    showResult('Camera stopped.', true);
  });
}

const manualButton = document.getElementById('manual-verify');
if (manualButton) {
  manualButton.addEventListener('click', () => {
    const payload = document.getElementById('payload-input').value.trim();
    if (!payload) {
      showResult('Enter a QR payload first.', false);
      return;
    }
    verifyPayload(payload);
  });
}
