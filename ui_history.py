"""Browser acceptance check against the running Compose application."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import subprocess
from uuid import UUID

from playwright.sync_api import expect, sync_playwright


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome")
    page = browser.new_page()
    page.goto("http://localhost:8000")
    tomorrow = datetime.now(ZoneInfo("Europe/Moscow")).date() + timedelta(days=1)
    cards = page.locator("#list article")
    for sport, action in [("Пробежка", "Завершить"), ("Ходьба", "Отменить")]:
        page.locator("[name=sport]").select_option(label=sport)
        page.locator("[name=city]").select_option(label="Москва")
        page.locator("[name=starts]").fill(f"{tomorrow}T12:00")
        page.get_by_role("button", name="Добавить тренировку").click()
        card = cards.filter(has_text=sport)
        expect(card).to_be_visible()
        if action == "Завершить":
            card.get_by_role("button", name=action).click()
            expect(page.get_by_role("status")).to_contain_text("после её окончания")
            # Move only this browser test fixture into the past.
            cookie = next(c for c in page.context.cookies() if c["name"] == "calendar")
            owner = UUID(cookie["value"])
            subprocess.run([
                "docker", "compose", "exec", "-T", "db", "psql", "-U", "postgres",
                "-d", "planner", "-v", "ON_ERROR_STOP=1", "-c",
                f"UPDATE workouts SET starts = starts - interval '2 days' WHERE owner = '{owner}'",
            ], check=True)
            page.reload()
        card.get_by_role("button", name=action).click()
        expect(card).to_have_count(0)
    page.reload()
    expect(page.get_by_text("На выбранные даты тренировок пока нет.")).to_be_visible()
    page.get_by_role("button", name="История", exact=True).click()
    expect(cards.filter(has_text="Пробежка")).to_contain_text("Выполнена")
    expect(cards.filter(has_text="Ходьба")).to_contain_text("Отменена")
    page.get_by_role("button", name="Запланированные").click()
    expect(cards).to_have_count(0)
    browser.close()
