"""Типовой профиль покемона.

Локальное веб-приложение на Streamlit. Пользователь выбирает одного
базового покемона (id == species_id), при необходимости отключает учёт
второго типа и нажимает «Рассчитать». Серверная часть читает CSV,
считает множители урона от 18 атакующих типов и готовит таблицу и график.
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------------------------------------------------------------------------
# Данные и правило расчёта
# ---------------------------------------------------------------------------

DATA_PATH = Path(__file__).resolve().parent / "data" / "pokemon_df.csv"

TYPES = [
    "normal", "fire", "water", "electric", "grass", "ice",
    "fighting", "poison", "ground", "flying", "psychic", "bug",
    "rock", "ghost", "dragon", "dark", "steel", "fairy",
]

# Храним только отличия от 1: атакующий тип -> {защищающийся тип: множитель}.
# Недостающие пары считаются равными 1.
TYPE_CHART = {
    "normal": {"rock": 0.5, "steel": 0.5, "ghost": 0.0},
    "fire": {
        "grass": 2.0, "ice": 2.0, "bug": 2.0, "steel": 2.0,
        "fire": 0.5, "water": 0.5, "rock": 0.5, "dragon": 0.5,
    },
    "water": {
        "fire": 2.0, "ground": 2.0, "rock": 2.0,
        "water": 0.5, "grass": 0.5, "dragon": 0.5,
    },
    "electric": {
        "water": 2.0, "flying": 2.0,
        "electric": 0.5, "grass": 0.5, "dragon": 0.5, "ground": 0.0,
    },
    "grass": {
        "water": 2.0, "ground": 2.0, "rock": 2.0,
        "fire": 0.5, "grass": 0.5, "poison": 0.5, "flying": 0.5,
        "bug": 0.5, "dragon": 0.5, "steel": 0.5,
    },
    "ice": {
        "grass": 2.0, "ground": 2.0, "flying": 2.0, "dragon": 2.0,
        "fire": 0.5, "water": 0.5, "ice": 0.5, "steel": 0.5,
    },
    "fighting": {
        "normal": 2.0, "ice": 2.0, "rock": 2.0, "dark": 2.0, "steel": 2.0,
        "poison": 0.5, "flying": 0.5, "psychic": 0.5, "bug": 0.5, "fairy": 0.5,
        "ghost": 0.0,
    },
    "poison": {
        "grass": 2.0, "fairy": 2.0,
        "poison": 0.5, "ground": 0.5, "rock": 0.5, "ghost": 0.5, "steel": 0.0,
    },
    "ground": {
        "fire": 2.0, "electric": 2.0, "poison": 2.0, "rock": 2.0, "steel": 2.0,
        "grass": 0.5, "bug": 0.5, "flying": 0.0,
    },
    "flying": {
        "grass": 2.0, "fighting": 2.0, "bug": 2.0,
        "electric": 0.5, "rock": 0.5, "steel": 0.5,
    },
    "psychic": {
        "fighting": 2.0, "poison": 2.0,
        "psychic": 0.5, "steel": 0.5, "dark": 0.0,
    },
    "bug": {
        "grass": 2.0, "psychic": 2.0, "dark": 2.0,
        "fire": 0.5, "fighting": 0.5, "poison": 0.5, "flying": 0.5,
        "ghost": 0.5, "steel": 0.5, "fairy": 0.5,
    },
    "rock": {
        "fire": 2.0, "ice": 2.0, "flying": 2.0, "bug": 2.0,
        "fighting": 0.5, "ground": 0.5, "steel": 0.5,
    },
    "ghost": {"psychic": 2.0, "ghost": 2.0, "dark": 0.5, "normal": 0.0},
    "dragon": {"dragon": 2.0, "steel": 0.5, "fairy": 0.0},
    "dark": {
        "psychic": 2.0, "ghost": 2.0,
        "fighting": 0.5, "dark": 0.5, "fairy": 0.5,
    },
    "steel": {
        "ice": 2.0, "rock": 2.0, "fairy": 2.0,
        "fire": 0.5, "water": 0.5, "electric": 0.5, "steel": 0.5,
    },
    "fairy": {
        "fighting": 2.0, "dragon": 2.0, "dark": 2.0,
        "fire": 0.5, "poison": 0.5, "steel": 0.5,
    },
}

GROUP_COLORS = {
    "уязвимость": "#d62728",
    "нейтрально": "#7f7f7f",
    "сопротивление": "#2ca02c",
    "иммунитет": "#1f77b4",
}


# ---------------------------------------------------------------------------
# Загрузка и проверка данных
# ---------------------------------------------------------------------------

def prepare_base(df: pd.DataFrame) -> pd.DataFrame:
    """Проверяет таблицу и оставляет базовые записи id == species_id."""
    required = ["id", "pokemon", "species_id", "type_1", "type_2"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError("В CSV нет обязательных столбцов: " + ", ".join(missing))

    base = df[df["id"] == df["species_id"]].copy()
    if base.empty:
        raise ValueError("В CSV не найдено базовых записей (id == species_id).")

    if not base["id"].is_unique:
        raise ValueError("В базовых записях повторяются значения id.")

    if base["type_1"].isna().any():
        row = base[base["type_1"].isna()].iloc[0]
        raise ValueError(f"Пустой основной тип у записи id {row['id']}.")

    for column in ("type_1", "type_2"):
        mask = base[column].notna() & ~base[column].isin(TYPES)
        if mask.any():
            row = base.loc[mask].iloc[0]
            raise ValueError(f"Неизвестный тип {row[column]!r} (id {row['id']}).")

    return base


def load_data() -> pd.DataFrame:
    """Читает CSV и показывает понятные ошибки при проблемах с файлом."""
    if not DATA_PATH.exists():
        st.error(f"Файл данных не найден: {DATA_PATH}")
        st.stop()

    try:
        df = pd.read_csv(DATA_PATH)
    except Exception as exc:  # noqa: BLE001 - показываем понятное сообщение
        st.error(f"Не удалось прочитать CSV: {exc}")
        st.stop()

    try:
        base = prepare_base(df)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    if len(base) != 802:
        st.warning(
            f"Ожидалось 802 базовые записи, найдено {len(base)}. "
            "Расчёт продолжается, но проверьте исходный файл."
        )

    return base


# ---------------------------------------------------------------------------
# Расчёт профиля
# ---------------------------------------------------------------------------

def chart_multiplier(attacking: str, defending: str) -> float:
    """Множитель атакующего типа против одного защищающегося типа."""
    return TYPE_CHART.get(attacking, {}).get(defending, 1.0)


def group_of(multiplier: float) -> str:
    if multiplier > 1:
        return "уязвимость"
    if 0 < multiplier < 1:
        return "сопротивление"
    if multiplier == 0:
        return "иммунитет"
    return "нейтрально"


def format_multiplier(multiplier: float) -> str:
    if float(multiplier).is_integer():
        return f"{int(multiplier)}×"
    return f"{multiplier:g}×"


def compute_profile(row: pd.Series, include_second: bool) -> tuple[pd.DataFrame, dict]:
    """Считает множители для всех 18 атакующих типов."""
    type_1 = row["type_1"]
    type_2 = row["type_2"] if include_second and pd.notna(row["type_2"]) else None

    records = []
    for attacking in TYPES:
        multiplier = chart_multiplier(attacking, type_1)
        if type_2 is not None:
            multiplier *= chart_multiplier(attacking, type_2)
        records.append(
            {
                "Атакующий тип": attacking,
                "Множитель": multiplier,
                "Группа": group_of(multiplier),
            }
        )

    result = pd.DataFrame(records)
    result = result.sort_values(
        ["Множитель", "Атакующий тип"],
        ascending=[False, True],
        kind="mergesort",
    ).reset_index(drop=True)

    counts = {
        "Уязвимости": int((result["Множитель"] > 1).sum()),
        "Сопротивления": int(((result["Множитель"] > 0) & (result["Множитель"] < 1)).sum()),
        "Иммунитеты": int((result["Множитель"] == 0).sum()),
        "Нейтральные": int((result["Множитель"] == 1).sum()),
    }
    return result, counts


# ---------------------------------------------------------------------------
# Интерфейс
# ---------------------------------------------------------------------------

def build_chart(table: pd.DataFrame, include_second: bool):
    """Горизонтальная диаграмма: тип атаки -> множитель урона."""
    figure = px.bar(
        table,
        x="Множитель",
        y="Атакующий тип",
        orientation="h",
        color="Группа",
        color_discrete_map=GROUP_COLORS,
        category_orders={"Группа": ["уязвимость", "нейтрально", "сопротивление", "иммунитет"]},
        text=table["Множитель"].map(format_multiplier),
    )
    figure.update_traces(textposition="outside", cliponaxis=False)
    mode = "учтён второй тип" if include_second else "только основной тип"
    figure.update_layout(
        title=f"Насколько опасен каждый атакующий тип ({mode})",
        xaxis_title="Множитель урона",
        yaxis_title="Атакующий тип",
        xaxis=dict(range=[0, 4.5], dtick=0.5),
        height=650,
        margin=dict(l=10, r=30, t=60, b=40),
        legend_title_text="Группа",
    )
    figure.add_vline(x=1, line_dash="dash", line_color="#555555", line_width=1)
    figure.update_yaxes(autorange="reversed")
    return figure


def show_result(result: dict) -> None:
    type_2 = result["type_2"] if result["include_second"] else None
    types_text = result["type_1"] + (f" / {type_2}" if type_2 else "")
    st.markdown(f"### {result['name']} · {types_text} · id {result['id']}")

    columns = st.columns(4)
    columns[0].metric("Уязвимости", result["counts"]["Уязвимости"])
    columns[1].metric("Сопротивления", result["counts"]["Сопротивления"])
    columns[2].metric("Иммунитеты", result["counts"]["Иммунитеты"])
    columns[3].metric("Нейтральные", result["counts"]["Нейтральные"])

    table = result["table"].copy()
    table["Множитель"] = table["Множитель"].map(format_multiplier)
    st.dataframe(table, hide_index=True, width="stretch")

    st.plotly_chart(
        build_chart(result["table"], result["include_second"]),
        width="stretch",
    )


def main() -> None:
    st.set_page_config(
        page_title="Типовой профиль покемона",
        page_icon="⚡",
        layout="wide",
    )

    st.title("Типовой профиль покемона")
    st.write(
        "Выберите одного базового покемона и узнайте, какие атакующие типы "
        "для него опасны, а какие — нет."
    )

    base = load_data()

    search = st.text_input(
        "Поиск по имени",
        placeholder="Например, char",
        help="Можно вводить часть имени; регистр не важен.",
    ).strip()

    if search:
        filtered = base[
            base["pokemon"].str.contains(search, case=False, na=False, regex=False)
        ]
    else:
        filtered = base

    st.caption(f"Найдено базовых покемонов: {len(filtered)}")

    if filtered.empty:
        st.info("Ничего не найдено. Попробуйте другую часть имени.")
        selected_id = None
    else:
        options = filtered.sort_values("pokemon")["id"].tolist()
        name_by_id = dict(zip(base["id"], base["pokemon"]))
        selected_id = st.selectbox(
            "Покемон",
            options=options,
            index=None,
            placeholder="Выберите покемона",
            format_func=lambda pid: f"{name_by_id[pid]} (id {pid})",
        )

    include_second = st.checkbox("Учитывать второй тип", value=True)
    clicked = st.button("Рассчитать", type="primary")

    current_signature = (selected_id, include_second)

    if clicked:
        if selected_id is None:
            st.warning("Выберите покемона.")
        else:
            row = base.loc[base["id"] == selected_id].iloc[0]
            table, counts = compute_profile(row, include_second)
            st.session_state["result"] = {
                "signature": current_signature,
                "name": row["pokemon"],
                "id": int(row["id"]),
                "type_1": row["type_1"],
                "type_2": None if pd.isna(row["type_2"]) else row["type_2"],
                "include_second": include_second,
                "table": table,
                "counts": counts,
            }

    result = st.session_state.get("result")

    if result is None:
        if not clicked:
            st.info("Выберите покемона и нажмите «Рассчитать».")
    elif result["signature"] != current_signature:
        st.info(
            "Параметры изменились. Нажмите «Рассчитать», "
            "чтобы обновить результат."
        )
    else:
        show_result(result)


if __name__ == "__main__":
    main()
