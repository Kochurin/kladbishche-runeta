import copy
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import model

GOOD = {
    "name": "Тест", "category": "music", "owner": "Кто-то", "summary": "Описание.", "checked": "2026-01-02",
    "events": [
        {"date": "2022", "type": "blocked", "text": "Раз.", "sources": ["https://example.com/a"]},
        {"date": "2023-05", "type": "returned", "text": "Два.", "sources": ["https://example.com/b"]},
    ],
}


class Rules(unittest.TestCase):
    def errors(self, change=lambda r: None, slug="test"):
        rec = copy.deepcopy(GOOD)
        change(rec)
        return " | ".join(model.validate(slug, rec, {"music": "Музыка"}, ["bad.org"], dt.date(2026, 12, 22)))

    def test_good(self):
        self.assertEqual(self.errors(), "")

    def test_rejects(self):
        ev = lambda **kw: lambda r: r["events"][1].update(kw)
        cases = {
            "нет источника": ev(sources=[]),
            "полная ссылка": ev(sources=["javascript:alert(1)"]),
            "не принимаем": ev(sources=["https://www.bad.org/x"]),
            "по порядку": ev(date="2021"),
            "ещё не наступила": ev(date="2027-01-01"),
            "а нужна": ev(date="05.2023"),
            "тип": ev(type="dead"),
            "нет поля owner": lambda r: r.pop("owner"),
            "неизвестное поле": lambda r: r.update(link="x"),
            "нет такой категории": lambda r: r.update(category="x"),
            "способы обхода": lambda r: r.update(summary="Работает через VPN"),
            "упомянута Meta": lambda r: r.update(summary="Как Instagram"),
            "born: нужны": lambda r: r.update(born={"year": 1999}),
            "replacements": lambda r: r.update(replacements=[{"name": "А", "url": "https://a.ru"}]),
            "задаёт статус": lambda r: [e.update(type="note") for e in r["events"]],
        }
        for text, change in cases.items():
            with self.subTest(text):
                self.assertIn(text, self.errors(change))

    def test_slug(self):
        self.assertIn("имя файла", self.errors(slug="Мой Сервис"))

    def test_status_is_last_turning_point(self):
        rec = copy.deepcopy(GOOD)
        rec["events"].append({"date": "2024", "type": "note", "text": "Три.", "sources": ["https://example.com"]})
        self.assertEqual(model.turning_point(rec)["type"], "returned")

    def test_date_precision(self):
        self.assertEqual([model.human(d) for d in ("2022", "2022-01", "2022-01-05")], ["2022 год", "январь 2022", "5 января 2022"])

    def test_real_data(self):
        self.assertEqual(model.load()[1], [])


if __name__ == "__main__":
    unittest.main()
