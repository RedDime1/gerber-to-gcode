# Gerber-to-G-code Toolpath Generator

Консольный Python-проект для построения изоляционных траекторий по Gerber-слою.

## Установка

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Linux и macOS:

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

Для запуска тестов:

```bash
pip install -r requirements-dev.txt
pytest
```

## Быстрый запуск

```bash
python -m gerber2gcode examples/simple_board.gbr -o output/simple_board.nc --svg output/simple_board.svg --zero-origin
```

## Пример с настройками станка

```bash
python -m gerber2gcode board.gbr \
  -o board.nc \
  --svg board.svg \
  --tool-diameter 0.2 \
  --isolation 0.1 \
  --passes 3 \
  --stepover 0.15 \
  --cut-z -0.12 \
  --depth-per-pass 0.06 \
  --safe-z 2.0 \
  --feed 120 \
  --plunge 60 \
  --spindle 10000 \
  --zero-origin
```

Все линейные размеры задаются в миллиметрах. Выходной G-code использует `G21`, абсолютные координаты `G90` и плоскость `G17`.

## Параметры

```text
input                 входной Gerber-файл
-o, --output          выходной G-code
--svg                  SVG-превью меди и траекторий
--tool-diameter        диаметр фрезы
--isolation            дополнительный зазор между медью и краем инструмента
--passes               количество проходов изоляции
--stepover             расстояние между соседними проходами
--simplify             допуск упрощения траектории
--safe-z                безопасная высота
--cut-z                 итоговая глубина резания
--depth-per-pass        максимальная глубина одного прохода
--feed                  рабочая подача XY
--plunge                подача по Z
--spindle               обороты шпинделя
--arc-tolerance         точность аппроксимации дуг
--zero-origin           перенос изображения в положительные координаты
--origin-margin         отступ от начала координат
```

## Поддерживаемое подмножество Gerber

- RS-274X/X2 layer files
- `%FS` с абсолютными координатами и подавлением ведущих или замыкающих нулей
- `%MO` в миллиметрах и дюймах
- апертуры `C`, `R`, `O`, `P`
- вспышки `D03`
- линейные дорожки `G01` с круглыми апертурами
- дуги `G02` и `G03` в многоквадрантном режиме `G75`
- области `G36/G37`
- тёмная и очищающая полярность `%LPD/%LPC`
- X2-атрибуты игнорируются
