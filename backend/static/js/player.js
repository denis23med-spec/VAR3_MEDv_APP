'use strict';

// ─── State ────────────────────────────────────────────────────────────────────
let novel = null;
let sceneMap = {};
let charMap = {};
let currentScene = null;
let entryIndex = 0;
let score = { correct: 0, total: 0 };
let waitingFeedback = null;

// ─── Boot ─────────────────────────────────────────────────────────────────────
window.addEventListener('DOMContentLoaded', async () => {
  const novelId = window.NOVEL_ID;
  try {
    const res = await fetch(`/api/novels/${novelId}`);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    novel = await res.json();
  } catch (e) {
    document.getElementById('loading-screen').innerHTML =
      '<div style="color:#ef4444;padding:40px;text-align:center">Ошибка загрузки новеллы: ' + e.message + '</div>';
    return;
  }

  // Index
  sceneMap = Object.fromEntries(novel.scenes.map(s => [s.id, s]));
  charMap = Object.fromEntries(novel.characters.map(c => [c.id, c]));

  // Populate title screen
  document.getElementById('novel-title').textContent = novel.title;
  document.getElementById('novel-desc').textContent = novel.description || '';
  const meta = document.getElementById('title-meta');
  meta.innerHTML = `
    <span class="title-meta-item">📖 ${novel.scenes.length} сцен</span>
    <span class="title-meta-item">❓ ${novel.total_questions} вопросов</span>
    <span class="title-meta-item">🎓 ${novel.subject}</span>
  `;

  // Populate knowledge panel
  populateKnowledge();

  // Load saved progress
  loadProgress();

  document.getElementById('loading-screen').hidden = true;
  document.getElementById('title-screen').hidden = false;

  // Restore saved state or show title
  const saved = getSavedScene();
  if (saved && sceneMap[saved]) {
    document.getElementById('title-screen').hidden = true;
    switchToGame();
    goToScene(saved);
  }
});

function startNovel() {
  document.getElementById('title-screen').hidden = true;
  switchToGame();
  score = { correct: 0, total: 0 };
  updateScoreDisplay();
  goToScene(novel.start_scene_id);
}

function switchToGame() {
  document.getElementById('game-screen').hidden = false;
}

// ─── Scene navigation ─────────────────────────────────────────────────────────
function goToScene(sceneId) {
  const scene = sceneMap[sceneId];
  if (!scene) {
    endNovel();
    return;
  }
  currentScene = scene;
  entryIndex = 0;
  saveProgress(sceneId);

  // Update background
  const bgImg = document.getElementById('bg-img');
  if (scene.background_url) {
    bgImg.src = scene.background_url;
    bgImg.style.opacity = '1';
  } else {
    bgImg.style.opacity = '0';
  }

  showNextEntry();
}

function showNextEntry() {
  if (!currentScene) return;
  hideChoice();
  hideFeedback();

  const entry = currentScene.entries[entryIndex];

  if (!entry) {
    // Scene done: auto-advance or end
    const nextId = currentScene.next_scene_id;
    if (nextId) {
      goToScene(nextId);
    } else {
      endNovel();
    }
    return;
  }

  if (entry.type === 'narration') {
    showNarration(entry.text);
    entryIndex++;
  } else if (entry.type === 'dialogue') {
    showDialogue(entry);
    entryIndex++;
  } else if (entry.type === 'choice') {
    showChoice(entry);
    // Don't increment — handled after choice
  }
}

// ─── Display helpers ──────────────────────────────────────────────────────────
function showNarration(text) {
  document.getElementById('speaker-name').textContent = '';
  typeText('dialogue-text', text);
  document.getElementById('dialogue-box').style.display = 'flex';
  document.getElementById('choice-panel').hidden = true;
  updateCharSprites(null);
}

function showDialogue(entry) {
  const char = charMap[entry.character_id];
  const name = char ? char.name : '';
  document.getElementById('speaker-name').textContent = name;
  typeText('dialogue-text', entry.text);
  document.getElementById('dialogue-box').style.display = 'flex';
  document.getElementById('choice-panel').hidden = true;

  if (char) {
    const spriteUrl = char.sprites[entry.emotion] || char.sprites['neutral'] || '';
    updateCharSprites(char.id, spriteUrl, entry.emotion);
  }
}

function showChoice(entry) {
  document.getElementById('dialogue-box').style.display = 'none';
  const panel = document.getElementById('choice-panel');
  panel.hidden = false;
  document.getElementById('choice-question').textContent = entry.question;

  const optionsEl = document.getElementById('choice-options');
  optionsEl.innerHTML = '';
  entry.options.forEach((opt, i) => {
    const btn = document.createElement('button');
    btn.className = 'choice-btn';
    btn.textContent = `${String.fromCharCode(65 + i)}. ${opt.text}`;
    btn.onclick = () => handleChoice(opt, entry);
    optionsEl.appendChild(btn);
  });
}

function handleChoice(option, entry) {
  score.total++;
  if (option.correct) score.correct++;
  updateScoreDisplay();

  // Disable all buttons
  document.querySelectorAll('.choice-btn').forEach(b => b.disabled = true);

  showFeedback(option.correct, option.feedback, () => {
    entryIndex++;
    hideChoice();
    goToScene(option.next_scene_id);
  });
}

function showFeedback(correct, text, onDismiss) {
  waitingFeedback = onDismiss;
  const overlay = document.getElementById('feedback-overlay');
  document.getElementById('feedback-icon').textContent = correct ? '✅' : '❌';
  document.getElementById('feedback-text').textContent = text;
  overlay.hidden = false;
  overlay.style.borderTop = `3px solid ${correct ? '#22c55e' : '#ef4444'}`;
}

