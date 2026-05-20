'use strict';

const form = document.getElementById('gen-form');
const genBtn = document.getElementById('generate-btn');
const uploadSection = document.getElementById('upload-section');
const progressSection = document.getElementById('progress-section');
const progressBar = document.getElementById('progress-bar');
const progressMsg = document.getElementById('progress-msg');

// --- File drop zones ---
setupDrop('lecture-drop', 'lecture-input', 'lecture-name');
setupCharImage('char1-input', 'char1-preview');
setupCharImage('char2-input', 'char2-preview');

function setupDrop(dropId, inputId, nameId) {
  const zone = document.getElementById(dropId);
  const input = document.getElementById(inputId);
  const nameEl = document.getElementById(nameId);

  if (!zone || !input) return;

  input.addEventListener('change', () => {
    const f = input.files[0];
    if (f && nameEl) {
      nameEl.textContent = `📄  ${f.name}  (${(f.size / 1024 / 1024).toFixed(2)} МБ)`;
      nameEl.hidden = false;
      zone.querySelector('.drop-content').hidden = true;
    }
  });

  zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    const f = e.dataTransfer.files[0];
    if (!f) return;
    const dt = new DataTransfer();
    dt.items.add(f);
    input.files = dt.files;
    input.dispatchEvent(new Event('change'));
  });
}

function setupCharImage(inputId, previewId) {
  const input = document.getElementById(inputId);
  const preview = document.getElementById(previewId);
  if (!input || !preview) return;

  input.addEventListener('change', () => {
    const f = input.files[0];
    if (!f) return;
    const url = URL.createObjectURL(f);
    preview.src = url;
    preview.hidden = false;
    preview.previousElementSibling.hidden = true;
  });
}

// --- Form submit ---
form.addEventListener('submit', async e => {
  e.preventDefault();
  genBtn.disabled = true;
  genBtn.textContent = 'Отправка...';

  const fd = new FormData(form);

  let res;
  try {
    res = await fetch('/api/generate', { method: 'POST', body: fd });
  } catch (err) {
    alert('Ошибка соединения: ' + err.message);
    genBtn.disabled = false;
    genBtn.innerHTML = '<span class="btn-icon">✨</span> Создать новеллу';
    return;
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    alert('Ошибка: ' + (err.detail || JSON.stringify(err)));
    genBtn.disabled = false;
    genBtn.innerHTML = '<span class="btn-icon">✨</span> Создать новеллу';
    return;
  }

  const { job_id } = await res.json();
  uploadSection.hidden = true;
  progressSection.hidden = false;

  pollJob(job_id);
});

const STEP_MAP = {
  parsing: 'step-parsing',
  extracting: 'step-extracting',
  generating_story: 'step-story',
  generating_images: 'step-images',
  assembling: 'step-images',
  done: 'step-done',
};

function pollJob(jobId) {
  let interval = setInterval(async () => {
    let job;
    try {
      const r = await fetch(`/api/jobs/${jobId}`);
      job = await r.json();
    } catch {
      return;
    }

    progressBar.style.width = job.progress + '%';
    progressMsg.textContent = job.message || '';

    // Highlight steps
    const activeStep = STEP_MAP[job.status];
    document.querySelectorAll('.step').forEach(el => {
      el.classList.remove('active', 'done');
    });
    if (activeStep) {
      const el = document.getElementById(activeStep);
      if (el) {
        el.classList.add('active');
        // Mark previous steps as done
        let prev = el.previousElementSibling;
        while (prev) { prev.classList.add('done'); prev = prev.previousElementSibling; }
      }
    }

    if (job.status === 'done') {
      clearInterval(interval);
      document.querySelectorAll('.step').forEach(el => el.classList.add('done'));
      setTimeout(() => {
        window.location.href = `/play/${job.novel_id}`;
      }, 800);
    } else if (job.status === 'error') {
      clearInterval(interval);
      progressMsg.textContent = '❌ Ошибка: ' + (job.error || 'неизвестная ошибка');
      progressMsg.style.color = '#ef4444';
      genBtn.disabled = false;
      genBtn.innerHTML = '<span class="btn-icon">✨</span> Попробовать снова';
      uploadSection.hidden = false;
      progressSection.hidden = true;
    }
  }, 1500);
}
