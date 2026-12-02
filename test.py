import os
import requests
import pytest

# URL берем из переменной окружения (удобно для Jenkins), по умолчанию localhost:8081
BASE_URL = os.getenv("TEST_URL", "http://localhost:8081")


def test_server_is_up():
    """Проверяем, что веб-сервер в контейнере отвечает кодом 200 OK."""
    response = requests.get(BASE_URL, timeout=5)
    assert response.status_code == 200, f"Ожидался статус 200, получен {response.status_code}"


def test_html_content():
    """Проверяем, что отдается валидный HTML и на странице есть игровое поле."""
    response = requests.get(BASE_URL, timeout=5)
    html = response.text.lower()

    assert "<html" in html, "В ответе отсутствует тег <html>"
    assert "<canvas" in html, "На странице не найдено игровое поле <canvas>"
    assert "snake" in html or "змейка" in html, "На странице не найдено упоминание игры"


def test_no_server_errors():
    """Проверяем, что в заголовках ответа указан правильный тип контента."""
    response = requests.get(BASE_URL, timeout=5)
    content_type = response.headers.get("Content-Type", "")
    assert "text/html" in content_type, f"Неверный Content-Type: {content_type}"
