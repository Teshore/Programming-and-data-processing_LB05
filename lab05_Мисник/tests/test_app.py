"""Проверки расчёта и интерфейса без запуска браузера.

Запуск из папки проекта:
    .venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

import app

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "pokemon_df.csv"


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_csv(DATA)
        cls.base = app.prepare_base(cls.df)

    def test_base_rows(self):
        self.assertEqual(len(self.base), 802)

    def test_unknown_type(self):
        bad = self.df.copy()
        index = bad.index[bad["id"] == 6][0]
        bad.loc[index, "type_1"] = "sound"
        with self.assertRaisesRegex(ValueError, "sound"):
            app.prepare_base(bad)

    def test_charizard(self):
        row = self.base[self.base["pokemon"] == "charizard"].iloc[0]
        table, counts = app.compute_profile(row, True)
        self.assertEqual(
            counts,
            {
                "Уязвимости": 3,
                "Сопротивления": 6,
                "Иммунитеты": 1,
                "Нейтральные": 8,
            },
        )
        values = dict(zip(table["Атакующий тип"], table["Множитель"]))
        self.assertEqual(values["rock"], 4)
        self.assertEqual(values["ground"], 0)
        self.assertEqual(values["fairy"], 0.5)

    def test_charizard_single_type(self):
        row = self.base[self.base["pokemon"] == "charizard"].iloc[0]
        _, counts = app.compute_profile(row, False)
        self.assertEqual(
            counts,
            {
                "Уязвимости": 3,
                "Сопротивления": 6,
                "Иммунитеты": 0,
                "Нейтральные": 9,
            },
        )


class AppTests(unittest.TestCase):
    def new_app(self):
        at = AppTest.from_file(str(ROOT / "app.py"))
        at.run(timeout=30)
        self.assertFalse(at.exception)
        return at

    def test_main_scenario(self):
        at = self.new_app()
        at.text_input[0].set_value("charizard")
        at.run(timeout=30)
        at.selectbox[0].select(6)
        at.run(timeout=30)
        at.button[0].click()
        at.run(timeout=30)
        self.assertFalse(at.exception)
        self.assertEqual(str(at.metric[0].value), "3")
        self.assertEqual(str(at.metric[1].value), "6")
        self.assertEqual(str(at.metric[2].value), "1")
        self.assertEqual(str(at.metric[3].value), "8")
        table = at.dataframe[0].value
        self.assertEqual(len(table), 18)
        self.assertEqual(table.iloc[0]["Атакующий тип"], "rock")
        self.assertEqual(table.iloc[0]["Множитель"], "4×")
        self.assertEqual(len(at.get("plotly_chart")), 1)

    def test_empty_selection(self):
        at = self.new_app()
        at.button[0].click()
        at.run(timeout=30)
        self.assertTrue(
            any("Выберите покемона" in warning.value for warning in at.warning)
        )

    def test_search_no_matches(self):
        at = self.new_app()
        at.text_input[0].set_value("notapokemon")
        at.run(timeout=30)
        self.assertTrue(
            any("Ничего не найдено" in info.value for info in at.info)
        )

    def test_search_count_hint(self):
        at = self.new_app()
        at.text_input[0].set_value("char")
        at.run(timeout=30)
        captions = [caption.value for caption in at.caption]
        self.assertTrue(any("Найдено базовых покемонов:" in value for value in captions))
        options = at.selectbox[0].options
        self.assertEqual(options, sorted(options))

    def test_parameter_change_hides_old_result(self):
        at = self.new_app()
        at.selectbox[0].select(6)
        at.run(timeout=30)
        at.button[0].click()
        at.run(timeout=30)
        at.checkbox[0].set_value(False)
        at.run(timeout=30)
        self.assertTrue(
            any("Параметры изменились" in info.value for info in at.info)
        )

    def test_single_type_header(self):
        at = self.new_app()
        at.text_input[0].set_value("charizard")
        at.run(timeout=30)
        at.selectbox[0].select(6)
        at.run(timeout=30)
        at.checkbox[0].set_value(False)
        at.button[0].click()
        at.run(timeout=30)
        headers = [markdown.value for markdown in at.markdown]
        self.assertTrue(any("fire · id 6" in value for value in headers))
        self.assertFalse(any("fire / flying" in value for value in headers))


if __name__ == "__main__":
    unittest.main()