function dismissFeedback() {
  document.getElementById('feedback-overlay').hidden = true;
  if (waitingFeedback) {
    const cb = waitingFeedback;
    waitingFeedback = null;
    cb();
  }
}

function hideChoice() {
  document.getElementById('choice-panel').hidden = true;
}
function hideFeedback() {
  document.getElementById('feedback-overlay').hidden = true;
}

// ─── Click to advance ─────────────────────────────────────────────────────────
document.getElementById('dialogue-box')?.addEventListener('click', () => {
  if (!document.getElementById('feedback-overlay').hidden) return;
  if (!document.getElementById('choice-panel').hidden) return;
  showNextEntry();
});

document.addEventListener('keydown', e => {
  if (e.code === 'Space' || e.code === 'Enter') {
    if (document.getElementById('feedback-overlay').hidden === false) return;
    if (document.getElementById('choice-panel').hidden === false) return;
    if (document.getElementById('dialogue-box').style.display !== 'none') {
      showNextEntry();
    }
  }
});

// ─── Character sprites ────────────────────────────────────────────────────────
function updateCharSprites(activeCharId, spriteUrl, emotion) {
  const left = document.getElementById('char-left');
  const right = document.getElementById('char-right');

  if (!activeCharId) {
    left.hidden = true;
    right.hidden = true;
    return;
  }

  // Determine side: first char left, second right
  const charIds = novel.characters.map(c => c.id);
  const idx = charIds.indexOf(activeCharId);
  const target = idx % 2 === 0 ? left : right;
  const other = idx % 2 === 0 ? right : left;

  if (spriteUrl) {
    target.src = spriteUrl;
    target.hidden = false;
    target.classList.remove('dim');
    other.classList.add('dim');
  }
}

// ─── Text typewriter ──────────────────────────────────────────────────────────
let typeTimer = null;
function typeText(elId, text) {
  const el = document.getElementById(elId);
  if (typeTimer) clearInterval(typeTimer);
  el.textContent = '';
  let i = 0;
  typeTimer = setInterval(() => {
    el.textContent += text[i] || '';
    i++;
    if (i >= text.length) clearInterval(typeTimer);
  }, 18);
}

// ─── End screen ───────────────────────────────────────────────────────────────
function endNovel() {
  clearSavedProgress();
  document.getElementById('game-screen').hidden = true;
  const end = document.getElementById('end-screen');
  end.hidden = false;

  const pct = score.total > 0 ? Math.round((score.correct / score.total) * 100) : 0;
  const passed = pct >= (novel.passing_score || 70);

  document.getElementById('end-icon').textContent = passed ? '🎓' : '📚';
  document.getElementById('end-title').textContent = passed
    ? 'Отличная работа!'
    : 'Попробуйте ещё раз';
  document.getElementById('end-desc').textContent = passed
    ? 'Вы успешно освоили материал этой лекции!'
    : `Вам нужно набрать минимум ${novel.passing_score || 70}% для зачёта. Не сдавайтесь!`;
  document.getElementById('end-score').textContent = `${score.correct} / ${score.total} (${pct}%)`;

  // Show key concepts
  const kb = novel.knowledge_base;
  if (kb && kb.key_concepts) {
    const core = kb.key_concepts.filter(c => c.importance === 'core').slice(0, 6);
    document.getElementById('end-knowledge').innerHTML =
      '<strong style="color:#a78bfa;font-size:0.9rem">Ключевые понятия:</strong><br>' +
      core.map(c => `<strong>${c.term}</strong> — ${c.definition}`).join('<br>');
  }
}

function restartNovel() {
  score = { correct: 0, total: 0 };
  updateScoreDisplay();
  document.getElementById('end-screen').hidden = true;
  switchToGame();
  goToScene(novel.start_scene_id);
}

// ─── Score display ────────────────────────────────────────────────────────────
function updateScoreDisplay() {
  document.getElementById('score-display').textContent =
    `${score.correct} / ${score.total}`;
}

// ─── Knowledge panel ─────────────────────────────────────────────────────────
let knowledgeVisible = false;
function toggleKnowledge() {
  knowledgeVisible = !knowledgeVisible;
  document.getElementById('knowledge-panel').hidden = !knowledgeVisible;
}

function populateKnowledge() {
  const body = document.getElementById('knowledge-body');
  const kb = novel.knowledge_base;
  if (!kb) return;

  const items = kb.key_concepts || [];
  body.innerHTML = items.map(c => `
    <div class="knowledge-item">
      <span class="knowledge-badge badge-${c.importance}">${
        c.importance === 'core' ? 'Ключевое' :
        c.importance === 'supporting' ? 'Вспомогательное' : 'Деталь'
      }</span>
      <div class="knowledge-term">${c.term}</div>
      <div class="knowledge-def">${c.definition}</div>
    </div>
  `).join('');
}

// ─── Progress save/restore ────────────────────────────────────────────────────
const SAVE_KEY = `edunovel_${window.NOVEL_ID}`;

function saveProgress(sceneId) {
  if (!sceneId) return;
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify({ sceneId, score }));
  } catch {}
}

function loadProgress() {
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    if (raw) {
      const saved = JSON.parse(raw);
      if (saved.score) score = saved.score;
      updateScoreDisplay();
    }
  } catch {}
}

function getSavedScene() {
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    if (raw) return JSON.parse(raw).sceneId;
  } catch {}
  return null;
}

function clearSavedProgress() {
  try { localStorage.removeItem(SAVE_KEY); } catch {}
}
