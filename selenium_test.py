import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

PROJECT_DIR = Path(__file__).resolve().parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="module")
def site_url():
    custom_url = os.getenv("FRONTEND_URL")
    if custom_url:
        yield custom_url
        return

    handler = partial(QuietHandler, directory=str(PROJECT_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield f"http://127.0.0.1:{port}/index.html"
    server.shutdown()


@pytest.fixture
def driver():
    options = Options()
    if os.getenv("HEADLESS") == "1":
        options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")

    selenoid_url = os.getenv("SELENOID_URL")
    if selenoid_url:
        browser = webdriver.Remote(command_executor=selenoid_url, options=options)
    else:
        browser = webdriver.Chrome(options=options)

    yield browser
    browser.quit()


def test_open_landing_and_ask_bot(driver, site_url):
    driver.get(site_url)
    assert "Hippocrates" in driver.title

    # Открываем виджет чата по кнопке в правом нижнем углу
    fab_button = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.ID, "chatFab"))
    )
    fab_button.click()

    chat_window = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "#chatWindow.open"))
    )
    assert chat_window.is_displayed()

    # Отправляем вопрос о карьере через форму чата
    chat_input = driver.find_element(By.ID, "chatInput")
    send_btn = driver.find_element(By.ID, "sendBtn")

    chat_input.send_keys("Какие вакансии и стажировки есть в Hippocrates?")
    send_btn.click()

    # Ждём, пока пропадёт индикатор печати и появится второй ответ бота (первый — приветствие)
    def bot_replied(drv):
        typing = drv.find_elements(By.CSS_SELECTOR, "#chatMessages .typing-dots")
        bot_msgs = drv.find_elements(By.CSS_SELECTOR, "#chatMessages .msg.bot")
        err_msgs = drv.find_elements(By.CSS_SELECTOR, "#chatMessages .msg.error")
        return len(typing) == 0 and (len(bot_msgs) >= 2 or len(err_msgs) > 0)

    WebDriverWait(driver, 90).until(bot_replied)

    errors = driver.find_elements(By.CSS_SELECTOR, "#chatMessages .msg.error")
    assert len(errors) == 0, f"Виджет вернул ошибку связи с API: {errors[0].text}"

    bot_messages = driver.find_elements(By.CSS_SELECTOR, "#chatMessages .msg.bot")
    last_answer = bot_messages[-1].text.strip()
    assert len(last_answer) > 20, f"Слишком короткий ответ бота: {last_answer}"
