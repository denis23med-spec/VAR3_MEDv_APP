#!/bin/bash
# Запуск EduNovel сервера
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "⚠️  Создан файл .env — укажите ANTHROPIC_API_KEY"
fi

echo "🚀 Запуск EduNovel на http://localhost:8000"
python run.py
